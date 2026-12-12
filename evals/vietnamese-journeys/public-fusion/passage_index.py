"""Index verbatim note passages for lexical candidate retrieval."""

from collections import Counter, defaultdict
from dataclasses import dataclass
from math import fsum, log1p
import re

from terms import QUESTION_PHRASE, STOP_WORDS, tokens


MAX_WORDS = 80
WORD_OVERLAP = 16
K1 = 1.2
B = 0.75
WORD = re.compile(r"\S+")
SENTENCE_END = re.compile(r"[.!?…]+[\"'’”»)}\]]*(?=\s|$)|\n\s*\n")


@dataclass(frozen=True)
class Passage:
    text: str
    score: float
    coverage: float


def _terms(text):
    normalized = QUESTION_PHRASE.sub(" ", " ".join(tokens(text)))
    return [term for term in normalized.split() if term not in STOP_WORDS]


def _sentence_spans(text):
    start = 0
    for boundary in SENTENCE_END.finditer(text):
        end = boundary.start() if boundary.group().startswith("\n") else boundary.end()
        count = len(text[start:end].split())
        if count:
            yield start, end, count
        start = boundary.end()
    if count := len(text[start:].split()):
        yield start, len(text), count


def _passages(text):
    sentences = list(_sentence_spans(text))
    for index, (start, end, count) in enumerate(sentences):
        if count > MAX_WORDS:
            words = list(WORD.finditer(text, start, end))
            for offset in range(0, count, MAX_WORDS - WORD_OVERLAP):
                stop = min(offset + MAX_WORDS, count)
                yield text[words[offset].start():words[stop - 1].end()]
                if stop == count:
                    break
        elif index + 1 < len(sentences) and count + sentences[index + 1][2] <= MAX_WORDS:
            yield text[start:sentences[index + 1][1]].strip()
        elif not index or count + sentences[index - 1][2] > MAX_WORDS:
            yield text[start:end].strip()


class PassageIndex:
    """Retrieve the best BM25 passage per note in descending score order."""

    def __init__(self, items):
        self._texts = []
        self._doc_ids = []
        self._passage_terms = []
        self._fallbacks = {}
        self._postings = defaultdict(list)
        lengths = []
        for item in items:
            doc_id = item["id"]
            if doc_id in self._fallbacks:
                raise ValueError(f"Duplicate note ID: {doc_id}")
            title = (item.get("title") or "").strip()
            body = (item.get("note") or "").strip() or (item.get("description") or "").strip()
            passages = list(_passages(body or title))
            self._fallbacks[doc_id] = passages[0] if passages else ""
            title_terms = _terms(title) if body else []
            for text in passages:
                passage_terms = _terms(text)
                index = len(self._texts)
                self._texts.append(text)
                self._doc_ids.append(doc_id)
                self._passage_terms.append(set(passage_terms))
                indexed_terms = title_terms + passage_terms
                lengths.append(len(indexed_terms))
                for term, frequency in Counter(indexed_terms).items():
                    self._postings[term].append((index, frequency))
        average_length = sum(lengths) / len(lengths) if lengths else 0
        self._length_factors = [K1 * (1 - B + B * length / average_length) for length in lengths] if average_length else []

    def _idf(self, term):
        documents = len(self._texts)
        frequency = len(self._postings.get(term, ()))
        return log1p((documents - frequency + 0.5) / (frequency + 0.5))

    def fallback(self, doc_id):
        return self._fallbacks.get(doc_id, "")

    def search(self, query):
        weights = {term: self._idf(term) for term in sorted(set(_terms(query or "")))}
        total_weight = fsum(weights.values())
        scores = defaultdict(float)
        for term, weight in weights.items():
            for index, frequency in self._postings.get(term, ()):
                scores[index] += weight * frequency * (K1 + 1) / (frequency + self._length_factors[index])

        result = {}
        for index, score in sorted(scores.items(), key=lambda pair: (-pair[1], pair[0])):
            doc_id = self._doc_ids[index]
            if doc_id in result:
                continue
            coverage = fsum(weight for term, weight in weights.items() if term in self._passage_terms[index])
            result[doc_id] = Passage(self._texts[index], score, coverage / total_weight)
        return result
