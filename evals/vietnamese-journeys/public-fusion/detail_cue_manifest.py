"""Join frozen blind cues to public case IDs without publishing questions or answers."""

import argparse
from hashlib import sha256
import json
from pathlib import Path


def read_frozen_rows(path, expected_hash):
    data = path.read_bytes()
    if sha256(data).hexdigest() != expected_hash:
        raise ValueError(f"SHA-256 differs from the receipt for {path.name}")
    rows = [json.loads(line) for line in data.splitlines()]
    keyed_rows = {row["id"]: row for row in rows}
    if len(keyed_rows) != len(rows):
        raise ValueError(f"Duplicate opaque IDs in {path.name}")
    return keyed_rows


def build_manifest(cases, receipt, cue_dir):
    offsets = sorted(receipt["case_offsets"])
    if [offset for offset, _ in offsets] != list(range(len(cases))):
        raise ValueError("Receipt case offsets do not cover the corpus")
    expected_ids = {opaque for _, opaque in offsets}
    arms = []
    for name in ("blind-hostname.jsonl", "blind-wrong-hostname.jsonl", "blind-emphasis.jsonl"):
        arm = read_frozen_rows(cue_dir / name, receipt["output_sha256"][name])
        if arm.keys() != expected_ids:
            raise ValueError(f"Opaque IDs do not cover the corpus in {name}")
        arms.append(arm)
    correct_rows, wrong_rows, emphasis_rows = arms
    rows = []
    for offset, opaque in offsets:
        case = cases[offset]
        correct, wrong, emphasis = correct_rows[opaque], wrong_rows[opaque], emphasis_rows[opaque]
        query = case["query"]
        if any(row["query_before"] != query for row in (correct, wrong, emphasis)):
            raise ValueError(f"Question differs from the corpus at offset {offset}")
        cue = emphasis["cue"]
        start = query.index(cue) if cue else None
        rows.append({
            "id": case["id"],
            "opaque_id": opaque,
            "hostname": correct["cue"],
            "wrong_hostname": wrong["cue"],
            "emphasis_span": [start, start + len(cue)] if cue else None,
            "hostname_status": correct["status"],
            "matching_rows": correct["matching_rows"],
            "distinct_valid_hosts": correct["distinct_valid_hosts"],
        })
    return {"offset_unit": "unicode_code_point", "rows": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--cue-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    receipt = json.loads(args.receipt.read_bytes())
    corpus = args.corpus.read_bytes()
    if sha256(corpus).hexdigest() != receipt["corpus_sha256"]:
        parser.error("The corpus SHA-256 differs from the receipt")
    data = build_manifest(json.loads(corpus)["cases"], receipt, args.cue_dir)
    with args.output.open("x", encoding="utf-8", newline="\n") as handle:
        handle.write('{\n  "offset_unit": "unicode_code_point",\n  "rows": [\n')
        handle.write(",\n".join("    " + json.dumps(row, ensure_ascii=False) for row in data["rows"]))
        handle.write("\n  ]\n}\n")


if __name__ == "__main__":
    main()
