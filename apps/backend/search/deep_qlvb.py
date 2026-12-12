"""QLVB-style title, body and vector retrieval over the active library scope."""

from dataclasses import asdict
import re
import unicodedata

from django.db import connection

from .queries import VISIBLE_ITEMS


DEPTH = 30
STOP = frozenset(
    "cua cho voi cac mot khong den theo tren duoi khi neu nhu hay hoac nhung "
    "nay tat boi nen vao len xuong khac nao duoc".split()
)
ABBREVIATIONS = {
    "giai phong mat bang": "gpmb", "tai dinh cu": "tdc", "cai cach hanh chinh": "cchc",
    "ngan sach nha nuoc": "nsnn", "dau tu cong": "dtc", "xay dung co ban": "xdcb",
    "phong chay chua chay": "pccc", "an toan giao thong": "atgt", "ve sinh an toan thuc pham": "vsattp",
    "bao hiem xa hoi": "bhxh", "bao hiem y te": "bhyt", "khoa hoc cong nghe": "khcn",
    "cong nghe thong tin": "cntt", "thu tuc hanh chinh": "tthc", "quy hoach chi tiet": "qhct",
    "hoi dong nhan dan": "hdnd", "kinh te xa hoi": "ktxh", "chuyen doi so": "cds",
}
_BOILER = tuple(re.compile(expression, re.I) for expression in (
    r"C\s*Ộ\s*N\s*G\s*\.?\s*H\s*[OÒ0]\s*[AÀ].{0,60}?VI\s*Ệ\s*T\s*\.?\s*NAM|CỘNG H[OÒ]A XÃ HỘI CHỦ NGHĨA VIỆT NAM",
    r"Đ[ộo]c\s*l[ậa]p\s*[-–—\s]*T[ựu]\s*do\s*[-–—\s]*H[ạa]nh\s*ph[úu]c",
    r"\nN[ơo]i nh[ậa]n\s*:[\s\S]*?(?=\n\n|\Z)",
    r"\n\s*(?:TM\.|KT\.|TL\.|Q\.)?\s*(?:(?:PHÓ )?(?:CHỦ TỊCH|GIÁM ĐỐC|CHÁNH VĂN PHÒNG)|TRƯỞNG PHÒNG|THỦ TRƯỞNG)\b[^\n]*",
    r"\(\s*Đã ký\s*\)",
))
_QUOTED = re.compile(r'["“”]([^"“”]{2,200})["“”]')


def document_inputs(document):
    """Whole-note and contextual 1,000-character windows for the second dense lane."""
    body = unicodedata.normalize("NFC", document.note)
    for pattern in _BOILER:
        body = pattern.sub(" ", body)
    body = re.sub(r"[ \t]{2,}", " ", body)
    coarse = "\n".join(part for part in (document.title, document.description[:400], body[:300]) if part.strip())
    prefix = (document.description.strip() or document.title.strip() or "Văn bản hành chính")[:400]
    chunks = []
    for start in range(0, len(body), 800):
        # The original contextual encoder used a literal backslash-n between prefix and body.
        chunks.append(f"[{prefix}]\\n{body[start:start + 1000]}")
        if start + 1000 >= len(body):
            break
    return unicodedata.normalize("NFC", coarse), tuple(chunks)


def _fold(text):
    return "".join(c for c in unicodedata.normalize("NFD", text.lower().replace("đ", "d"))
                   if not unicodedata.combining(c))


def _tsquery_parts(query):
    words = _fold(query)
    parts = []
    for phrase, abbreviation in ABBREVIATIONS.items():
        if phrase in words or abbreviation in words.split():
            parts.append(f"(({' & '.join(phrase.split())}) | {abbreviation})")
            words = re.sub(r"\b(?:" + phrase + "|" + abbreviation + r")\b", " ", words)
    terms = [word for word in re.findall(r"[a-z0-9]+", words) if len(word) > 2 or word.isdigit()]
    meaningful = [word for word in terms if word not in STOP]
    return tuple(dict.fromkeys([*parts, *(meaningful or ([] if parts else terms))]))


def _rrf(*lanes):
    scores = {}
    for lane in lanes:
        for position, key in enumerate(lane, 1):
            scores[key] = scores.get(key, 0) + 1 / (60 + position)
    return sorted(scores, key=scores.__getitem__, reverse=True)


# The same owner, trash and group predicates apply before every ranking, including quoted searches.
_LEXICAL = f"""
WITH {VISIBLE_ITEMS}, docs AS MATERIALIZED (
    SELECT id, to_tsvector('simple', public.unaccent(title)) AS title_words,
           to_tsvector('simple', public.unaccent(left(note, 500000))) AS body_words,
           lower(public.unaccent(title)) AS folded_title
    FROM visible_items
), terms AS (
    SELECT to_tsquery('simple', %(any_terms)s) AS any_q, to_tsquery('simple', %(all_terms)s) AS all_q
)
SELECT
    ARRAY(SELECT id FROM docs, terms WHERE %(multi)s AND title_words @@ all_q ORDER BY id DESC LIMIT 30),
    ARRAY(SELECT id FROM docs, terms WHERE title_words @@ any_q ORDER BY ts_rank(title_words, any_q) DESC, id LIMIT 30),
    ARRAY(SELECT id FROM docs, terms WHERE body_words @@ any_q ORDER BY ts_rank(body_words, any_q) DESC, id LIMIT 30),
    ARRAY(SELECT id FROM docs WHERE %(folded)s <%% folded_title
          ORDER BY public.word_similarity(%(folded)s, folded_title) DESC, id LIMIT 30)
"""

_PHRASES = f"""
WITH {VISIBLE_ITEMS}, phrases AS (
    SELECT phraseto_tsquery('simple', public.unaccent(p)) AS q FROM unnest(%(phrases)s::text[]) AS p
), docs AS (
    SELECT id, to_tsvector('simple', public.unaccent(title)) AS title_words,
           to_tsvector('simple', public.unaccent(left(note, 500000))) AS body_words FROM visible_items
)
SELECT id FROM docs
WHERE NOT EXISTS (SELECT 1 FROM phrases WHERE NOT (title_words @@ q OR body_words @@ q))
ORDER BY (SELECT count(*) FROM phrases WHERE title_words @@ q) DESC, id DESC LIMIT 30
"""


def retrieval_order(query, filters, semantic):
    params = asdict(filters)
    phrases = _QUOTED.findall(query)
    if phrases:
        with connection.cursor() as cursor:
            cursor.execute(_PHRASES, {**params, "phrases": phrases[:3]})
            return [str(row[0]) for row in cursor.fetchall()]
    parts = _tsquery_parts(query)
    title_all, fts, trigram = [], [], []
    if parts:
        folded = _fold(query)
        with connection.cursor() as cursor:
            cursor.execute(_LEXICAL, {
                **params, "any_terms": " | ".join(parts), "all_terms": " & ".join(parts),
                "multi": len(parts) > 1, "folded": folded,
            })
            title_all, title, body, trigram = ([str(uid) for uid in lane] for lane in cursor.fetchone())
        fts = list(dict.fromkeys([*title_all, *_rrf(title, body)]))[:DEPTH]
        if query.lower() == folded and re.search(r"[a-zA-Z]{2}", query) and (fts or trigram):
            return _rrf(fts, trigram)[:25]
    coarse, chunks = semantic.qlvb_orders()
    return list(dict.fromkeys([*title_all, *_rrf(coarse, chunks, fts, trigram)]))[:25]
