"""Score a frozen follow-up on both the earlier app/QLVB pages and the live local API."""

import argparse
from collections import Counter, defaultdict
import json
from math import isfinite
from pathlib import Path
import sys

from encode_pool import ROOT, keyed, read, sha
from passage_rescue import metrics, timings
from replay import HERE, load_benchmark, reranked, write

sys.path.insert(0, str(ROOT / 'apps/backend'))
from search.detail_ranking import candidate_order, rank_with_detail, source_host


ARMS = ('hostname', 'wrong_hostname', 'emphasis')


def ids_match(mapping, expected):
    if mapping.keys() != expected:
        raise ValueError('Receipts must cover exactly the published question IDs')


def valid_page(page, notes, limit):
    if (not isinstance(page, list) or len(page) > limit or len(page) != len(set(page))
            or not set(page) <= notes.keys()):
        raise ValueError('A candidate page has unknown, repeated or excessive IDs')


def by_group(case, hints):
    yield 'all'
    yield 'dataset/' + case['dataset']
    yield 'kind/' + case['kind']
    if hints['hostname']:
        yield 'unique_publisher'
        if case['dataset'] == 'webfaq':
            yield 'webfaq_unique_publisher'
        if hints['hostname'].casefold() not in case['query'].casefold():
            yield 'hostname_new_to_question'
    else:
        yield 'no_unique_publisher'


