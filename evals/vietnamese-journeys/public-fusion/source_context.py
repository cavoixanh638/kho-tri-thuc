"""Build URL pathname context from indexed notes and pinned publisher links."""

import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
import sys
import unicodedata
from urllib.parse import unquote, urlsplit
from zipfile import ZipFile

from terms import tokens


PUBLIC_1000 = Path(__file__).resolve().parents[1] / "public-1000"
sys.path.insert(0, str(PUBLIC_1000))
import belebele_source
import legal_source
import webfaq_source


JSON_STRUCTURE = re.compile(r'"(?:[^"\\]|\\.)*"|[\[\]{}]', re.S)
ARRAY_START = re.compile(r"\s*:\s*(?=\[)")
BARE_HOST = re.compile(r"(?:[a-z0-9-]+\.)+[a-z]{2,63}", re.I)
WORD = re.compile(r"[^\W_]+")
FILE_EXTENSION = re.compile(r"\.(?:aspx?|cfm|html?|jsp|pdf|php|shtml|xhtml)$", re.I)
IDENTIFIER = re.compile(
    r"(?:[0-9a-f]{16,}|[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}|[a-z]{1,2}\d{4,})", re.I
)
GENERIC_SEGMENTS = frozenset({
    "amp", "answer", "answers", "article", "articles", "bai viet", "blog", "blogs",
    "categories", "category", "cau hoi thuong gap", "chuyen muc", "common topics",
    "content", "detail", "details", "en", "en gb", "en us", "faq", "faqs", "forum",
    "gioi thieu", "help", "help desk", "hoi dap", "home", "index", "news", "nhung cau hoi thuong gap",
    "page", "pages", "post", "posts", "q a", "question", "questions", "questions and answers",
    "savefile", "search", "support", "tag", "tags", "tin tuc", "trang chu", "vi", "vi vn",
    "view", "vn", "wiki", "wp content",
})
ROUTING_WORDS = frozenset({"amp", "index", "savefile", "wiki", "html", "php"})
DATASET_HOSTS = frozenset({"github.com", "raw.githubusercontent.com", "huggingface.co", "dl.fbaipublicfiles.com"})


@dataclass(frozen=True, order=True)
class SourcePage:
    source: str
    host: str
    path: str
    original: str
    clean: str


def read_items(path):
    """Decode only the top-level items array from the trusted corpus JSON."""
    payload = path.read_text(encoding="utf-8-sig")
    depth = 0
    for token in JSON_STRUCTURE.finditer(payload):
        value = token.group()
        if value in ("{", "["):
            depth += 1
        elif value in ("}", "]"):
            depth -= 1
        elif depth == 1 and value == '"items"':
            start = ARRAY_START.match(payload, token.end())
            if start is not None:
                return json.JSONDecoder().raw_decode(payload, start.end())[0]
    raise ValueError(f"Missing corpus items: {path}")


