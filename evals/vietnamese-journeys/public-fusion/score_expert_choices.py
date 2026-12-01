"""Score frozen alternative pages, keeping three extra cards separate from top five."""

import argparse
from collections import Counter
import json
from pathlib import Path

from button_flow import check_ids, keyed
from expert_choices import POLICY
from passage_rescue import metrics, timings
from passage_scores import implementation
from replay import HERE, RELEASES, hits, read, sha, write


LANES = ("early", "previous", "universal", "slot_previous", "slot_universal")
COMPARISONS = (("universal", "previous"), ("slot_previous", "previous"), ("slot_universal", "universal"),
               ("slot_universal", "previous"), ("slot_universal", "slot_previous"))


def score(args):
    corpus, decisions, signals = read(args.corpus), read(args.rows), read(args.signals)
    checksum = sha(args.corpus)
    if (decisions["corpus_sha256"] != checksum or RELEASES.get(corpus["version"]) != checksum
            or decisions["policy_sha256"] != sha(POLICY) or decisions["signals_sha256"] != sha(args.signals)
            or decisions["code_sha256"] != implementation("expert_choices.py", "passage_index.py", "terms.py")):
        raise ValueError("Unexpected corpus, signals, or ranking policy")
    cases, rows = keyed(corpus["cases"], "cases"), keyed(decisions["rows"], "search pages")
    lookup = keyed(signals["cases"], "signals")
    with args.app.open(encoding="utf-8-sig") as stream:
        app = keyed((json.loads(line) for line in stream), "original click receipts")
    for source in (rows, app, lookup):
        check_ids(cases, source, "receipt")
    items = {item["id"] for item in corpus["items"]}
    counts, groups, paired, ux = {}, {}, {}, Counter()
    checks = {k: Counter() for k in ("previous", "universal")}
    time_by_lane = {k: [] for k in checks}
    model_times = {k: [] for k in checks}
    cold_path, incremental = [], []
    for key, case in cases.items():
        r = rows[key]
        for lane in (*LANES, "other_three"):
            page = r[lane]
            if len(page) > 5 or len(page) != len(set(page)) or not set(page) <= items:
                raise ValueError(f"Invalid page {key}/{lane}")
        for lane in LANES:
            scores = metrics(case, r[lane])
            counts.setdefault(lane, Counter()).update(scores)
            for group in ("kind/" + case["kind"], "dataset/" + case["dataset"]):
                groups.setdefault(group, {}).setdefault(lane, Counter()).update(scores)
        for newer, older in COMPARISONS:
            changes = paired.setdefault(newer + "_vs_" + older, {})
            for depth, new_hit, old_hit in zip((1, 3, 5), hits(case, r[newer]), hits(case, r[older])):
                changes.setdefault(depth, Counter()).update(gained=int(new_hit > old_hit), lost=int(new_hit < old_hit))
        gold = set(case["accept"])
        seen = set(r["early"])
        after = set(r["other_three"])
        first_hit, later_hit = bool(gold & seen), bool(gold & after)
        if seen and (seen & after or len(after) > 3):
            raise ValueError("Three extra cards must be new")
        if not seen and r["other_three"] != r["previous"]:
            raise ValueError("Empty starting page has the existing optional list")
        ux.update(ever_correct=int(first_hit or later_hit), early_correct=int(first_hit),
                  extras_on_nonempty=int(bool(seen)), missing_ever_shown=int(not gold and bool(seen | after)),
                  newly_correct_from_nonempty=int(bool(seen) and later_hit and not first_hit),
                  newly_correct_from_empty=int(not seen and later_hit),
                  new_cards_when_already_correct=int(first_hit and bool(after)),
                  total_distinct_notes=len(seen | after))
        ux["max_distinct_notes"] = max(ux["max_distinct_notes"], len(seen | after))
        for lane in checks:
            check = r["checks"][lane]
            new_page = r["slot_" + lane]
            previous = r[lane]
            changed = new_page != previous
            if changed != bool(check and check["accepted"]):
                raise ValueError("Slot decision and page disagree")
            if changed and new_page != [*previous[:4], r["candidate"]]:
                raise ValueError("Slot move displaced a protected result")
            gained = not (gold & set(previous)) and bool(gold & set(new_page))
            checks[lane].update(verified=int(bool(check)), changed=int(changed),
                                changed_missing=int(changed and not gold), filled_empty_slot=int(changed and len(previous) < 5),
                                true_gain_outside_original_pool=int(gained and r["candidate"] not in lookup[key]["ids"]))
            model_ms = check["model_ms"] if check else 0.
            if check:
                model_times[lane].append(model_ms)
            time_by_lane[lane].append(r["lookup_ms"] + model_ms)
        # For a previously nonempty default page without an offer, wider retrieval is needed for the first time.
        original = app[key]
        historical = 0.
        if not original["offered"] and original["default"]:
            qlvb_ms = original["qlvb_ms"] if "qlvb_ms" in original else original["qlvb_embedding_ms"] + original["qlvb_retrieval_ms"]
            historical = qlvb_ms + lookup[key]["rerank_ms"]
            cold_path.append(historical)
        incremental.append(time_by_lane["universal"][-1] + historical)
    write(args.out, {"version": corpus["version"], "corpus_sha256": checksum, "policy_sha256": sha(POLICY),
                     "counts": counts, "groups": groups, "paired": paired, "three_card_journey": ux,
                     "candidate_checks": checks, "timing_ms": {
                         "index_build": decisions["index_build_ms"],
                         "slot_only": {k: timings(v) for k, v in time_by_lane.items()},
                         "model_only_when_needed": {k: timings(v) for k, v in model_times.items()},
                         "first_full_search_on_previously_unoffered_pages_estimate": timings(cold_path),
                         "all_requests_incremental_estimate": timings(incremental)}})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("corpus", "rows", "signals", "app", "out"):
        parser.add_argument("--" + name, required=True, type=Path)
    score(parser.parse_args())
