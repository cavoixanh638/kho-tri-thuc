"""Passage BM25 and capture-time pathname features for deep source search."""

from collections import Counter, defaultdict
from dataclasses import dataclass
from math import fsum, log, log1p
import re
import unicodedata
from urllib.parse import unquote, urlsplit


DEPTH = 25
K1 = 1.2
B = 0.75
MAX_WORDS = 80
WORD_OVERLAP = 16
TOKEN = re.compile(r"[^\W_]+")
WORD = re.compile(r"\S+")
SENTENCE_END = re.compile(r"[.!?…]+[\"'’”»)}\]]*(?=\s|$)|\n\s*\n")
QUESTION_PHRASE = re.compile(
    r"\b(?:cho toi hoi|xin hoi|hay cho biet|nhu the nao|lam the nao|"
    r"lam cach nao|bang cach nao|la gi|o dau|bao nhieu|khi nao|vi sao|tai sao)\b"
)
STOP_WORDS = frozenset("ai cac cai chiec cua do gi la mot nao nhung thi va ve voi".split())
BARE_HOST = re.compile(r"(?:[a-z0-9-]+\.)+[a-z]{2,63}", re.I)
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


@dataclass(frozen=True)
class DeepDocument:
    id: str
    title: str
    note: str
    description: str = ""
    source_url: str = ""

    @property
    def fields(self):
        return self.title, self.description, self.note


@dataclass(frozen=True)
class Passage:
    text: str
    score: float
    coverage: float


@dataclass(frozen=True)
class FieldRanking:
    body: tuple[str, ...]
    ranked: tuple[str, ...]
    path_only: tuple[str, ...]
    coverage: dict[str, float]


def _tokens(text):
    folded = unicodedata.normalize("NFKD", text).casefold().replace("đ", "d")
    return TOKEN.findall("".join(char for char in folded if not unicodedata.category(char).startswith("M")))


def _terms(words):
    normalized = QUESTION_PHRASE.sub(" ", " ".join(words))
    return [term for term in normalized.split() if term not in STOP_WORDS]


def _bigrams(words):
    return set(zip(words, words[1:]))


def _pathname(document):
    try:
        url = urlsplit(document.source_url)
        hostname = (url.hostname or "").rstrip(".").removeprefix("www.")
        if (url.scheme not in {"http", "https"} or not BARE_HOST.fullmatch(hostname)
                or url.username is not None or url.port is not None):
            return ""
    except ValueError:
        return ""
    title = document.title.strip().casefold()
    if BARE_HOST.fullmatch(title) and title.removeprefix("www.") != hostname:
        return ""

    words = []
    for part in url.path.split("/"):
        try:
            segment = unicodedata.normalize("NFC", unquote(part, errors="strict")).casefold()
        except UnicodeDecodeError:
            continue
        segment = FILE_EXTENSION.sub("", segment)
        route = " ".join(_tokens(re.sub(r"\d+\b", "", segment)))
        if IDENTIFIER.fullmatch(segment) or route in GENERIC_SEGMENTS:
            continue
        words.extend(word for word in TOKEN.findall(segment) if len(word) > 1
                     and any(character.isalpha() for character in word)
                     and word not in ROUTING_WORDS and not IDENTIFIER.fullmatch(word))
    return " ".join(dict.fromkeys(words))


def _sentence_spans(text):
    start = 0
    for boundary in SENTENCE_END.finditer(text):
        end = boundary.start() if boundary.group().startswith("\n") else boundary.end()
        if count := len(text[start:end].split()):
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


class DeepLexicalIndex:
    """Index one current access-filtered collection and share passages across the two lexical lanes."""

    def __init__(self, documents):
        self.documents = {document.id: document for document in documents}
        if len(self.documents) != len(documents):
            raise ValueError("Duplicate scoped note ID")
        self._passages = []
        self._postings = defaultdict(list)
        self._vocab = {}
        self._frequency = Counter()
        self._field_frequency = Counter()
        self._paths = {}
        lengths = []
        for note in documents:
            title = note.title.strip()
            body = note.note.strip() or note.description.strip()
            title_terms = _terms(_tokens(title)) if body else []
            for text in _passages(body or title):
                words = _terms(_tokens(text))
                terms = title_terms + words
                index = len(self._passages)
                self._passages.append((note.id, text, set(words)))
                lengths.append(len(terms))
                for term, frequency in Counter(terms).items():
                    self._postings[term].append((index, frequency))

            words = _tokens(" ".join(note.fields))
            vocabulary = self._vocab[note.id] = set(words)
            self._frequency.update(vocabulary)
            path_words = _tokens(_pathname(note))
            path_terms = set(_terms(path_words))
            if path_terms:
                self._paths[note.id] = (" " + " ".join(path_words) + " ", path_terms, _bigrams(path_words))
            self._field_frequency.update(set(_terms(words)) | path_terms)

        average_length = sum(lengths) / len(lengths) if lengths else 0
        self._lengths = [K1 * (1 - B + B * length / average_length) for length in lengths] if average_length else []

    def _idf(self, term):
        frequency = len(self._postings.get(term, ()))
        return log1p((len(self._passages) - frequency + 0.5) / (frequency + 0.5))

    def passages(self, terms):
        weights = {term: self._idf(term) for term in sorted(terms)}
        total = fsum(weights.values())
        scores = defaultdict(float)
        for term, weight in weights.items():
            for index, frequency in self._postings.get(term, ()):
                scores[index] += weight * frequency * (K1 + 1) / (frequency + self._lengths[index])

        result = {}
        for index, score in sorted(scores.items(), key=lambda pair: (-pair[1], pair[0])):
            key, text, passage_terms = self._passages[index]
            if key not in result:
                covered = fsum(weight for term, weight in weights.items() if term in passage_terms)
                result[key] = Passage(text, score, covered / total)
        return result

    def text_coverage(self, terms, ids):
        weights = {term: min(5, 1 + log((len(self.documents) + 1) / (self._frequency[term] + 1)))
                   for term in terms}
        total = fsum(weights.values())
        if not total:
            return dict.fromkeys(ids, (0.0, 0.0))
        corpus_coverage = fsum(weight for term, weight in weights.items() if term in self._frequency) / total
        return {key: (fsum(weight for term, weight in weights.items() if term in self._vocab[key]) / total,
                      corpus_coverage) for key in ids}

    def fields(self, words, terms, passages):
        body = {key: passage.score for key, passage in passages.items()}
        weights = {term: log1p((len(self.documents) + 1) / (self._field_frequency[term] + 1))
                   for term in sorted(terms)}
        total = fsum(weights.values())
        query_phrase = " " + " ".join(words) + " "
        query_pairs = _bigrams(words)
        path_only = {}
        coverage = {}
        for key, (phrase, bag, pairs) in self._paths.items():
            overlap = terms & bag
            if len(overlap) < 2 or query_phrase in phrase:
                continue
            shared_pairs = query_pairs & pairs
            if len(query_pairs) >= 2 and len(shared_pairs) >= 0.8 * len(query_pairs):
                continue
            mass = fsum(weights[term] for term in sorted(overlap))
            phrase_mass = fsum(min(weights.get(a, 0), weights.get(b, 0)) for a, b in sorted(shared_pairs))
            path_only[key] = mass + phrase_mass
            coverage[key] = mass / total

        merged = dict(body)
        for key, score in path_only.items():
            merged[key] = merged.get(key, 0.0) + score
        return FieldRanking(_top(body), _top(merged), _top(path_only), coverage)


def _top(scores):
    return tuple(sorted(scores, key=lambda key: (-scores[key], key))[:DEPTH])
