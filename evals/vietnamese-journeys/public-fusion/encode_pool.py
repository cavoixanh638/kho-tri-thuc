"""Score real candidates from both saved search runs, without consulting the answer key."""

import argparse
import hashlib
import json
from pathlib import Path
import sys
from time import perf_counter


ROOT = Path(__file__).resolve().parents[3]
APP_DEPTH = 3
QLVB_DEPTH = 8


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_bytes().decode("utf-8-sig"))


def keyed(rows):
    result = {row["id"]: row for row in rows}
    if len(result) != len(rows):
        raise ValueError("Duplicate input ID")
    return result


def candidates(app, qlvb):
    page = app["expanded"] if app["offered"] else app["default"]
    ids = qlvb["ranked"][:QLVB_DEPTH] + page["ids"][:APP_DEPTH]
    return list(dict.fromkeys(ids))


def line(row):
    return json.dumps(row, ensure_ascii=False, separators=(",", ":")).encode() + b"\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("corpus", "app", "qlvb", "model-dir", "out"):
        parser.add_argument("--" + name, required=True, type=Path)
    args = parser.parse_args()
    sys.path.insert(0, str(ROOT / "apps/backend"))
    from search import prepare_bge, reranking

    digest = sha(args.corpus)
    corpus, stock, native = read(args.corpus), read(args.app), read(args.qlvb)
    if stock["corpus"]["sha256"] != digest or native["corpus_sha256"] != digest:
        raise ValueError("Input runs use different corpora")
    cases, app, qlvb = keyed(corpus["cases"]), keyed(stock["results"]), keyed(native["cases"])
    if cases.keys() != app.keys() or cases.keys() != qlvb.keys():
        raise ValueError("Incomplete input runs")
    items = keyed(corpus["items"])
    passages = {key: "\n".join(item[k] for k in ("title", "description", "note") if item.get(k))[:reranking.MAX_PASSAGE_CHARS]
                for key, item in items.items()}
    pins = prepare_bge.MODEL_FILES
    if not all(prepare_bge.matches_pin(args.model_dir / f, size, pin) for f, (size, pin) in pins.items()):
        raise ValueError("Missing or modified BGE model files")
    header = {"type": "metadata", "corpus_sha256": digest, "app_sha256": sha(args.app),
              "qlvb_sha256": sha(args.qlvb), "app_depth": APP_DEPTH, "qlvb_depth": QLVB_DEPTH,
              "bge": prepare_bge.MODEL_REPOSITORY, "revision": prepare_bge.MODEL_REVISION,
              "tokens": reranking.MAX_TOKENS, "passage_chars": reranking.MAX_PASSAGE_CHARS,
              "precision": 6, "runner_sha256": sha(Path(__file__))}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    pending = args.out.with_suffix(".partial.jsonl")
    existing = args.out if args.out.exists() else pending
    done = {}
    if existing.exists():
        lines = existing.read_bytes().splitlines(keepends=True)
        if not lines or json.loads(lines[0]) != header:
            raise ValueError("Existing scores have different inputs, model or settings")
        # A terminated writer may have left an incomplete final line.
        if not lines[-1].endswith(b"\n") and existing == pending:
            lines.pop()
            pending.write_bytes(b"".join(lines))
        done = keyed([json.loads(value) for value in lines[1:]])
        if not done.keys() <= cases.keys():
            raise ValueError("Bad checkpoint IDs")
        for key, row in done.items():
            if row["ids"] != candidates(app[key], qlvb[key]) or len(row["ids"]) != len(row["logits"]):
                raise ValueError(f"Bad checkpoint row for {key}")
        if existing == args.out:
            if len(done) != len(cases):
                raise ValueError("Final output is incomplete")
            print(f"Validated {len(done)} completed queries", flush=True)
            return
    if not pending.exists():
        pending.write_bytes(line(header))
    model = reranking._BgeReranker(args.model_dir)
    model.scores("tìm tài liệu", ["tài liệu đã chọn"])
    with pending.open("ab") as output:
        for index, (key, case) in enumerate(cases.items(), 1):
            if key in done:
                continue
            ids = candidates(app[key], qlvb[key])
            query = case["query"].strip()
            if query != app[key]["query"].strip() or not all(doc in items for doc in ids):
                raise ValueError(f"Mismatch between candidate runs for {key}")
            start = perf_counter()
            scores = model.scores(query, [passages[doc] for doc in ids]) if ids else ()
            elapsed = (perf_counter() - start) * 1000
            output.write(line({"id": key, "ids": ids, "logits": [round(s, 6) for s in scores],
                               "elapsed_ms": round(elapsed, 3)}))
            output.flush()
            if index % 50 == 0 or index == len(cases):
                print(f"Scored {index}/{len(cases)}", flush=True)
    pending.replace(args.out)


if __name__ == "__main__":
    main()
