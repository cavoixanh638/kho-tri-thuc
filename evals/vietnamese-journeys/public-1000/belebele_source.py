"""Read the Vietnamese edition directly from the authors' Belebele release."""

import hashlib
import json
from pathlib import Path
from urllib.parse import urlsplit
from zipfile import ZipFile


ARCHIVE = "Belebele.zip"
URL = "https://dl.fbaipublicfiles.com/belebele/Belebele.zip"
DIGEST = "c645e750e111404806751509b5aa3f808a01e6029cd225d37e966dc694aca9e4"
MEMBER = "Belebele/vie_Latn.jsonl"
DOWNLOADS = [(ARCHIVE, URL, DIGEST)]


def load(raw_dir):
    with (Path(raw_dir) / ARCHIVE).open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != DIGEST:
            raise ValueError("Unexpected Belebele archive")
        stream.seek(0)
        with ZipFile(stream) as archive, archive.open(MEMBER) as member:
            for line, raw in enumerate(member, 1):
                obj = json.loads(raw)
                choices = [obj[f"mc_answer{i}"] for i in range(1, 5)]
                correct = int(obj["correct_answer_num"])
                if obj["dialect"] != "vie_Latn" or correct not in range(1, 5) or not all(choices):
                    raise ValueError(f"Invalid answer or language in {MEMBER} line {line}")
                origin = obj["link"]
                yield {
                    "id": f"belebele-vi-{line:04}", "source": "belebele",
                    "query": obj["question"], "title": urlsplit(origin).hostname,
                    "note": obj["flores_passage"], "answers": [choices[correct - 1]],
                    "choices": choices, "correct_choice": correct,
                    "spans": [], "evidence_type": "passage_with_correct_choice",
                    "url": URL, "origin_url": origin,
                    "locator": {"file": MEMBER, "line": line, "question_number": obj["question_number"]},
                }
