"""Load the published Đề án 06 FAQ and its official answers from a pinned snapshot."""

import re
from html.parser import HTMLParser
from pathlib import Path


PRINT_URL = (
    "https://sct.dongnai.gov.vn/vi/news/savefile/De-an-06/"
    "de-an-06-cua-chinh-phu-tuyen-truyen-va-pho-bien-phap-luat-50-cau-hoi-thuong-gap-ve-"
    "de-an-06-cua-thu-tuong-chinh-phu-6051.html"
)
ARTICLE_URL = PRINT_URL.replace("/news/savefile/", "/news/")
SNAPSHOT = "de-an-06-dong-nai-print.html"
DOWNLOADS = [
    (SNAPSHOT, PRINT_URL, "d74e79e0a13c8b3d04d5dc52d0685215508081bd0d72cb6cb996924df0399159"),
]

QUESTION = re.compile(r"(?m)^Câu\s+(\d+)\s*[:.]\s*")
ANSWER = re.compile(r"(?m)^Trả lời\s*:\s*")
EXPLICIT_POLARITY = re.compile(r"^(Có|Không)\s*[.!:]", re.IGNORECASE)
SELECTED_QUESTIONS = {
    1, 2, 3, 4, 5, 7, 8, 13, 14, 15, 16, 17, 18, 19, 22, 23, 25,
    26, 27, 28, 29, 30, 32, 33, 35, 36, 47, 48, 49, 50,
}


def normalize_download(payload: bytes) -> bytes:
    """Remove the print template's render-time DC.Date and cron nonce lines."""
    dynamic_prefixes = (b'<meta name="DC.Date" ', b'<div id="run_cronjobs" ')
    return b"".join(
        line for line in payload.splitlines(keepends=True)
        if not line.lstrip().startswith(dynamic_prefixes)
    )


class ArticleText(HTMLParser):
    """Extract text from the print template's article, preserving paragraph breaks."""

    def __init__(self):
        super().__init__()
        self.div_depth = 0
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag == "div" and (self.div_depth or dict(attrs).get("id") == "bodytext"):
            self.div_depth += 1
        if self.div_depth and tag in {"br", "p"}:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if self.div_depth and tag in {"div", "p"}:
            self.parts.append("\n")
        if self.div_depth and tag == "div":
            self.div_depth -= 1

    def handle_data(self, data):
        if self.div_depth:
            self.parts.append(data)


def load(raw_dir):
    parser = ArticleText()
    parser.feed((Path(raw_dir) / SNAPSHOT).read_text(encoding="utf-8"))
    parser.close()
    article = "\n".join(line.strip() for line in "".join(parser.parts).splitlines() if line.strip())
    questions = list(QUESTION.finditer(article))
    expected_numbers = [*range(1, 20), *range(21, 51)]
    if [int(question[1]) for question in questions] != expected_numbers:
        raise ValueError("Expected 49 numbered questions, with question 20 absent in the source")

    for index, entry in enumerate(questions):
        number = int(entry[1])
        if number not in SELECTED_QUESTIONS:
            continue
        end = questions[index + 1].start() if index + 1 < len(questions) else len(article)
        block = article[entry.end():end]
        heading = ANSWER.search(block)
        if heading is None:
            raise ValueError(f"Missing official response for Đề án 06 FAQ question {number}")
        query = block[:heading.start()].strip()
        note = block[heading.end():].strip()
        polarity = EXPLICIT_POLARITY.match(note)
        answer = polarity[1] if polarity else note
        kind = {"có": "yes", "không": "no"}[answer.casefold()] if polarity else "lookup"
        row = {
            "id": f"de-an-06-{number:02d}",
            "source": "de-an-06",
            "query": query,
            "title": f"Đề án 06, câu {number} · Sở Công Thương Đồng Nai (2023)",
            "note": note,
            "answers": [answer],
            "spans": [{"start": 0, "text": answer}],
            "kind": kind,
            "url": ARTICLE_URL,
            "locator": f"{SNAPSHOT} #bodytext, Câu {number}",
        }
        if polarity:
            row["polarity"] = kind
        yield row