def items_sha256(items):
    encoded = json.dumps(sorted(items, key=lambda item: item["id"]), ensure_ascii=False,
                         sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()


def note_key(text):
    return " ".join(unicodedata.normalize("NFC", text).casefold().split())


def host_key(host):
    return host.casefold().rstrip(".").removeprefix("www.")


def source_page(source, address):
    try:
        parts = urlsplit(address)
        if (parts.scheme not in {"http", "https"} or not parts.hostname
                or parts.username is not None or parts.port is not None):
            return None
    except ValueError:
        return None
    host = host_key(parts.hostname)
    if not BARE_HOST.fullmatch(host):
        return None
    return SourcePage(source, host, parts.path or "/", address, parts._replace(query="", fragment="").geturl())


def pathname_context(path):
    words = []
    for part in path.split("/"):
        try:
            segment = unicodedata.normalize("NFC", unquote(part, errors="strict")).casefold()
        except UnicodeDecodeError:
            continue
        segment = FILE_EXTENSION.sub("", segment)
        if IDENTIFIER.fullmatch(segment):
            continue
        # Drop locale and routing segments, including generic routes bearing a number.
        route = " ".join(tokens(re.sub(r"\d+\b", "", segment)))
        if route in GENERIC_SEGMENTS:
            continue
        words.extend(word for word in WORD.findall(segment) if len(word) > 1
                     and any(character.isalpha() for character in word)
                     and word not in ROUTING_WORDS and not IDENTIFIER.fullmatch(word))
    return " ".join(dict.fromkeys(words))


def checked_input(raw_dir, release):
    name, _, expected = release
    path = raw_dir / name
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
            raise ValueError(f"Source digest mismatch: {path}")
    return path, expected


def gather_pages(items, raw_dir):
    candidates = {note_key(item["note"]): set() for item in items}
    raw_digests = {}

    def record(body, source, address, origin=None):
        key = note_key(body)
        if key not in candidates:
            return
        page = source_page(source, address)
        if page is None or page.host in DATASET_HOSTS:
            return
        if origin is not None:
            publisher = source_page(source, origin)
            if publisher is None or publisher.host != page.host:
                return
        candidates[key].add(page)

    path, digest = checked_input(raw_dir, webfaq_source.DOWNLOADS[0])
    raw_digests[path.name] = digest
    with path.open("rb") as stream:
        for line in stream:
            entry = json.loads(line)
            record(entry["answer"], "webfaq", entry["url"], entry["origin"])

    path, digest = checked_input(raw_dir, belebele_source.DOWNLOADS[0])
    raw_digests[path.name] = digest
    with ZipFile(path) as archive, archive.open(belebele_source.MEMBER) as stream:
        for line in stream:
            entry = json.loads(line)
            record(entry["flores_passage"], "belebele", entry["link"])

    path, digest = checked_input(raw_dir, legal_source.DOWNLOADS[0])
    raw_digests[path.name] = digest
    article = legal_source.ArticleText()
    article.feed(path.read_text(encoding="utf-8"))
    article.close()
    text = "\n".join(line.strip() for line in "".join(article.parts).splitlines() if line.strip())
    for section in legal_source.QUESTION.split(text)[2::2]:
        # Numbered headings locate answer blocks. Only answer text participates in matching.
        _, *answer = legal_source.ANSWER.split(section, maxsplit=1)
        if answer:
            record(answer[0], "de-an-06", legal_source.ARTICLE_URL)

    return candidates, raw_digests


def context_row(item, candidates):
    row = {"id": item["id"], "source": None, "source_url": None, "context": "",
           "match": "no_original_page", "path_quality": "unavailable",
           "source_urls": 0, "compatible_pages": 0, "host_mismatches": 0}
    captured = item.get("source_url")
    if captured:
        page = source_page("captured_item", captured)
        if page is None or page.host in DATASET_HOSTS:
            row["match"] = "dataset_locator" if page else "invalid_url"
            return row
        pages = {page}
        match = "captured_url"
    else:
        pages = candidates.get(note_key(item["note"]), ())
        match = "exact_normalized_body"

    row["source_urls"] = len({page.original for page in pages})
    title = item["title"].strip()
    if BARE_HOST.fullmatch(title):
        pages = [page for page in pages if page.host == host_key(title)]
        row["host_mismatches"] = row["source_urls"] - len({page.original for page in pages})
    distinct_pages = {(page.host, page.path) for page in pages}
    row["compatible_pages"] = len(distinct_pages)
    if not distinct_pages:
        if row["host_mismatches"]:
            row["match"] = "host_mismatch"
        return row
    if len(distinct_pages) > 1:
        row["match"] = "ambiguous_pages"
        return row

    page = min(pages)
    context = pathname_context(page.path)
    row.update(source=page.source, source_url=page.clean, context=context, match=match,
               path_quality="informative" if context else "generic")
    return row


def build(items, raw_dir):
    if len({item["id"] for item in items}) != len(items):
        raise ValueError("Duplicate indexed document ID")
    candidates, raw_digests = gather_pages(items, raw_dir) if raw_dir else ({}, {})
    rows = [context_row(item, candidates) for item in items]
    informative = [row for row in rows if row["path_quality"] == "informative"]
    return {
        "version": "original-source-path-v1",
        "items_sha256": items_sha256(items),
        "rows": rows,
        "summary": {
            "documents": len(rows),
            "by_match": dict(Counter(row["match"] for row in rows)),
            "by_source": dict(Counter(row["source"] or "unresolved" for row in rows)),
            "by_path_quality": dict(Counter(row["path_quality"] for row in rows)),
            "informative_by_source": dict(Counter(row["source"] for row in informative)),
            "documents_with_multiple_source_urls": sum(row["source_urls"] > 1 for row in rows),
            "documents_with_host_mismatches": sum(row["host_mismatches"] > 0 for row in rows),
            "raw_source_sha256": raw_digests,
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", type=Path, required=True)
    parser.add_argument("--raw-dir", type=Path, help="Pinned original sources for the 1,000-question corpus")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    manifest = build(read_items(args.corpus), args.raw_dir)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    pending = args.out.with_suffix(args.out.suffix + ".pending")
    pending.write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                       encoding="utf-8", newline="\n")
    pending.replace(args.out)
    print(json.dumps(manifest["summary"], ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
