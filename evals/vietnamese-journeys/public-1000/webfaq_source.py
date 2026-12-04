"""Read Vietnamese FAQ pairs from the WebFAQ v1 public snapshot."""

import hashlib
import json
import re
from collections.abc import Iterator
from pathlib import Path
from unicodedata import combining, normalize
from urllib.parse import urlsplit

DATASET_URL = "https://huggingface.co/datasets/PaDaS-Lab/webfaq"
REVISION = "692dd5d911a9f0172215e82e5fa1fb1fc2cc9c6e"
DATA_PATH = "data/vie.jsonl"
DATA_URL = f"{DATASET_URL}/resolve/{REVISION}/{DATA_PATH}"
FILE_NAME = "webfaq-v1-vie.jsonl"
FILE_SHA256 = "040a4e4499999d42ac0c80b1dc48211fb07fb3c06fdb0257f34dffb5be38c422"
DOWNLOADS = [(FILE_NAME, DATA_URL, FILE_SHA256)]
PAPER_URL = "https://arxiv.org/abs/2502.20936"
LICENSE = "CC-BY-4.0"
LICENSE_URL = "https://creativecommons.org/licenses/by/4.0/"

# Explicit domains keep the pool within identifiable services, institutions and publications.
DOMAINS = {
    "education": {
        "americanstudy.edu.vn", "aptech.fpt.edu.vn", "cdndongkhoi.edu.vn", "cs2.ftu.edu.vn",
        "danang.hou.edu.vn", "etest.edu.vn", "funix.edu.vn", "hoc247.edu.vn", "huaf.edu.vn",
        "issp.edu.vn", "jes.edu.vn", "langmaster.edu.vn", "maac.edu.vn", "res.edu.vn",
        "riki.edu.vn", "swinburne-vn.edu.vn", "think.edu.vn", "ts.vhu.edu.vn",
        "tuyensinh.uel.edu.vn", "weset.edu.vn", "wiseenglish.edu.vn", "worldkids.edu.vn",
    },
    "travel": {
        "agoda.com", "agotourist.com", "airasia.com", "bestprice.vn", "booking.com",
        "dalat-info.vn", "expedia.com.vn", "khachsan.chudu24.com", "mytour.vn",
        "redbus.vn", "ticotravel.com.vn", "tripadvisor.com.vn", "tripmap.vn", "vexere.com",
        "vi.hotels.com", "virail.vn", "vivuninhbinh.com", "vivuquangninh.com", "vn.trip.com",
    },
    "electronics": {
        "123host.vn", "aws.amazon.com", "bkhost.vn", "cellphones.com.vn",
        "dienthoaivui.com.vn", "fpt123.net", "hoangbaokhoa.com", "icar.vn", "kyma.vn",
        "lapinternetfpt.vn", "mdigi.vn", "thanhtrungmobile.vn", "viettablet.com", "wiki.tino.org",
    },
    "services": {
        "5office.vn", "btaskee.com", "fptdo.com", "hopnhat.com.vn", "jobsgo.vn",
        "liveagent.vn", "mekongsoft.com.vn", "mona.media", "officesaigon.vn", "ship24.com",
    },
    "everyday": {
        "cachnaumonngon.com", "cleanipedia.com", "dienlanhhk.com", "dienmaythanhan.vn",
        "hita.com.vn", "kidsplaza.vn", "nanofilm.com.vn", "rapchieuphim.com",
        "suadieuhoa.edu.vn", "vietthethao.com",
    },
}
DOMAIN_TOPICS = {host: topic for topic, hosts in DOMAINS.items() for host in hosts}
EXCLUDED_TOPICS = {
    "Banking, Financial Services and Insurance",
    "Healthcare Services, Wellness and Lifestyle",
    "Legal Services, Regulations and Government",
}
EXCLUDED_TEXT = re.compile(
    r"\b(?:bac si|benh nhan|chong chi dinh|lieu dung|ke don|duoc pham|thuoc ke don|"
    r"thuoc uong|khang sinh|vac xin|viem gan|mang thai|pha thai|ung thu|chan doan|"
    r"ca cuoc|ca do|soi keo|danh bac|casino|sex|khieu dam|ma tuy|"
    r"sung dan|sung ngan|sung truong|vu khi|thuoc no|bom min|tu tu|tu sat|"
    r"cccd|cmnd|can cuoc cong dan|so ho chieu|ma so thue ca nhan|tai khoan ngan hang)\b"
)
CONTACT = re.compile(
    r"[\w.+%-]+@[\w.-]+\.[a-zA-Z]{2,}|"
    r"(?<!\w)(?:\+?84|0)[ .-]?(?:\d[ .-]?){8,9}\d(?!\w)|"
    r"(?<!\w)\d{12}(?!\w)|\b(?:https?://|www\.)",
    re.IGNORECASE,
)
MARKUP = re.compile(r"</?[a-zA-Z][^>]*>|\[/?(?:url|img)[^\]]*\]")
CONTEXT_DEPENDENT = re.compile(
    r"^(?:anh ay|ba ay|co ay|ong ay|cai nay|dieu nay|viec nay|day la gi|"
    r"noi tren|loai nay|san pham nay|chuong trinh nay|dich vu nay|tai day)\b"
)
UNCLEAR_QUERY = re.compile(
    r"\b(?:train giua|train tu|san pham nay|may nay|con nay|binh nay|ben minh|"
    r"shop oi|shop thu|so dien thoai lien he cong ty|kiem tra gia phong ngay hom nay)\b"
)


