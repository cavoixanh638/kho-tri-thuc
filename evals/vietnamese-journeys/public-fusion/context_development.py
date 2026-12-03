"""Build the independent Vietnamese WebFAQ source-URL calibration corpus.

The 604- and 1,000-case corpora supply only strings and hosts to exclude.
Sampling uses stable hashes, URL path structure, and site coverage.
"""

import argparse
from collections import Counter
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from urllib.parse import unquote, urlsplit

from terms import tokens

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "public-1000"))
from webfaq_source import DATA_PATH, EXCLUDED_TOPICS, FILE_SHA256, REVISION, _quality_pair


VERSION = "webfaq-url-calibration-v1"
CASES_PER_GROUP = 150
DISTRACTORS = 500
SAME_SITE_DISTRACTORS = 250
MAX_CASES_PER_SITE = 5
MAX_ITEMS_PER_SITE = 12
URL_FIELDS = ("origin_url", "source_url", "url")
TEXT_FIELDS = ("question", "query", "answer", "note", "reference_note", "evidence")
HOST_PATTERN = re.compile(r"(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z][a-z0-9-]+", re.I)
CC_SECOND_LEVEL = frozenset(
    "ac asn biz co com edu firm gen go gob gov health id ind info int k12 lg ltd me mil "
    "name ne net nic nom or org plc pro res sch".split()
)
GENERIC_PATH_WORDS = frozenset(
    "about answer answers article articles ask blog cau chinh contact default detail dia dich "
    "dan dap document documents download faq faqs gioi he help hoi home htm html huong index jsp "
    "la lien mac main news page pages pham php post posts question questions san support thac "
    "tet thieu tin toc trang tuc vi vie vn vu www aspx".split()
)


@dataclass(frozen=True, slots=True)
class Source:
    row: int
    upstream_id: str
    url: str
    url_key: tuple[str, str]
    host: str
    site: str
    question: str
    answer: str
    question_key: str
    answer_key: str
    path_group: str
    ordering: bytes

    @property
    def item_id(self):
        return f"ctx-{self.upstream_id}"

    @property
    def locator(self):
        return {"file": DATA_PATH, "id": self.upstream_id, "row": self.row, "revision": REVISION}


def text_key(value):
    return " ".join(tokens(value))


def site_key(host):
    """Group subdomains under the same site, including common country-code suffixes."""
    labels = host.split(".")
    if len(labels) >= 3 and len(labels[-1]) == 2 and labels[-2] in CC_SECOND_LEVEL:
        return ".".join(labels[-3:])
    return ".".join(labels[-2:])


def parse_url(value):
    try:
        parts = urlsplit(value)
        host = (parts.hostname or "").rstrip(".").lower().removeprefix("www.")
        port = parts.port
    except ValueError:
        return None
    if parts.scheme not in {"http", "https"} or parts.username is not None:
        return None
    if not HOST_PATTERN.fullmatch(host):
        return None
    return parts, host, port


def url_key(parsed):
    parts, host, _ = parsed
    path = re.sub(r"/+", "/", unquote(parts.path)).casefold().rstrip("/")
    return host, path


def path_group(path):
    words = set(tokens(unquote(path))) - GENERIC_PATH_WORDS
    return "content_words" if sum(len(word) >= 2 and word.isalpha() for word in words) >= 2 else "generic"


def exclusions(path, expected_cases):
    content = path.read_bytes()
    corpus = json.loads(content)
    if len(corpus["cases"]) != expected_cases:
        raise ValueError(f"Expected {expected_cases} cases in {path.name}")
    sites, urls, texts = set(), set(), set()
    for row in corpus["cases"] + corpus["items"]:
        for field in URL_FIELDS:
            if row.get(field) and (parsed := parse_url(row[field])):
                sites.add(site_key(parsed[1]))
                urls.add(url_key(parsed))
        title = row.get("title", "").strip().lower().rstrip(".").removeprefix("www.")
        if HOST_PATTERN.fullmatch(title):
            sites.add(site_key(title))
        strings = [row[field] for field in TEXT_FIELDS if row.get(field)]
        strings.extend(row.get("answers", []))
        strings.extend(span["text"] for span in row.get("spans", []))
        texts.update(filter(None, map(text_key, strings)))
    return sha256(content).hexdigest(), sites, urls, texts


def eligible_sources(raw, excluded_sites, excluded_urls, excluded_texts):
    counts = Counter()
    digest = sha256()
    sources = []
    with raw.open("rb") as stream:
        for row, line in enumerate(stream):
            digest.update(line)
            entry = json.loads(line)
            if entry.get("topic") in EXCLUDED_TOPICS:
                continue
            parsed = parse_url(entry["url"])
            origin = parse_url(entry["origin"])
            if not parsed or not origin:
                continue
            parts, host, port = parsed
            if host != origin[1] or parts.query or port not in {None, 80, 443}:
                continue
            site = site_key(host)
            key = url_key(parsed)
            if site in excluded_sites or key in excluded_urls:
                continue
            question, answer = entry["question"], entry["answer"]
            if not _quality_pair(question, answer):
                continue
            question_key, answer_key = text_key(question), text_key(answer)
            if question_key in excluded_texts or answer_key in excluded_texts:
                continue
            upstream_id = entry["id"]
            group = path_group(parts.path)
            order = sha256(f"{VERSION}\0{upstream_id}\0{entry['url']}".encode()).digest()
            sources.append(Source(row, upstream_id, entry["url"], key, host, site,
                                  question, answer, question_key, answer_key, group, order))
            counts[group] += 1
    if digest.hexdigest() != FILE_SHA256:
        raise ValueError(f"Expected WebFAQ v1 SHA-256 {FILE_SHA256} in {raw.name}, got {digest.hexdigest()}")
    return sorted(sources, key=lambda source: (source.ordering, source.row)), dict(counts)


