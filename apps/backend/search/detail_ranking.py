"""Apply an optional remembered detail to a bounded, access-checked list of notes."""

from math import sqrt
import re
import unicodedata
from urllib.parse import urlsplit


_WORD = re.compile(r"[^\W_]+")
_HOST = re.compile(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+(?:[a-z]{2,63}|xn--[a-z0-9-]+)", re.I)
_STOP = set("cua va o mot cac la ve cho voi nhung toi nho".split())


def _words(text):
    folded = unicodedata.normalize("NFKD", text.casefold()).replace("đ", "d")
    return _WORD.findall("".join(c for c in folded if not unicodedata.combining(c)))


def source_host(text):
    value = text.strip()
    if not value or any(c.isspace() for c in value):
        return None
    try:
        parsed = urlsplit(value if "://" in value else "//" + value)
        if parsed.username is not None or (parsed.scheme and parsed.scheme not in {"http", "https"}):
            return None
        hostname = (parsed.hostname or "").rstrip(".").encode("idna").decode().lower()
    except (UnicodeError, ValueError):
        return None
    return hostname.removeprefix("www.") if _HOST.fullmatch(hostname) else None


def candidate_order(baseline, app_ids, other_ids, detail_ids=()):
    """Preserve the scored page, then merge the first 25 ranks of each retrieval source."""
    priors = {}
    for ranking in (other_ids, app_ids):
        for pos, doc in enumerate(dict.fromkeys(ranking[:25]), 1):
            priors[doc] = priors.get(doc, 0.0) + 1 / sqrt(pos)
    ranked = sorted(priors, key=priors.get, reverse=True)
    return list(dict.fromkeys([*baseline, *ranked, *detail_ids[:25]]))


def _text_match(phrase, required, fields):
    best = 0
    for field in fields:
        words = _words(field)
        if required <= set(words):
            contiguous = (" " + phrase + " ") in (" " + " ".join(words) + " ")
            best = max(best, 2 if contiguous else 1)
    return best


def rank_with_detail(detail, baseline, candidates, documents, *, limit=5):
    """Return verified detail matches and reserve room for the first original result."""
    base = list(dict.fromkeys(baseline))[:limit]
    if limit < 1:
        return []
    if not detail.strip():
        return base
    hostname = source_host(detail)
    words = _words(detail)
    required = set(words) - _STOP
    if not required:
        return base
    phrase = " ".join(words)
    matches = []
    for doc_id in dict.fromkeys([*base, *candidates]):
        item = documents.get(doc_id)
        if not item:
            continue
        if hostname:
            # Only a stored source address or a title consisting of an address establishes origin.
            score = int(any(source_host(item.get(key) or "") == hostname for key in ("source_url", "title")))
        else:
            fields = [item.get(k) or "" for k in ("title", "description", "note")]
            score = _text_match(phrase, required, [*fields, *item.get("supporting_text", ())])
        if score:
            matches.append((doc_id, score))
    if not matches:
        return base
    preferred = [doc for doc, _ in sorted(matches, key=lambda pair: -pair[1])[:limit]]
    if limit > 1 and base and base[0] not in preferred:
        preferred = preferred[:limit - 1] + [base[0]]
    return list(dict.fromkeys([*preferred, *base]))[:limit]