def _text_key(value: str) -> str:
    letters = "".join(char for char in normalize("NFD", value.lower()) if not combining(char))
    return " ".join(re.findall(r"[^\W_]+", letters.replace("đ", "d")))


def _host(url) -> str | None:
    if url.scheme not in {"http", "https"} or url.username is not None:
        return None
    return (url.hostname or "").removeprefix("www.")


def _quality_pair(question: str, answer: str) -> str | None:
    if (not question.endswith("?") or "\n" in question or question != question.strip()
            or "??" in question or "\u200b" in question):
        return None
    if not 24 <= len(question) <= 230 or not 85 <= len(answer) <= 1600:
        return None
    if CONTACT.search(question) or CONTACT.search(answer) or MARKUP.search(answer):
        return None
    query_key, answer_key = _text_key(question), _text_key(answer)
    if not 7 <= len(query_key.split()) <= 32 or len(answer_key.split()) < 15:
        return None
    if sum(combining(char) != 0 for char in normalize("NFD", question)) < 3:
        return None
    if sum(combining(char) != 0 for char in normalize("NFD", answer)) < 6:
        return None
    if (CONTEXT_DEPENDENT.search(query_key) or UNCLEAR_QUERY.search(query_key)
            or EXCLUDED_TEXT.search(f"{query_key} {answer_key}")):
        return None
    if f" {query_key} " in f" {answer_key} ":
        return None
    return query_key


def load(raw_dir: str | Path) -> Iterator[dict]:
    """Yield QA pairs without altering the source question, answer or URL."""
    path = Path(raw_dir) / FILE_NAME
    with path.open("rb") as raw:
        digest = hashlib.file_digest(raw, "sha256").hexdigest()
        if digest != FILE_SHA256:
            raise ValueError(f"{path}: expected SHA-256 {FILE_SHA256}, got {digest}")
        raw.seek(0)
        seen_questions = set()
        seen_ids = set()
        for row_index, line in enumerate(raw):
            entry = json.loads(line)
            origin = _host(urlsplit(entry["origin"]))
            category = DOMAIN_TOPICS.get(origin)
            if not category or entry.get("topic") in EXCLUDED_TOPICS:
                continue
            url = entry["url"]
            page = urlsplit(url)
            if _host(page) != origin or page.query or not page.path:
                continue
            question, answer = entry["question"], entry["answer"]
            question_key = _quality_pair(question, answer)
            upstream_id = entry["id"]
            if not question_key or question_key in seen_questions or upstream_id in seen_ids:
                continue
            seen_questions.add(question_key)
            seen_ids.add(upstream_id)
            yield {
                "id": f"webfaq-{upstream_id}",
                "source": "webfaq",
                "query": question,
                "title": origin,
                "note": answer,
                "answers": [answer],
                "spans": [{"start": 0, "text": answer}],
                "url": url,
                "origin_url": url,
                "group": origin,
                "category": category,
                "topic": entry.get("topic"),
                "question_type": entry.get("question_type"),
                "locator": {"file": DATA_PATH, "id": upstream_id, "row": row_index, "revision": REVISION},
            }
