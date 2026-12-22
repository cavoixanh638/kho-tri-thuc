"""Rank the explicit deep source page from current scoped retrieval signals."""

from collections import defaultdict
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from functools import lru_cache
from itertools import batched, chain
from math import exp, fsum, isfinite, log1p, sqrt
from typing import Literal

from .deep_lexical import DEPTH, DeepDocument, DeepLexicalIndex, _terms, _tokens
from .deep_start_profile import count, timed
from .reranking import MAX_PASSAGE_CHARS


PAGE_SIZE = 5
PROTECTED = 3
FAST_TOKEN_DEPTH = 8
WEAK_EVIDENCE_CUTOFF = 0.025
WEAK_PAIR_CUTOFF = -4.0
QLVB_POOL = 8
APP_POOL = 3
EXPANSION_DEPTH = 2
PAIR_BATCH = 8
TOKEN_CHOICES = {"verify": 5, "withheld": 8}
Route = Literal["one", "verify", "withheld"]


@dataclass(frozen=True)
class DeepRanking:
    page: tuple[str, ...]
    base: tuple[str, ...]
    historical: tuple[str, ...]
    guarded: tuple[str, ...]
    route: Route
    confidence: float
    scores: dict[str, float]
    pair_count: int
    excerpts: dict[str, str]
    page_logits: Mapping[str, float] | None = None

    def weak_evidence_for(self, shown: Sequence[str]) -> bool:
        # Verification precedes the final two candidates. A strong match
        # there must be able to veto an earlier low-confidence signal.
        if not shown or self.route != "withheld" or not self.page_logits:
            return False
        return (self.confidence < WEAK_EVIDENCE_CUTOFF
                and all(self.page_logits.get(key, 0.0) < WEAK_PAIR_CUTOFF for key in shown))


@dataclass(frozen=True)
class _Policy:
    cutoff: float
    intercept: float
    features: tuple[tuple[float, float, float], ...]

    def probability(self, features):
        score = self.intercept + fsum(weight * (value - mean) / scale for value, (mean, scale, weight)
                                      in zip(features, self.features, strict=True))
        return 1 / (1 + exp(-max(-35, min(35, score))))


# Frozen wide-routing-v1 coefficients: each feature has a mean, scale and weight.
_FAST_POLICY = _Policy(0.635448222499496, -0.7303594352942981, (
    (0.5914502349546832, 0.102209829343211, 0.6702870526432846),
    (0.02354326572937843, 0.08319756751272948, 1.0408785181005527),
    (3.07460668045071, 0.3798017843477807, 0.24864727059817154),
    (0.168999899760088, 0.2827811414306904, 1.0589836814554765),
    (0.6395581945260929, 0.2156417484431226, 0.7143027144401639),
    (0.7794871794871795, 0.4145924703878518, 0.0215271940943054),
    (0.4948717948717949, 0.4999737008205155, -0.14041251782640793),
))
_VERIFY_POLICY = _Policy(0.1617228891972955, -0.4111179965509078, (
    (0.7637372555555572, 4.433255234145815, 1.3482647044807787),
    (2.960353795726499, 2.7352204812504546, 0.7821001422899013),
    (0.7418864549181775, 0.22739472228103613, -0.49130898678884644),
    (0.991227689621497, 0.07241171817343263, -0.03028732134551014),
    (0.8022978014648636, 0.19634882233866058, 0.017083443024064237),
    (0.558974358974359, 0.4965098437932171, 0.2988598690445699),
    (0.5932958629650947, 0.10546606474978802, 0.4536700081419397),
    (0.02943841501688346, 0.08092901683625325, -0.26858327678707566),
    (2.972780028279507, 0.5617953243915663, -0.10998567666424637),
    (0.06076986413814507, 0.4281747768816796, 0.8928006507038104),
    (0.6088566452049722, 0.2448694628990829, 0.5444721153796238),
    (0.6683760683760683, 0.4707966648121233, 0.06324844908130253),
    (0.4478632478632479, 0.49727432979858377, -0.029683379514413022),
    (0.6606837606837607, 0.47347727406130463, -0.10818110226923609),
))


def _unique(*parts):
    return tuple(dict.fromkeys(chain.from_iterable(parts)))


