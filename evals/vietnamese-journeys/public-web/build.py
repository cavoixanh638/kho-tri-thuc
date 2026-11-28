"""Rebuild the local research corpus from pinned upstream releases and the selected row IDs."""

import argparse
import hashlib
import json
import re
import unicodedata
from io import BytesIO
from pathlib import Path
from urllib.request import urlopen
from xml.etree import ElementTree as ET
from zipfile import ZipFile


HERE = Path(__file__).resolve().parent
SHEET = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
RELEASES = {
    "rhe": ("DoPhamPhucTinh/R2GQA", "0653933b6f28b8a05bb822997aed734f7590670e",
            "ViRHE4QA.zip", "b488a13aca768f264023be00ceb9b1882fd00a542d8f4fdb371c8dbdcf2a0da1", "ViRHE4QA"),
    "review": ("DoPhamPhucTinh/ViRe4MRC", "de7fcbfa562027a924542314be2f0918f6761b81",
               "ViRe4MRC.zip", "faed9d552f3a2df9ebf8b850594d95b0ea97980a4b0b2aee8c0d90698fbf961c", "ViRe4MRC"),
    "xquad": ("google-deepmind/xquad", "7d30520c717524000f0d9d2f9c10a069acd9d285",
              "xquad.vi.json", "f619a1eb11fb42d3ab0834259e488a65f585447ef6154437bfb7199d85161a04", "XQuAD tiếng Việt"),
}
SIZES = {"120": 120, "400": 400, "48": 48, "36": 36}


def normalized(value):
    return " ".join(unicodedata.normalize("NFC", value).casefold().split())


def check(condition, message):
    if not condition:
        raise ValueError(message)


