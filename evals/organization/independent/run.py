"""G08 offline review and scoring CLI (stdlib, no database or network)."""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "apps/backend"))

from catalog.organization_evaluation import (  # noqa: E402
    blank_review, load_corpus, score, source_anchor_report,
)


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_new(path, value):
    # Do not overwrite a completed reviewer sheet or prior evidence.
    with Path(path).open("x", encoding="utf-8", newline="\n") as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2)
        handle.write("\n")


def extract_predictions(path):
    marker = "G08_PREDICTIONS_JSON="
    records = [
        json.JSONDecoder().raw_decode(line.split(marker, 1)[1])[0]
        for line in Path(path).read_text(encoding="utf-8").splitlines()
        if marker in line
    ]
    if len(records) != 1:
        raise ValueError("expected exactly one G08 predictions line from a completed test run")
    return records[0]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    prepare = sub.add_parser("prepare", help="create a blank, blinded review sheet")
    prepare.add_argument("--out", required=True)
    extract = sub.add_parser("extract", help="extract predictions from test/CI log")
    extract.add_argument("--log", required=True)
    extract.add_argument("--out", required=True)
    measure = sub.add_parser("score", help="score the locked review and source-anchor proxy")
    measure.add_argument("--predictions", required=True)
    measure.add_argument("--review", required=True)
    measure.add_argument("--out", required=True)
    args = parser.parse_args()
    corpus = load_corpus()
    if args.command == "prepare":
        write_new(args.out, blank_review(corpus))
    elif args.command == "extract":
        write_new(args.out, extract_predictions(args.log))
    else:
        predictions = read_json(args.predictions)
        review = read_json(args.review)
        write_new(args.out, {
            "human_review": score(corpus, predictions, review),
            "source_proxy": source_anchor_report(corpus, predictions),
        })


if __name__ == "__main__":
    main()
