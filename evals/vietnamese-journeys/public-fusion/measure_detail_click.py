"""Measure complete local API calls with a warmed model and no reuse of model scores."""

import argparse
from datetime import datetime, timezone
import hashlib
import os
from pathlib import Path
from time import perf_counter
from unittest.mock import patch

from detail_api_replay import QA
from encode_pool import keyed, read, sha
from passage_rescue import timings
from replay import HOLDOUT_VERSION, RELEASES, write


def main(args):
    if os.getenv('KT_EVAL_ALLOW_DISPOSABLE') != '1' or sha(args.corpus) != RELEASES[HOLDOUT_VERSION]:
        raise ValueError('Use the disposable database and the published corpus')
    import django
    django.setup()
    from catalog.models import Item
    from django.conf import settings
    from django.contrib.auth import get_user_model
    from django.db import connection, transaction
    from django.test import Client
    from django.utils import timezone as django_timezone
    from scenario_matrix import seed_search_cases
    from search import prepare_bge

    corpus, native = read(args.corpus), read(args.native)
    if (native['corpus_sha256'] != sha(args.corpus) or native['cues_sha256'] != sha(args.cues)
            or native['model_revision'] != prepare_bge.MODEL_REVISION or not settings.SEARCH_BGE_MODEL_DIR):
        raise ValueError('The reference run must use the same corpus, cues and local model')
    if not all(prepare_bge.matches_pin(Path(settings.SEARCH_BGE_MODEL_DIR) / name, size, digest)
               for name, (size, digest) in prepare_bge.MODEL_FILES.items()):
        raise ValueError('Unexpected local model')
    cues, completed = keyed(read(args.cues)['rows']), keyed(native['rows'])
    eligible = [case for case in corpus['cases'] if cues[case['id']]['hostname']]
    selected = sorted(eligible, key=lambda c: hashlib.sha256(('detail-wait-v1:' + c['id']).encode()).digest())[:24]
    rows = []
    with transaction.atomic():
        QA.guard_database(connection, lock=True)
        fixed = datetime(2026, 1, 1, tzinfo=timezone.utc)
        with patch.object(django_timezone, 'now', return_value=fixed), patch.object(
            Item._meta.get_field('saved_at'), '_get_default', return_value=fixed
        ):
            labels, scopes = seed_search_cases(corpus)
        label_for = {str(doc): key for doc, key in labels.items()}
        owner_ids = {f.owner_id for f in scopes.values()}
        if len(owner_ids) != 1:
            raise ValueError('Expected a single public test library')
        client = Client(SERVER_NAME='localhost')
        client.force_login(get_user_model().objects.get(pk=owner_ids.pop()))
        warm = next(c for c in corpus['cases'] if c not in selected and completed[c['id']]['ranking']['base'] == 'local_bge')
        if client.get('/api/v1/search', {'q': warm['query'].strip(), 'other_sources': 'true', 'limit': 5}).status_code != 200:
            raise RuntimeError('Warm-up failed')
        for index, case in enumerate(selected):
            key = case['id']
            row = {'id': key}
            for arm in (('base', 'hostname') if index % 2 == 0 else ('hostname', 'base')):
                params = {'q': case['query'].strip(), 'other_sources': 'true', 'limit': 5}
                if arm == 'hostname':
                    params['detail'] = cues[key]['hostname']
                start = perf_counter()
                response = client.get('/api/v1/search', params)
                row[arm] = round((perf_counter() - start) * 1000, 3)
                if response.status_code != 200:
                    raise ValueError(f'HTTP error for {key}')
                page = response.json()
                if ([label_for[h['item_id']] for h in page['results']] != completed[key]['pages'][arm]
                        or page['ranking'] != completed[key]['ranking'][arm]):
                    raise ValueError(f'Mismatch versus the complete run for {key}/{arm}')
            rows.append(row)
            if len(rows) % 6 == 0:
                print(f'Timed {len(rows)}/{len(selected)} pairs', flush=True)
        transaction.set_rollback(True)
    write(args.out, {'corpus_sha256': sha(args.corpus), 'native_sha256': sha(args.native), 'cues_sha256': sha(args.cues),
                     'sampling': 'First 24 unique-publisher queries ordered by SHA-256(detail-wait-v1: + case ID).',
                     'times_ms': {arm: timings([r[arm] for r in rows]) for arm in ('base', 'hostname')}, 'rows': rows})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('corpus', 'cues', 'native', 'out'):
        parser.add_argument('--' + name, type=Path, required=True)
    main(parser.parse_args())
