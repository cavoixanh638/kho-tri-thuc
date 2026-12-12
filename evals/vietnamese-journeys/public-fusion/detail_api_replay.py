"""Replay a source hint against the authenticated app, or collect the SQL detail candidates."""

import argparse
from contextlib import nullcontext
from datetime import datetime, timezone
from functools import lru_cache
import importlib.util
import json
import os
from pathlib import Path
import sys
from time import perf_counter
from unittest.mock import patch

from encode_pool import ROOT, keyed, read, sha
from replay import HOLDOUT_VERSION, RELEASES, write


HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT / 'apps/backend'), str(HERE.parent)]
SPEC = importlib.util.spec_from_file_location('quote_replay', HERE.parent / 'quote-evidence/run.py')
QA = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(QA)


def cue_values(case, row):
    start, end = row['emphasis_span'] or (0, 0)
    if not 0 <= start <= end <= len(case['query']):
        raise ValueError('Invalid emphasis offsets')
    return {'hostname': row['hostname'] or '', 'wrong_hostname': row['wrong_hostname'] or '',
            'emphasis': case['query'][start:end]}


def run(args):
    corpus, cue_bank = read(args.corpus), read(args.cues)
    if sha(args.corpus) != RELEASES[HOLDOUT_VERSION] or os.getenv('KT_EVAL_ALLOW_DISPOSABLE') != '1':
        raise ValueError('Expected the published 1000 corpus and an explicitly disposable test database')
    cues = keyed(cue_bank['rows'])
    if {c['id'] for c in corpus['cases']} != cues.keys() or len(cues) != 1000:
        raise ValueError('Incomplete cue bank')
    import django
    django.setup()
    from catalog.models import Item
    from django.conf import settings
    from django.contrib.auth import get_user_model
    from django.db import connection, transaction
    from django.test import Client
    from django.utils import timezone as django_timezone
    from scenario_matrix import seed_search_cases
    from search import prepare_bge, reranking
    from search.related_sources import detail_hits

    model_dir = settings.SEARCH_BGE_MODEL_DIR
    if args.action == 'api' and model_dir:
        if not all(prepare_bge.matches_pin(Path(model_dir) / p, size, digest)
                   for p, (size, digest) in prepare_bge.MODEL_FILES.items()):
            raise ValueError('Unexpected BGE model')
    elif args.action == 'api' and not args.lexical:
        raise ValueError('An API replay needs the pinned BGE model or an explicit --lexical')
    if args.lexical and model_dir:
        raise ValueError('Disable SEARCH_BGE_MODEL_DIR for a lexical replay')
    methods = ('services.py', 'api.py', 'related_sources.py', 'detail_ranking.py', 'reranking.py')
    header = {'action': args.action, 'version': corpus['version'], 'corpus_sha256': sha(args.corpus),
              'cues_sha256': sha(args.cues), 'runner_sha256': sha(Path(__file__)),
              'app_sha256': {n: sha(ROOT / 'apps/backend/search' / n) for n in methods},
              'model_revision': prepare_bge.MODEL_REVISION if model_dir and args.action == 'api' else None}
    journal = args.out.with_suffix('.partial.jsonl')
    args.out.parent.mkdir(parents=True, exist_ok=True)
    done = []
    if journal.exists():
        lines = journal.read_bytes().splitlines(keepends=True)
        if lines and not lines[-1].endswith(b'\n'):
            lines.pop()
            journal.write_bytes(b''.join(lines))
        if not lines or json.loads(lines[0]) != header:
            raise ValueError('Checkpoint belongs to a different run')
        done = [json.loads(line) for line in lines[1:]]
    else:
        journal.write_bytes((json.dumps(header) + '\n').encode())
    cases = corpus['cases'][:args.take]
    if [r['id'] for r in done] != [c['id'] for c in cases[:len(done)]]:
        raise ValueError('Checkpoint case IDs do not match')
    # Only repeat calls with identical text AND batch order reuse inference. A new query clears it.
    real_scores = reranking._BgeReranker.scores
    @lru_cache(maxsize=24)
    def scored(model, query, batch):
        return real_scores(model, query, list(batch))
    def memoized(model, query, passages):
        return scored(model, query, tuple(passages))

    with transaction.atomic(), journal.open('ab') as out:
        QA.guard_database(connection, lock=True)
        fixed = datetime(2026, 1, 1, tzinfo=timezone.utc)
        with patch.object(django_timezone, 'now', return_value=fixed), patch.object(
            Item._meta.get_field('saved_at'), '_get_default', return_value=fixed
        ):
            labels, filters = seed_search_cases(corpus)
        ids = {str(uid): key for uid, key in labels.items()}
        owners = {f.owner_id for f in filters.values()}
        if len(owners) != 1:
            raise ValueError('Expected one public test library')
        client = Client(SERVER_NAME='localhost')
        client.force_login(get_user_model().objects.get(pk=owners.pop()))
        with patch.object(reranking._BgeReranker, 'scores', memoized) if model_dir else nullcontext():
            for case in cases[len(done):]:
                key, query = case['id'], case['query']
                scope, hints = filters[key], cue_values(case, cues[key])
                row = {'id': key}
                if args.action == 'candidates':
                    row['candidates'] = {arm: [labels[h.item_id] for h in detail_hits(scope, hint)] if hint else []
                                         for arm, hint in hints.items()}
                else:
                    scored.cache_clear()
                    pages, elapsed, rankings = {}, {}, {}
                    for arm, hint in [('default', ''), ('base', ''), *hints.items()]:
                        if arm in hints and not hint:
                            pages[arm], rankings[arm], elapsed[arm] = pages['base'], rankings['base'], None
                            continue
                        params = {'q': query.strip(), 'limit': 5 if arm != 'default' else 25}
                        if arm != 'default':
                            params['other_sources'] = 'true'
                        if hint:
                            params['detail'] = hint
                        start = perf_counter()
                        response = client.get('/api/v1/search', params)
                        elapsed[arm] = round((perf_counter() - start) * 1000, 3)
                        if response.status_code != 200:
                            raise ValueError(f'{key}/{arm}: HTTP {response.status_code}')
                        page = response.json()
                        rankings[arm] = page['ranking']
                        if arm != 'default' and (page['match_kind'] != 'other_sources' or page['next_cursor'] is not None
                                                 or len(page['results']) > 5):
                            raise ValueError(f'Unexpected alternative page for {key}')
                        pages[arm] = [ids[h['item_id']] for h in page['results'][:5]]
                    row.update(pages=pages, ranking=rankings, elapsed_ms=elapsed)
                out.write((json.dumps(row, separators=(',', ':')) + '\n').encode())
                out.flush()
                done.append(row)
                if len(done) % 50 == 0 or len(done) == len(cases):
                    print(f'{args.action} {len(done)}/{len(cases)}', flush=True)
        transaction.set_rollback(True)
    write(args.out, {**header, 'rows': done})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('candidates', 'api'))
    for field in ('corpus', 'cues', 'out'):
        parser.add_argument('--' + field, type=Path, required=True)
    parser.add_argument('--take', type=int, default=1000, choices=range(1, 1001), metavar='N')
    parser.add_argument('--lexical', action='store_true')
    run(parser.parse_args())