def json_file(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf8", newline="\n")


def unpack_sheet(archive, name):
    with ZipFile(BytesIO(archive.read(name))) as book:
        strings = []
        if "xl/sharedStrings.xml" in book.namelist():
            shared = ET.fromstring(book.read("xl/sharedStrings.xml"))
            strings = ["".join(t.text or "" for t in cell.iter(SHEET + "t")) for cell in shared.iter(SHEET + "si")]
        sheet = ET.fromstring(book.read("xl/worksheets/sheet1.xml"))
        for row in sheet.iter(SHEET + "row"):
            fields = {}
            for cell in row.iter(SHEET + "c"):
                col = re.match("[A-Z]+", cell.attrib["r"])[0]
                value = cell.find(SHEET + "v")
                if value is None:
                    text = "".join(t.text or "" for t in cell.iter(SHEET + "t"))
                elif cell.get("t") == "s":
                    text = strings[int(value.text)]
                else:
                    text = value.text or ""
                if text.strip():
                    fields[col] = text.strip()
            yield int(row.attrib["r"]), fields


def load_public(raw_dir, download=False):
    rows = {}
    for source, (repo, rev, filename, digest, label) in RELEASES.items():
        path = raw_dir / filename
        if download and not path.exists():
            url = f"https://raw.githubusercontent.com/{repo}/{rev}/{filename}"
            with urlopen(url, timeout=75) as response:
                content = response.read()
            check(hashlib.sha256(content).hexdigest() == digest, f"Unexpected upstream content: {filename}")
            raw_dir.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
        check(hashlib.sha256(path.read_bytes()).hexdigest() == digest, f"Source digest mismatch: {filename}")
        url = f"https://github.com/{repo}/blob/{rev}/{filename}"
        def add(key, q, title, note, answer, span, origin, location, link=url):
            if not all((key, q, note, answer, span)):
                return
            # Annotation indices can repeat between different upstream spreadsheets.
            key = f"{source}-{key}"
            check(key not in rows, f"Duplicate input ID: {key}")
            rows[key] = dict(query=q, title=title, note=note, answer=answer, span=span,
                             dataset=source, source_name=label, source_url=link,
                             source_id=origin, locator=location)
        if source == "xquad":
            original = path.read_text(encoding="utf8")
            line_ids = {line.split('"')[3]: i for i, line in enumerate(original.splitlines(), 1) if '"id": "' in line}
            for article in json.loads(original)["data"]:
                title = article["title"].replace("_", " ")
                for n, paragraph in enumerate(article["paragraphs"], 1):
                    for qa in paragraph["qas"]:
                        answer = qa["answers"][0]
                        span, start = answer["text"], answer["answer_start"]
                        if paragraph["context"][start:start + len(span)] != span:
                            continue
                        key = qa["id"]
                        add(key, qa["question"], title, paragraph["context"], span, span,
                            key, f"{title} · đoạn {n} · {key}", f"{url}#L{line_ids[key]}")
        else:
            with ZipFile(path) as archive:
                for split in ("test", "val", "train"):
                    name = ("raw_excel/" if source == "rhe" else "ViRe4MRC/") + split + ".xlsx"
                    for n, fields in unpack_sheet(archive, name):
                        if n == 1:
                            headers = {name: col for col, name in fields.items()}
                            if source == "review" and split == "train":
                                headers["id"] = headers["Unnamed: 0"]
                            continue
                        if source == "rhe":
                            if not all(fields.get(k) for k in "ABCEFG"):
                                continue
                            origin = fields["A"].removesuffix(".0")
                            add(f"{split}-{origin}", fields["E"], fields["C"], fields["B"],
                                fields["G"], fields["F"], origin, f"{name} · dòng {n}")
                        else:
                            record = {k: fields.get(headers[k]) for k in ("id", "question", "review", "answer")}
                            if not all(record.values()):
                                continue
                            origin = record["id"]
                            check(re.fullmatch(r"(foody|phone)_\d+", origin), f"Malformed upstream ID: {origin}")
                            title = "Nhận xét về quán ăn" if origin.startswith("foody") else "Nhận xét về điện thoại"
                            add(f"{split}-{origin}", record["question"], title, record["review"], record["answer"], record["answer"],
                                origin, f"{name} · dòng {n}")
    for raw in json_file(HERE / "faq.json"):
        rows[raw["id"]] = dict(query=raw["query"], note=raw["note"], title=raw["title"],
                               answer=raw["answer"], span=raw["note"], dataset="faq", source_name=raw["source"],
                               source_url=raw["url"], source_id=raw["locator"], locator=raw["locator"])
    return rows


def doc_id(row):
    return "d-" + hashlib.sha256(normalized(row["note"]).encode()).hexdigest()[:18]


def compile_dataset(rows, selection):
    items, cases, missing, document_suites = {}, [], set(), {}
    questions = set()
    for chosen in selection:
        key, suite, kind = chosen["id"], chosen["suite"], chosen["kind"]
        check(kind in {"lookup", "yes", "no", "withheld"} and suite in SIZES, f"Unknown group: {key}")
        row = rows[key]
        text = normalized(row["query"])
        check(text not in questions and row["query"].endswith("?"), f"Invalid or duplicate question: {key}")
        questions.add(text)
        check(normalized(row["span"]) in normalized(row["note"]), f"Reference answer outside passage: {key}")
        doc = doc_id(row)
        check(document_suites.setdefault(doc, suite) == suite, f"Reference paragraph shared across suites: {key}")
        index = normalized(row["note"]).find(normalized(row["span"]))
        case = {k: row[k] for k in ("query", "dataset", "source_name", "source_url", "source_id", "locator")}
        case.update(id=key, suite=suite, kind=kind, accept=[] if kind == "withheld" else [doc],
                    answers=[row["answer"]], reference_doc=doc, evidence=row["span"],
                    evidence_start_normalized=index)
        if row["dataset"] == "faq":
            case.update(pilot=True, context_label=row["source_name"])
        elif row["dataset"] == "review":
            case["context_label"] = "Theo bài nhận xét được dẫn trong nguồn"
        if kind == "withheld":
            missing.add(doc)
        else:
            items.setdefault(doc, dict(id=doc, title=row["title"], note=row["note"],
                                       source_url=row["source_url"], source_name=row["source_name"]))
        cases.append(case)
    check(not missing.intersection(items), "A withheld source reached the index")
    indexed_texts = [normalized(item["title"] + " " + item["note"]) for item in items.values()]
    for case in cases:
        if case["kind"] == "withheld":
            for answer in case["answers"]:
                check(not any(normalized(answer) in text for text in indexed_texts),
                      f"Literal held-out answer found in another indexed document: {case['id']}")
    check({s: sum(c["suite"] == s for c in cases) for s in SIZES} == SIZES, "Incorrect suite sizes")
    check(len(questions) == sum(SIZES.values()) and sum(bool(c.get("pilot")) for c in cases) == 8, "Incomplete bank")
    check(len({c["id"] for c in cases}) == len(cases), "Duplicate source ID")
    return {"version": "public-vi-20261128-1", "items": list(items.values()), "cases": cases}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--download", action="store_true")
    args = parser.parse_args()
    data = compile_dataset(load_public(args.raw_dir, args.download), json_file(HERE / "selection.json"))
    write(args.out, data)
    print(f"{len(data['cases'])} questions, {len(data['items'])} indexed passages")


if __name__ == "__main__":
    main()
