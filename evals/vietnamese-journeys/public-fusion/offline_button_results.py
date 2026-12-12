"""Share and independently rescore the 1,000 live button pages, retaining only IDs and timings."""

import argparse
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path

from offline_button import CORPUS_SHA, group_metrics, latency, load_baselines


HERE = Path(__file__).resolve().parent


def export(receipt_path, destination):
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    rows = receipt["rows"]
    if receipt["corpus_sha256"] != CORPUS_SHA or len(rows) != 1000 or receipt["start"] != 0:
        raise ValueError("Expected one complete live run on the published 940-note corpus.")
    shared = []
    for row in rows:
        initial, button = row["default"], row["button"]
        if not initial["valid"] or not button["valid"] or button["ranking"] != "deep_context":
            raise ValueError(f"Incomplete search or fallback at {row['id']}")
        if [opened["id"] for opened in button["opened"] if opened["confirmed"]] != button["ids"]:
            raise ValueError(f"One or more destinations did not open at {row['id']}")
        shared.append({"id": row["id"], "default": initial["ids"][:5], "button": button["ids"],
                       "default_ms": initial["latency_ms"], "button_ms": button["latency_ms"],
                       "open_ms": [hit["latency_ms"] for hit in button["opened"]],
                       "same_default_top5": row["default_top5_match"]})
    public = {name: receipt[name] for name in ("app_commit", "app_sha256", "runner_sha256", "corpus_sha256")}
    with receipt_path.open("rb") as stream:
        public.update(raw_receipt_sha256=hashlib.file_digest(stream, "sha256").hexdigest(), rows=shared)
    payload = json.dumps(public, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    destination.write_bytes(gzip.compress(payload, mtime=0))


def score(corpus_path, public_path):
    corpus_bytes = corpus_path.read_bytes()
    if hashlib.sha256(corpus_bytes).hexdigest() != CORPUS_SHA:
        raise ValueError("Wrong corpus")
    corpus = json.loads(corpus_bytes)
    cases = corpus["cases"]
    default, historical, _, _ = load_baselines(HERE.parent / "public-1000/positions.jsonl", HERE / "context-replay.zip")
    receipt = json.loads(gzip.decompress(public_path.read_bytes()))
    if receipt["corpus_sha256"] != CORPUS_SHA or [row["id"] for row in receipt["rows"]] != [c["id"] for c in cases]:
        raise ValueError("Question coverage does not match the frozen corpus")
    items = {item["id"] for item in corpus["items"]}
    rows, same_defaults, opened, domains = [], 0, 0, Counter()
    for case, held in zip(cases, receipt["rows"], strict=True):
        key = case["id"]
        for name in ("button", "default"):
            ids = held[name]
            if len(set(ids)) != len(ids) or len(ids) > 5 or set(ids) - items:
                raise ValueError(f"Invalid {name} result at {key}")
        if len(held["open_ms"]) != len(held["button"]):
            raise ValueError(f"Missing open confirmation for {key}")
        same = held["default"] == default[key]["default"]["ids"]
        if same != held["same_default_top5"]:
            raise ValueError(f"Published default baseline differs from the original comparison at {key}")
        same_defaults += same
        opened += len(held["open_ms"])
        domains[case["dataset"]] += 1
        rows.append({**case, "default": {"ids": held["default"]}, "button": {"ids": held["button"]},
                     "deep_context": historical[key]["pages"]["deep_context"]})
    summary = {name: group_metrics(group) for name, group in {
        "with_source": [r for r in rows if r["accept"]], "answer_no": [r for r in rows if r["kind"] == "no"],
        "withheld": [r for r in rows if not r["accept"]],
    }.items()}
    summary.update(cases=len(rows), datasets=dict(domains), same_defaults=same_defaults, opened=opened,
                   latency_ms={name: latency(r[name + "_ms"] for r in receipt["rows"])
                               for name in ("button", "default")})
    summary["latency_ms"]["open_item"] = latency(ms for row in receipt["rows"] for ms in row["open_ms"])
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", required=True, type=Path)
    parser.add_argument("--pages", required=True, type=Path)
    parser.add_argument("--export-from", type=Path, help="First export a complete live receipt to --pages.")
    args = parser.parse_args()
    if args.export_from:
        export(args.export_from, args.pages)
    print(json.dumps(score(args.corpus, args.pages), ensure_ascii=False, indent=2))