def _scoped_order(ids, documents):
    return tuple(dict.fromkeys(key for key in ids if key in documents))[:DEPTH]


def _wide_page(dense, sparse):
    scores = defaultdict(float)
    for weight, lane in ((1, dense), (2, sparse)):
        for rank, key in enumerate(lane, 1):
            scores[key] += weight / (12 + rank)
    return tuple(sorted(scores, key=scores.__getitem__, reverse=True)[:PAGE_SIZE])


def _wide_features(page, dense, sparse, dense_scores, passages):
    if not page:
        return (0.0,) * 7
    key = page[0]
    in_wide_pool = key in dense or key in sparse
    cosine = dense_scores[key] if in_wide_pool else 0.0
    passage = passages.get(key) if in_wide_pool else None
    bm25 = passage.score if passage else 0.0
    coverage = passage.coverage if passage else 0.0
    other_cosine = next((dense_scores[doc] for doc in dense if doc != key), cosine)
    other_bm25 = next((passages[doc].score for doc in sparse if doc != key), 0.0)
    return (cosine, cosine - other_cosine, log1p(bm25), log1p(bm25) - log1p(other_bm25),
            coverage, int(key in dense[:3] and key in sparse[:3]), int(dense[:1] == sparse[:1] == (key,)))


def _priors(*lanes):
    prior = defaultdict(float)
    for lane in lanes:
        for rank, key in enumerate(lane, 1):
            prior[key] += 1 / sqrt(rank)
    return prior


def _rank_with_priors(logits, prior):
    scores = {key: raw + prior.get(key, 0.0) for key, raw in logits.items()}
    return tuple(sorted(scores, key=scores.__getitem__, reverse=True)[:PAGE_SIZE]), scores


def _verified_features(page, logits, coverage, app, qlvb):
    if not page:
        return (-20, 0, 0, 0, 0, 0)
    lead = page[0]
    raw = logits[lead]
    runner_up = max((score for key, score in logits.items() if key != lead), default=raw)
    best_coverage = max(coverage[key][0] for key in page)
    return (raw, min(8, max(-8, raw - runner_up)), *coverage[lead], best_coverage,
            int(lead in app[:PAGE_SIZE] and lead in qlvb[:PAGE_SIZE]))


def _unseen(lane, known, count):
    return tuple(key for key in lane if key not in known)[:count]


class _PairReader:
    def __init__(self, query, documents, score_pairs):
        self.query = query
        self.documents = documents
        self.score_pairs = score_pairs
        self.logits = {}

    @timed("pair_ranking")
    def read(self, ids, *, length_batches=False):
        passages = {key: "\n".join(filter(None, self.documents[key].fields))[:MAX_PASSAGE_CHARS]
                    for key in ids if key not in self.logits}
        if not passages:
            return True
        # Keep the historical and expanded pools together for the quantized pair reader.
        # Group variable-length cold passages to avoid padding every pair to the longest note.
        batches = batched(sorted(passages, key=lambda key: (len(passages[key]), key)), PAIR_BATCH) \
            if length_batches else (tuple(passages),)
        for batch in batches:
            logits = self.score_pairs(self.query, [passages[key] for key in batch])
            if logits is None or len(logits) != len(batch) or not all(map(isfinite, logits)):
                return False
            self.logits.update((key, round(float(raw), 6)) for key, raw in zip(batch, logits, strict=True))
        return True


@lru_cache(maxsize=1)
@timed("lexical_index_build")
def _lexical_index(documents):
    return DeepLexicalIndex(documents)


