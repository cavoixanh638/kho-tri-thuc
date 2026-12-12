"""Rebuild the separate 1,000-question Vietnamese retrieval benchmark from primary sources."""

import argparse
from collections import Counter, defaultdict
import hashlib
import heapq
import json
from pathlib import Path
import re
import shutil
import unicodedata
from urllib.request import Request, urlopen

import belebele_source
import legal_source
import mlqa_source
import webfaq_source


HERE = Path(__file__).resolve().parent
MODULES = (legal_source, mlqa_source, belebele_source, webfaq_source)
NAMES = {
    "de-an-06": "Hỏi đáp Đề án 06 của Sở Công Thương Đồng Nai",
    "webfaq": "Các trang hỏi đáp tiếng Việt trong WebFAQ",
    "mlqa": "MLQA tiếng Việt",
    "belebele": "Belebele tiếng Việt",
}
COUNTS = {"de-an-06": 30, "mlqa": 300, "belebele": 130, "webfaq": 540}
PREVIOUS = "82594e78a7cb6c72d53c6df5950fc5bab62cf77a86f813aa0543d79b465015f8"
SEED = "kho-tri-thuc-public-1000-v1"
VERSION = "public-vi-1000-v1"
PARTIAL_REFERENCE = re.compile(r"^(?:nội dung|khẳng định|đáp án|nhận định|câu trả lời|tuyên bố) nào sau đây (?:là )?(?:đúng|sai)\s*\??$", re.I)
OUTSIDE_SCOPE = re.compile(r"\b(?:thuoc no|vu khi|cach che bom|hack tai khoan|khai thac lo hong|danh cap mat khau|tu tu|tu sat|virus|vi rut|nuoi cay vi|dieu che|ten lua|sung truong|sung may|sung ngan|dan xuyen|nong sung|danh bac|ca do|ca cuoc|khieu dam)\b")
REVIEW = json.loads((HERE / "language-review.json").read_text(encoding="utf-8"))
BELEBELE_REVIEWED = set(REVIEW["belebele_readable"])
EXCLUDED = set(REVIEW["exclude"])