def sample(sources):
    used_urls, used_texts, used_ids = set(), set(), set()
    per_site = Counter()

    def take(source, cap):
        if (per_site[source.site] >= cap or source.upstream_id in used_ids
                or source.url_key in used_urls or source.question_key in used_texts
                or source.answer_key in used_texts):
            return False
        used_ids.add(source.upstream_id)
        used_urls.add(source.url_key)
        used_texts.update((source.question_key, source.answer_key))
        per_site[source.site] += 1
        return True

    targets = []
    groups = Counter()
    for source in sources:
        if groups[source.path_group] < CASES_PER_GROUP and take(source, MAX_CASES_PER_SITE):
            targets.append(source)
            groups[source.path_group] += 1
        if len(targets) == 2 * CASES_PER_GROUP:
            break
    if len(targets) != 2 * CASES_PER_GROUP:
        raise ValueError(f"Insufficient distinct source URLs for the case quotas: {dict(groups)}")

    target_sites = set(per_site)
    distractors = []
    for same_site, count in ((True, SAME_SITE_DISTRACTORS), (False, DISTRACTORS - SAME_SITE_DISTRACTORS)):
        total = len(distractors) + count
        for source in sources:
            if (source.site in target_sites) == same_site and take(source, MAX_ITEMS_PER_SITE):
                distractors.append(source)
            if len(distractors) == total:
                break
        if len(distractors) != total:
            raise ValueError(f"Insufficient distinct source URLs for the distractor quota: {len(distractors)}")
    return targets, distractors


def build_bank(raw, corpus604, corpus1000):
    frozen = {str(size): exclusions(path, size) for size, path in ((604, corpus604), (1000, corpus1000))}
    sites = set.union(*(values[1] for values in frozen.values()))
    urls = set.union(*(values[2] for values in frozen.values()))
    texts = set.union(*(values[3] for values in frozen.values()))
    sources, available = eligible_sources(raw, sites, urls, texts)
    targets, distractors = sample(sources)
    inventory = sorted(targets + distractors, key=lambda source: (source.ordering, source.row))
    bank = {
        "version": VERSION,
        "items": [{"id": source.item_id, "title": source.host, "note": source.answer} for source in inventory],
        "cases": [{"id": f"context-dev-{source.upstream_id}", "query": source.question,
                   "accept": [source.item_id], "dataset": "webfaq", "kind": "lookup",
                   "path_group": source.path_group, "locator": source.locator} for source in targets],
        "distractors": [{"item_id": source.item_id, "query": source.question,
                         "path_group": source.path_group, "locator": source.locator} for source in distractors],
    }
    links = {source.item_id: source.url for source in inventory}
    sample_sites = {source.site for source in inventory}
    sample_urls = {source.url_key for source in inventory}
    sample_texts = {text for source in inventory for text in (source.question_key, source.answer_key)}
    overlap = {
        size: {"sha256": digest, "sites": len(sample_sites & frozen_sites),
               "urls": len(sample_urls & frozen_urls), "texts": len(sample_texts & frozen_texts)}
        for size, (digest, frozen_sites, frozen_urls, frozen_texts) in frozen.items()
    }
    if any(values[category] for values in overlap.values() for category in ("sites", "urls", "texts")):
        raise ValueError(f"Calibration overlaps a frozen corpus: {overlap}")
    if len(sample_urls) != len(inventory) or len(sample_texts) != 2 * len(inventory):
        raise ValueError("Calibration sources are not unique by normalized URL and text")

    site_counts = Counter(source.site for source in inventory)
    bank["audit"] = {
        "raw_sha256": FILE_SHA256,
        "eligible_rows_by_path_group": available,
        "case_path_groups": dict(Counter(source.path_group for source in targets)),
        "distractor_path_groups": dict(Counter(source.path_group for source in distractors)),
        "overlap": overlap,
        "site_count": len(site_counts),
        "case_site_count": len({source.site for source in targets}),
        "cases_with_another_note_from_same_site": sum(site_counts[source.site] > 1 for source in targets),
        "same_site_distractors": SAME_SITE_DISTRACTORS,
    }
    return bank, links


def write_json(path, value):
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2)
        handle.write("\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, required=True, help="Verified WebFAQ v1 Vietnamese JSONL")
    parser.add_argument("--corpus604", type=Path, required=True, help="Frozen 604-case corpus")
    parser.add_argument("--corpus1000", type=Path, required=True, help="Frozen 1,000-case corpus")
    parser.add_argument("--out", type=Path, required=True, help="Calibration corpus JSON")
    args = parser.parse_args()
    bank, links = build_bank(args.raw, args.corpus604, args.corpus1000)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    write_json(args.out, bank)
    write_json(args.out.with_name(f"{args.out.stem}-links.json"), links)
    print(json.dumps(bank["audit"], indent=2))


if __name__ == "__main__":
    main()