@timed("fusion_rank")
def rank_deep_context(
    query: str,
    documents: Sequence[DeepDocument] | DeepLexicalIndex,
    *,
    get_orders: Callable[[], tuple[Sequence[str], Sequence[str]]],
    allow_shortcut: bool,
    dense_scores: Mapping[str, float],
    token_ranker: Callable[[tuple[str, ...]], Sequence[str]],
    score_pairs: Callable[[str, list[str]], Sequence[float] | None],
) -> DeepRanking | None:
    """Use the open wide page as the protected prefix and fill the remaining positions."""
    index = documents if isinstance(documents, DeepLexicalIndex) else _lexical_index(tuple(documents))
    if any(key not in dense_scores or not isfinite(dense_scores[key]) for key in index.documents):
        return None

    query_words = _tokens(query)
    terms = set(_terms(query_words))
    passages = index.passages(terms)
    dense = tuple(sorted(index.documents, key=dense_scores.__getitem__, reverse=True)[:DEPTH])
    sparse = tuple(passages)[:DEPTH]
    fast = _wide_page(dense, sparse)
    probability = _FAST_POLICY.probability(_wide_features(fast, dense, sparse, dense_scores, passages))

    if allow_shortcut and len(fast) == PAGE_SIZE and probability >= _FAST_POLICY.cutoff:
        # Preserve the previous first three. Select the last two by token-level
        # similarity, using only documents in the current, already scoped index.
        scope = _unique(dense[:FAST_TOKEN_DEPTH], sparse[:FAST_TOKEN_DEPTH])
        tokens = tuple(token_ranker(scope))
        if len(tokens) == len(scope) and set(tokens) == set(scope):
            page = _unique(fast[:PROTECTED], tokens, fast)[:PAGE_SIZE]
            excerpts = {key: passages[key].text[:320] for key in page if key in passages}
            count("fast_token_page")
            return DeepRanking(page, fast, (), fast[:1], "one", probability, {}, 0, excerpts)

    app_order, qlvb_order = get_orders()
    app = _scoped_order(app_order, index.documents)
    qlvb = _scoped_order(qlvb_order, index.documents)
    reader = _PairReader(query, index.documents, score_pairs)
    initial = _unique(qlvb[:QLVB_POOL], app[:APP_POOL])
    if not reader.read(initial):
        return None
    prior = _priors(app, qlvb)
    historic, historic_scores = _rank_with_priors(reader.logits, prior)
    if fast and probability >= _FAST_POLICY.cutoff:
        page = _unique(fast[:PROTECTED], historic, fast)[:PAGE_SIZE]
        excerpts = {key: passages[key].text[:320] for key in page if key in passages}
        return DeepRanking(page, fast, historic, fast[:1], "one", probability, historic_scores,
                           len(reader.logits), excerpts)

    extra = _unseen(_unique(dense[:EXPANSION_DEPTH], sparse[:EXPANSION_DEPTH], fast[:EXPANSION_DEPTH]),
                    reader.logits, 3 * EXPANSION_DEPTH)
    if not reader.read(extra):
        return None
    base, _ = _rank_with_priors(reader.logits, prior)
    cover = index.text_coverage(terms, reader.logits)
    evidence = (*_verified_features(base, reader.logits, cover, app, qlvb),
                *_wide_features(base, dense, sparse, dense_scores, passages), int(bool(base) and base[:1] == fast[:1]))
    probability = _VERIFY_POLICY.probability(evidence)
    route = "verify" if base and probability >= _VERIFY_POLICY.cutoff else "withheld"

    field = index.fields(query_words, terms, passages)
    scope = _unique(qlvb, app, dense, sparse, field.body, base, historic, reader.logits, field.ranked, field.path_only[:5])
    token_order = tuple(token_ranker(scope)) if scope else ()
    if len(scope) != len(token_order) or set(scope) != set(token_order):
        return None
    cold = _unique(_unseen(field.ranked, reader.logits, 3), _unseen(qlvb, reader.logits, 2),
                   _unseen(field.path_only, reader.logits, 2), _unseen(token_order, reader.logits, TOKEN_CHOICES[route]))
    if not reader.read(cold, length_batches=True):
        return None

    prior = _priors(app, qlvb, token_order)
    retained = set(base[PROTECTED:])
    scores = {key: raw + prior.get(key, 0.0) + 2.0 * field.coverage.get(key, 0.0) + 0.75 * (key in retained)
              for key, raw in reader.logits.items()}
    tail = sorted(scores, key=lambda key: (-scores[key], key))
    page = _unique(base[:PROTECTED], tail, base[PROTECTED:])[:PAGE_SIZE]
    guarded = base if route == "verify" else ()
    excerpts = {key: passages[key].text[:320] for key in page if key in passages}
    return DeepRanking(page, base, historic, guarded, route, probability, scores, len(reader.logits), excerpts,
                       page_logits={key: reader.logits[key] for key in page})