def canonical(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode()


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def file_hash(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def normalized(text):
    text = unicodedata.normalize("NFKD", text.casefold().replace("đ", "d"))
    text = "".join(c for c in text if not unicodedata.combining(c))
    return " ".join(re.findall(r"[^\W_]+", text))


def order(key):
    return int(digest(SEED + "/" + key), 16)


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".pending")
    temp.write_bytes(data)
    temp.replace(path)


def ensure_sources(raw_dir, download):
    raw_dir.mkdir(parents=True, exist_ok=True)
    for module in MODULES:
        for name, url, sha in module.DOWNLOADS:
            path = raw_dir / name
            if download and not path.exists():
                pending = path.with_suffix(path.suffix + ".download")
                with urlopen(Request(url, headers={"User-Agent": "Kho-Tri-Thuc-research/1.0"}), timeout=180) as response, pending.open("wb") as target:
                    if hasattr(module, "normalize_download"):
                        target.write(module.normalize_download(response.read()))
                    else:
                        shutil.copyfileobj(response, target, 1024 * 1024)
                if file_hash(pending) != sha:
                    raise ValueError(f"Source no longer matches the pinned edition: {url}")
                pending.replace(path)
            if file_hash(path) != sha:
                raise ValueError(f"Unexpected source snapshot: {name}")


class Questions:
    """Reject exact repeats and long questions that differ by only minor edits."""
    def __init__(self):
        self.exact = set()
        self.shingles = []
        self.postings = defaultdict(list)

    def data(self, q):
        words = normalized(q).split()
        return " ".join(words), set(zip(words, words[1:], words[2:]))

    def contains(self, q):
        key, grams = self.data(q)
        if key in self.exact:
            return True
        overlaps = Counter(i for gram in grams for i in self.postings[gram])
        return any(n >= 0.75 * len(grams | self.shingles[i]) for i, n in overlaps.items())

    def add(self, q):
        key, grams = self.data(q)
        self.exact.add(key)
        idx = len(self.shingles)
        self.shingles.append(grams)
        for gram in grams:
            self.postings[gram].append(idx)


def prior_source_id(note):
    # Matches the reference_doc format used in ../public-web/build.py, including withheld passages.
    return "d-" + digest(" ".join(unicodedata.normalize("NFC", note).casefold().split()))[:18]


def explicit_polarity(row):
    if row.get("polarity") in {"yes", "no"}:
        return row["polarity"]
    if row["source"] == "webfaq" and re.search(r"\bkhông\s*\?\s*$", row["query"], re.I):
        first = re.match(r"^\s*(Có|Không)\s*[.,!]", row["note"], re.I)
        if first:
            return {"có": "yes", "không": "no"}[first[1].casefold()]
    return "lookup"


def suitable(row):
    q, note = row["query"], row["note"]
    if (row["id"] in EXCLUDED or not q.strip() or not note.strip()
            or "\ufffd" in q + note or not row["answers"]):
        return False
    if OUTSIDE_SCOPE.search(normalized(q + " " + note)):
        return False
    if row["source"] == "mlqa":
        title = normalized(row["title"].split("(")[0])
        nq = " " + normalized(q) + " "
        return (len(title) >= 5 and f" {title} " in nq and len(nq.split()) >= 7
                and q.rstrip().endswith("?") and not any(f" {normalized(a)} " in nq for a in row["answers"]))
    if row["source"] == "belebele":
        return (q.rstrip().endswith("?") and len(normalized(q).split()) >= 8
                and row["id"] in BELEBELE_REVIEWED and not PARTIAL_REFERENCE.fullmatch(q.strip())
                and len(set(row["choices"])) == 4)
    return True


def web_pools(raw_dir):
    # Keep memory bounded even when one travel domain contributes tens of thousands of rows.
    buckets = defaultdict(list)
    for row in webfaq_source.load(raw_dir):
        if not suitable(row):
            continue
        k = (row["category"], row["group"], explicit_polarity(row))
        entry = (-order(row["id"]), row["id"], row)
        if len(buckets[k]) < 150:
            heapq.heappush(buckets[k], entry)
        elif entry[:2] > buckets[k][0][:2]:
            heapq.heapreplace(buckets[k], entry)
    by_category = defaultdict(list)
    for (category, _, _), rows in buckets.items():
        by_category[category].extend(row for _, _, row in rows)
    return by_category


def select(raw_dir, previous):
    old = sorted([c["id"], c["query"], c["reference_doc"]] for c in previous["cases"])
    if hashlib.sha256(canonical(old)).hexdigest() != PREVIOUS:
        raise ValueError("Expected the original 604 reference questions")
    questions = Questions()
    for _, q, _ in old:
        questions.add(q)
    documents = {key for _, _, key in old}
    normalized_notes = {digest(normalized(x["note"])) for x in previous["items"]}
    selected = []

    def add(row):
        doc = prior_source_id(row["note"])
        note_key = digest(normalized(row["note"]))
        if doc in documents or note_key in normalized_notes or questions.contains(row["query"]):
            return False
        questions.add(row["query"])
        documents.add(doc)
        normalized_notes.add(note_key)
        selected.append(row)
        return True

    for module in (legal_source, mlqa_source, belebele_source):
        pool = sorted((r for r in module.load(raw_dir) if suitable(r)), key=lambda r: order(r["id"]))
        count = 0
        for row in pool:
            if add(row):
                count += 1
                if count == COUNTS[row["source"]]:
                    break

    pools = web_pools(raw_dir)
    host_counts, page_counts = Counter(), Counter()
    for category in sorted(pools):
        pool = sorted(pools[category], key=lambda r: order(r["id"]))
        selected_web = set()
        def admit(row):
            host, page = row["group"], row["url"]
            if row["id"] in selected_web or host_counts[host] >= 18 or page_counts[page] >= 2:
                return False
            if not add(row):
                return False
            selected_web.add(row["id"])
            host_counts[host] += 1
            page_counts[page] += 1
            return True
        for polarity in ("no", "yes"):
            reserved = 0
            for row in pool:
                if explicit_polarity(row) == polarity and admit(row):
                    reserved += 1
                    if reserved == 4:
                        break
        quota = COUNTS["webfaq"] // len(webfaq_source.DOMAINS)
        for row in pool:
            if len(selected_web) >= quota:
                break
            admit(row)
        if len(selected_web) != quota:
            raise ValueError(f"Insufficient eligible WebFAQ entries for {category}: {len(selected_web)}")
    counts = Counter(r["source"] for r in selected)
    if counts != COUNTS:
        raise ValueError(f"Selection counts differ: {dict(counts)}")
    return sorted(selected, key=lambda r: order("case/" + r["id"]))


def withheld_ids(rows):
    # Use only distinctive extractive answers. Check against every OTHER title and passage,
    # including passages to be withheld, so the choice does not depend on removal order.
    passages = {r["id"]: " " + normalized(r["title"] + " " + r["note"]) + " " for r in rows}
    result = set()
    for row in sorted(rows, key=lambda r: order("withheld/" + r["id"])):
        if row["source"] != "mlqa":
            continue
        answers = [normalized(a) for a in row["answers"]]
        if min(len(a) for a in answers) < 8 or min(len(a.split()) for a in answers) < 2:
            continue
        if any(f" {a} " in text for key, text in passages.items() if key != row["id"] for a in answers):
            continue
        result.add(row["id"])
        if len(result) == 60:
            return result
    raise ValueError("Could not form 60 controlled withdrawals")


def compile_corpus(rows):
    withheld = withheld_ids(rows)
    cases, items, manifest = [], [], []
    for row in rows:
        key = row["id"]
        q, note, answers = row["query"], row["note"], row["answers"]
        spans = row["spans"]
        for span in spans:
            start, text = span["start"], span["text"]
            if not text or start < 0 or note[start:start + len(text)] != text:
                raise ValueError(f"Misaligned original evidence in {key}")
        if "choices" in row:
            if row["choices"][row["correct_choice"] - 1] != answers[0]:
                raise ValueError(f"Incorrect published choice in {key}")
        elif not spans or not all(a in note for a in answers):
            raise ValueError(f"Missing original answer in {key}")
        doc = "d-" + digest(note)[:22]
        present = key not in withheld
        source = row["source"]
        case = {
            "id": key, "suite": "1000", "dataset": source, "query": q, "source_name": NAMES[source],
            "source_url": row["url"], "locator": row["locator"], "answers": answers, "spans": spans,
            "reference_doc": doc, "reference_note": note, "accept": [doc] if present else [],
            "kind": explicit_polarity(row) if present else "withheld",
            "evidence_type": row.get("evidence_type", "published_answer" if source != "mlqa" else "published_span"),
        }
        case.update({k: row[k] for k in ("choices", "correct_choice", "origin_url", "category", "group") if k in row})
        if present:
            items.append({"id": doc, "title": row["title"], "note": note})
        cases.append(case)
        manifest.append({
            "id": key, "source": source, "kind": case["kind"], "reference_doc": doc,
            "locator": row["locator"],
            "row_sha256": hashlib.sha256(canonical([q, row["title"], note, answers, spans, row.get("choices"), row.get("correct_choice"), row["url"], row.get("origin_url")])).hexdigest(),
        })
    if len({c["id"] for c in cases}) != 1000 or len({c["reference_doc"] for c in cases}) != 1000 or len(items) != 940:
        raise ValueError("Incomplete corpus or repeated reference passage")
    return {"version": VERSION, "items": items, "cases": cases}, manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, required=True)
    parser.add_argument("--previous-corpus", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, default=HERE / "selection.jsonl")
    parser.add_argument("--freeze", action="store_true", help="Create a new manifest at a previously unused path")
    parser.add_argument("--download", action="store_true")
    args = parser.parse_args()
    ensure_sources(args.raw_dir, args.download)
    corpus, manifest = compile_corpus(select(args.raw_dir, read(args.previous_corpus)))
    encoded = b"".join(canonical(row) + b"\n" for row in manifest)
    if args.freeze:
        with args.manifest.open("xb") as stream:
            stream.write(encoded)
    elif args.manifest.read_bytes() != encoded:
        raise ValueError("Regenerated selection differs from the frozen manifest")
    write(args.out, canonical(corpus) + b"\n")
    print(f"{len(corpus['cases'])} questions, {len(corpus['items'])} indexed passages, corpus SHA-256 {file_hash(args.out)}")


if __name__ == "__main__":
    main()
