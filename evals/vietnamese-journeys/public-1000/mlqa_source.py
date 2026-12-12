"""Read the original Vietnamese questions and contexts in Meta's MLQA V1."""

import hashlib
import json
from collections.abc import Iterator
from pathlib import Path
from zipfile import ZipFile

ARCHIVE_NAME = "MLQA_V1.zip"
ARCHIVE_URL = "https://dl.fbaipublicfiles.com/MLQA/MLQA_V1.zip"
ARCHIVE_SHA256 = "246e8089933d13007fe80684d5c5c0713d6834cf8b3b4a0ec7c66f0a0d2baac8"
DOWNLOADS = [(ARCHIVE_NAME, ARCHIVE_URL, ARCHIVE_SHA256)]

PROJECT_URL = "https://github.com/facebookresearch/MLQA"
PAPER_URL = "https://aclanthology.org/2020.acl-main.653/"
LICENSE = "CC-BY-SA-3.0"
LICENSE_URL = "https://creativecommons.org/licenses/by-sa/3.0/"


def load(raw_dir: str | Path) -> Iterator[dict]:
    """Yield MLQA vi-vi records with code-point offsets into untouched contexts."""
    archive_path = Path(raw_dir) / ARCHIVE_NAME
    with archive_path.open("rb") as raw:
        digest = hashlib.file_digest(raw, "sha256").hexdigest()
        if digest != ARCHIVE_SHA256:
            raise ValueError(f"{archive_path}: expected SHA-256 {ARCHIVE_SHA256}, got {digest}")
        raw.seek(0)
        with ZipFile(raw) as archive:
            for split in ("dev", "test"):
                member = f"MLQA_V1/{split}/{split}-context-vi-question-vi.json"
                with archive.open(member) as source:
                    document = json.load(source)
                yield from _records(document["data"], split, member)


def _records(articles: list[dict], split: str, member: str) -> Iterator[dict]:
    for article_index, article in enumerate(articles):
        for paragraph_index, paragraph in enumerate(article["paragraphs"]):
            context = paragraph["context"]
            for question_index, question in enumerate(paragraph["qas"]):
                upstream_id = question["id"]
                spans = []
                for answer in question["answers"]:
                    start, text = answer["answer_start"], answer["text"]
                    if not text or start < 0 or context[start : start + len(text)] != text:
                        raise ValueError(f"{member}: invalid answer span for {upstream_id}")
                    spans.append({"start": start, "text": text})
                if not spans:
                    raise ValueError(f"{member}: missing answer for {upstream_id}")

                yield {
                    "id": f"mlqa-{upstream_id}",
                    "source": "mlqa",
                    "query": question["question"],
                    "title": article["title"],
                    "note": context,
                    "answers": [span["text"] for span in spans],
                    "spans": spans,
                    "url": ARCHIVE_URL,
                    "locator": {
                        "file": member,
                        "id": upstream_id,
                        "split": split,
                        "article": article_index,
                        "paragraph": paragraph_index,
                        "question": question_index,
                    },
                }
