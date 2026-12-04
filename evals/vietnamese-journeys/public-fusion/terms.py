"""Compute weighted query-term coverage from indexed note text."""

from collections import Counter
from math import fsum, log
import re
import unicodedata


TOKEN = re.compile(r"[^\W_]+")
QUESTION_PHRASE = re.compile(
    r"\b(?:cho toi hoi|xin hoi|hay cho biet|nhu the nao|lam the nao|"
    r"lam cach nao|bang cach nao|la gi|o dau|bao nhieu|khi nao|vi sao|tai sao)\b"
)
STOP_WORDS = frozenset("ai cac cai chiec cua do gi la mot nao nhung thi va ve voi".split())


def tokens(text):
    folded = unicodedata.normalize("NFKD", text).casefold().replace("đ", "d")
    folded = "".join(char for char in folded if not unicodedata.category(char).startswith("M"))
    return TOKEN.findall(folded)


class IndexTerms:
    def __init__(self, items):
        self.documents = {
            item["id"]: set(tokens(" ".join(item.get(field) or "" for field in ("title", "description", "note"))))
            for item in items
        }
        self.frequency = Counter(token for terms in self.documents.values() for token in terms)

    def features(self, query, doc_id):
        query_text = QUESTION_PHRASE.sub(" ", " ".join(tokens(query or "")))
        terms = set(query_text.split()) - STOP_WORDS
        if not terms:
            return 0.0, 0.0

        document = self.documents.get(doc_id, ())
        total_documents = len(self.documents)
        weights = {
            token: min(5, 1 + log((total_documents + 1) / (self.frequency[token] + 1)))
            for token in terms
        }
        total_weight = fsum(weights.values())
        coverage = fsum(weight for token, weight in weights.items() if token in document) / total_weight
        corpus_coverage = fsum(weight for token, weight in weights.items() if token in self.frequency) / total_weight
        return coverage, corpus_coverage