def score(args):
    corpus, _, bank = load_benchmark(args.corpus, args.signals)
    policy = read(HERE / 'detail-protocol.json')
    cues_file, prior_file = read(args.cues), read(args.prior)
    native_file, pools_file = read(args.native), read(args.pools)
    checksum = sha(args.corpus)
    if (checksum != policy['corpus_sha256'] or sha(args.cues) != policy['cues_sha256']
            or prior_file['signals_sha256'] != sha(args.signals) or prior_file['corpus_sha256'] != checksum
            or prior_file['policy_sha256'] != sha(HERE / 'expert-policy.json')
            or sha(args.signals) != read(HERE / 'summary-1000.json')['signals_sha256']):
        raise ValueError('Unexpected historical ranking, questions or blinded hints')
    for receipt, expected in ((native_file, 'api'), (pools_file, 'candidates')):
        if (receipt['action'] != expected or receipt['corpus_sha256'] != checksum
                or receipt['cues_sha256'] != policy['cues_sha256'] or receipt['version'] != corpus['version']):
            raise ValueError('Different inputs in the two app runs')
    if (native_file['runner_sha256'] != pools_file['runner_sha256'] or native_file['app_sha256'] != pools_file['app_sha256']
            or native_file['model_revision'] != '6f5ff65298512715a1e669753bc754d2bc8f367b'):
        raise ValueError('Expected the same app revision and the pinned BGE replay')
    notes = keyed(corpus['items'])
    prior, native, pools, cues = (keyed(blob['rows']) for blob in (prior_file, native_file, pools_file, cues_file))
    originals = keyed([json.loads(line) for line in args.app.read_bytes().splitlines()])
    expected = {case['id'] for case, _ in bank}
    for mapping in (prior, native, pools, cues, originals):
        ids_match(mapping, expected)
    counts = defaultdict(lambda: defaultdict(Counter))
    pairs = defaultdict(lambda: {'gained': [], 'lost': []})
    fixed_misses = defaultdict(list)
    fixed_with_cue = defaultdict(int)
    host_diagnostics = Counter()
    timing = defaultdict(list)
    rankings = Counter()
    trace = []
    for case, signal in bank:
        key = case['id']
        base = reranked(signal, 1, 1)
        if prior[key]['universal'] != base:
            raise ValueError(f'Different 911 baseline for {key}')
        hint_row = cues[key]
        start, end = hint_row['emphasis_span'] or (0, 0)
        if not 0 <= start <= end <= len(case['query']):
            raise ValueError(f'Invalid source offsets for {key}')
        hints = {'hostname': hint_row['hostname'], 'wrong_hostname': hint_row['wrong_hostname'],
                 'emphasis': case['query'][start:end]}
        local = native[key]['pages']
        if local['default'] != originals[key]['default'][:5]:
            raise ValueError(f'Default top five changed for {key}')
        fused = {'base': base}
        for arm in ARMS:
            extras = pools[key]['candidates'][arm]
            valid_page(extras, notes, 25)
            if not hints[arm] and (extras or local[arm] != local['base']):
                raise ValueError(f'A blank detail changed the page for {key}')
            candidates = candidate_order(base, signal['app'], signal['qlvb'], extras)
            fused[arm] = rank_with_detail(hints[arm] or '', base, candidates, notes)
            if arm == 'hostname':
                host_candidates = candidates
        shown = {'historical_' + k: v for k, v in fused.items()}
        shown.update({'app_' + k: v for k, v in local.items()})
        accepted = set(case['accept'])
        hit = {lane: bool(accepted.intersection(page)) for lane, page in shown.items()}
        for lane, page in shown.items():
            valid_page(page, notes, 5)
            values = metrics(case, page)
            for group in by_group(case, hints):
                counts[group][lane].update(values)
            if accepted and not hit['historical_base'] and hit[lane]:
                fixed_misses[lane].append(key)
        if accepted and not hit['historical_base']:
            for arm in ARMS:
                fixed_with_cue[arm] += bool(hints[arm])
            if not hints['hostname']:
                host_diagnostics['no_hint'] += 1
            elif hit['historical_hostname']:
                in_top25 = not accepted.isdisjoint(signal['app'][:25]) or not accepted.isdisjoint(signal['qlvb'][:25])
                host_diagnostics['recovered_from_top25' if in_top25 else 'recovered_via_detail_candidates'] += 1
            else:
                available = bool(accepted.intersection(host_candidates))
                host_diagnostics['still_below_page' if available else 'outside_candidate_pool'] += 1
        if case['dataset'] == 'webfaq' and hints['hostname'] and source_host(case['origin_url']) == source_host(hints['hostname']):
            host_diagnostics['webfaq_publisher_verified_after_ranking'] += 1
        for system in ('historical', 'app'):
            ref = system + '_base'
            for arm in ARMS:
                lane = system + '_' + arm
                change = pairs[lane]
                if hit[lane] != hit[ref]:
                    change['gained' if hit[lane] else 'lost'].append(key)
        for lane, elapsed in native[key]['elapsed_ms'].items():
            if elapsed is not None:
                if not isfinite(elapsed) or elapsed < 0:
                    raise ValueError(f'Invalid duration for {key}')
                timing[lane].append(elapsed)
        rankings[native[key]['ranking']['base']] += 1
        trace.append({'id': key, 'fused': fused})
    old = counts['all']['historical_base']
    if (old['hit5'], old['supported'] - old['hit5'], old['missing']) != (911, 29, 60):
        raise ValueError('The published 911/940 baseline or the 60 withheld cases do not reproduce')
    fingerprints = {name + '_sha256': sha(getattr(args, name)) for name in ('corpus', 'signals', 'prior', 'pools', 'cues', 'native', 'app')}
    write(args.positions, {**fingerprints, 'rows': trace})
    write(args.out, {**fingerprints, 'protocol_sha256': sha(HERE / 'detail-protocol.json'),
                     'positions_sha256': sha(args.positions), 'counts': counts, 'paired_top5': pairs,
                     'fixed_29_recovered': {lane: fixed_misses[lane] for lane in counts['all']},
                     'fixed_29_with_hint': dict(fixed_with_cue), 'hostname_diagnostics': host_diagnostics,
                     'unchanged_default_pages': len(bank),
                     'native_base_ranking': rankings, 'native_replay_ms': {k: timings(v) for k, v in timing.items()}})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('corpus', 'signals', 'prior', 'cues', 'pools', 'native', 'app', 'out', 'positions'):
        parser.add_argument('--' + name, required=True, type=Path)
    score(parser.parse_args())
