"""Project a public corpus to randomly ordered, opaque questions for cue construction."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
from secrets import SystemRandom
from uuid import uuid4


BLIND_ID = re.compile(r"q-[0-9a-f]{32}\Z")


def projection_order(size, corpus_digest, receipt_path):
    if receipt_path is None:
        offsets = list(range(size))
        SystemRandom().shuffle(offsets)
        return [(offset, "q-" + uuid4().hex) for offset in offsets]
    with receipt_path.open(encoding="utf-8-sig") as handle:
        receipt = json.load(handle)
    if receipt["corpus_sha256"] != corpus_digest:
        raise ValueError("The corpus SHA-256 differs from the offset receipt")
    order = receipt["case_offsets"]
    if sorted(offset for offset, _ in order) != list(range(size)):
        raise ValueError("Offset receipt must list each case offset exactly once")
    ids = [opaque for _, opaque in order]
    if len(set(ids)) != size or not all(BLIND_ID.fullmatch(opaque) for opaque in ids):
        raise ValueError("Offset receipt must have unique opaque question IDs")
    return order


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", type=Path, required=True)
    parser.add_argument("--questions", type=Path, required=True, help="Shareable JSONL projection")
    parser.add_argument("--id-map", type=Path, required=True, help="Private scoring map; keep it outside cue inputs")
    receipts = parser.add_mutually_exclusive_group()
    receipts.add_argument("--offset-receipt", type=Path, help="Reproduce a frozen projection from question offsets")
    receipts.add_argument("--save-offset-receipt", type=Path, help="Save IDs and offsets without question text")
    args = parser.parse_args()

    outputs = [args.questions, args.id_map]
    if args.save_offset_receipt:
        outputs.append(args.save_offset_receipt)
    if len({path.resolve() for path in outputs}) != len(outputs) or any(path.exists() for path in outputs):
        parser.error("Output filenames must be distinct and free")
    corpus = args.corpus.read_bytes()
    corpus_digest = sha256(corpus).hexdigest()
    cases = [(row["id"], row["query"]) for row in json.loads(corpus)["cases"]]
    if len({key for key, _ in cases}) != len(cases):
        parser.error("Corpus case IDs must be unique")

    order = projection_order(len(cases), corpus_digest, args.offset_receipt)
    id_map = {}
    with args.questions.open("x", encoding="utf-8", newline="\n") as handle:
        for offset, opaque in order:
            key, question = cases[offset]
            id_map[opaque] = key
            handle.write(json.dumps({"id": opaque, "question": question}, ensure_ascii=False) + "\n")
    with args.id_map.open("x", encoding="utf-8", newline="\n") as handle:
        json.dump(id_map, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
    if args.save_offset_receipt:
        with args.save_offset_receipt.open("x", encoding="utf-8", newline="\n") as handle:
            json.dump({"corpus_sha256": corpus_digest, "case_offsets": order}, handle)
            handle.write("\n")


if __name__ == "__main__":
    main()
