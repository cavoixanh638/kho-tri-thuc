"""Encode the caller's scoped notes and queries with local, pinned BGE-M3."""

from collections import OrderedDict
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
import hashlib
import logging
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Lock
from time import monotonic
from zipfile import BadZipFile

from .deep_assets import MODEL_REVISION, WIDTH, model_files, read_projection, verify_model_files
from .deep_start_profile import count, stage, timed


MAX_TOKENS = 256
MAX_WORDS = 192
MAX_TITLE_WORDS = 32
OVERLAP = 32
CONTEXT_MAX_TOKENS = 1024
DEPTH = 25
_QLVB_DEPTH = 30
_QLVB_CHUNKS = 200
_CACHE_REVISION = f"{MODEL_REVISION}-windows2"
_DOCUMENT_BATCH = 24
_RETRY_SECONDS = 30
_load_lock = Lock()
_cache_error_lock = Lock()
_active_files = _model = None
_retry_after = 0.0
_verified_files = set()
_cache_errors = set()
log = logging.getLogger(__name__)


@dataclass(frozen=True)
class EncoderDocument:
    id: str
    title: str
    note: str
    description: str = ""


@dataclass(frozen=True)
class SemanticFeatures:
    dense_scores: dict[str, float]
    dense: tuple[str, ...]
    coarse_scores: dict[str, float]
    chunk_scores: dict[str, float]
    _score_tokens: Callable[[Iterable[str]], dict[str, float]] = field(repr=False)
    _chunk_order: tuple[str, ...] = field(repr=False)
    selected_parts: dict[str, int] = field(default_factory=dict)

    def token_scores(self, ids: Iterable[str]) -> dict[str, float]:
        return self._score_tokens(ids)

    def token_ranker(self, ids: Iterable[str]) -> tuple[str, ...]:
        return _ordered(self.token_scores(ids))

    def qlvb_orders(self) -> tuple[tuple[str, ...], tuple[str, ...]]:
        return _ordered(self.coarse_scores)[:_QLVB_DEPTH], self._chunk_order


def _ordered(scores):
    return tuple(sorted(scores, key=lambda key: (-scores[key], key)))


def _content_key(document):
    # Include all verbatim inputs and the feature recipe, independent of the ID.
    digest = hashlib.sha256(_CACHE_REVISION.encode("ascii"))
    for text in (document.title, document.description, document.note):
        data = text.encode("utf-8")
        digest.update(len(data).to_bytes(8, "big"))
        digest.update(data)
    return digest.hexdigest()


def _shorten(ids, limit):
    return ids[:limit - 1] + ids[-1:] if len(ids) > limit else ids


def _wide_windows(document, tokenize):
    title = document.title.strip()
    heading = " ".join(title.split()[:MAX_TITLE_WORDS])
    words = f"{document.description}\n{document.note}".split()
    if not words:
        yield _shorten(tokenize(title), MAX_TOKENS)
        return
    offset = 0
    while offset < len(words):
        stop = min(offset + MAX_WORDS, len(words))
        while True:
            passage = " ".join(words[offset:stop])
            ids = tokenize(f"{heading}\n{passage}" if heading else passage)
            if len(ids) <= MAX_TOKENS or stop == offset + 1:
                break
            estimate = (stop - offset) * MAX_TOKENS // len(ids)
            stop = offset + max(1, min(stop - offset - 1, estimate))
        yield _shorten(ids, MAX_TOKENS)
        if stop == len(words):
            return
        offset = max(offset + 1, stop - OVERLAP)


def _context_windows(document, tokenize):
    from .deep_qlvb import document_inputs

    coarse, chunks = document_inputs(document)
    for text in (coarse, *chunks):
        yield _shorten(tokenize(text), CONTEXT_MAX_TOKENS)


class _BgeEncoder:
    @timed("encoder_load")
    def __init__(self, files, *, graph_optimization_level=None):
        import numpy as np
        import onnxruntime as ort
        from tokenizers import Tokenizer

        disable_telemetry = getattr(ort, "disable_telemetry_events", None)
        if disable_telemetry is not None:
            disable_telemetry()
        self.np = np
        graph, _, tokenizer, projection = files
        with stage("tokenizer_load"):
            self.tokenizer = Tokenizer.from_file(str(tokenizer))
            self.tokenizer.no_truncation()
            self.tokenizer.no_padding()
        with stage("projection_load"):
            self.weight, self.bias = read_projection(projection, np)
        options = ort.SessionOptions()
        options.intra_op_num_threads = 6
        options.inter_op_num_threads = 1
        options.add_session_config_entry("session.intra_op.allow_spinning", "0")
        # Only the isolated G05 runner supplies a non-default optimization level.
        if graph_optimization_level is not None:
            options.graph_optimization_level = graph_optimization_level
        with stage("encoder_session_load"):
            self.session = ort.InferenceSession(str(graph), sess_options=options, providers=["CPUExecutionProvider"])
        self.inputs = {item.name for item in self.session.get_inputs()}
        if self.inputs not in ({"input_ids", "attention_mask"}, {"input_ids", "attention_mask", "token_type_ids"}):
            raise ValueError("Unexpected BGE-M3 ONNX inputs")
        if "token_embeddings" not in {item.name for item in self.session.get_outputs()}:
            raise ValueError("Expected BGE-M3 token_embeddings")
        self.lock = Lock()
        self.cache = None

    def tokenize(self, text):
        return self.tokenizer.encode(text).ids

    @timed("encoder_inference")
    def encode(self, rows, *, project):
        np = self.np
        length = max(map(len, rows))
        ids = np.full((len(rows), length), 1, dtype=np.int64)
        attention = np.zeros_like(ids)
        for index, row in enumerate(rows):
            ids[index, :len(row)] = row
            attention[index, :len(row)] = 1
        inputs = {"input_ids": ids, "attention_mask": attention}
        if "token_type_ids" in self.inputs:
            inputs["token_type_ids"] = np.zeros_like(ids)
        hidden, = self.session.run(["token_embeddings"], inputs)
        if hidden.shape != (len(rows), length, WIDTH) or hidden.dtype != np.float32:
            raise ValueError("Unexpected BGE-M3 hidden states")
        dense = self.normalize(hidden[:, 0, :], double=True)
        if not project:
            return dense, ()
        # As in BGE-M3, discard CLS and padding. EOS participates in MaxSim.
        tokens = np.concatenate([hidden[i, 1:len(row)] for i, row in enumerate(rows)])
        projected = self.normalize(tokens @ self.weight + self.bias)
        return dense, tuple(np.split(projected, np.cumsum([len(row) - 1 for row in rows[:-1]])))

    def normalize(self, values, *, double=False):
        np = self.np
        norms = np.linalg.norm(values.astype(np.float64) if double else values, axis=1, keepdims=True)
        if not np.isfinite(norms).all() or np.any(norms == 0):
            raise ValueError("Invalid BGE-M3 normalization")
        return (values / norms).astype(np.float32, copy=False)

    def encode_windows(self, window_groups, *, project):
        rows = [row for group in window_groups for row in group]
        dense = self.np.empty((len(rows), WIDTH), dtype=self.np.float32)
        tokens = [None] * len(rows) if project else []
        indices = sorted(range(len(rows)), key=lambda index: len(rows[index]))
        batch_size = 8 if project else 4
        for start in range(0, len(indices), batch_size):
            batch = indices[start:start + batch_size]
            vectors, projections = self.encode([rows[index] for index in batch], project=project)
            dense[batch] = vectors
            if project:
                for index, projection in zip(batch, projections, strict=True):
                    tokens[index] = projection

        offset = 0
        for group in window_groups:
            stop = offset + len(group)
            yield dense[offset:stop], tokens[offset:stop]
            offset = stop


class _ArrayCache:
    def __init__(self, np, directory, lane, max_bytes):
        self.np = np
        self.directory = directory / lane if directory else None
        self.lane = lane
        self.max_bytes = max_bytes
        self.values = OrderedDict()
        self.bytes = 0

    @timed("cache_read")
    def get(self, key, validate, *, persist=False):
        value = self.values.get(key)
        if value is not None:
            # A previous disk write may have failed even though RAM is warm.
            if persist and self.directory and not (self.directory / f"{key}.npz").is_file():
                self.put(key, value)
            self.values.move_to_end(key)
            count(f"{self.lane}_memory_hit")
            return value
        if self.directory is None:
            count(f"{self.lane}_miss")
            return None
        try:
            with (
                (self.directory / f"{key}.npz").open("rb") as source,
                self.np.load(source, allow_pickle=False) as archive,
            ):
                value = validate(archive)
        except (OSError, ValueError, KeyError, EOFError, BadZipFile):
            count(f"{self.lane}_miss")
            return None
        count(f"{self.lane}_disk_hit")
        self._remember(key, value)
        return value

    @timed("cache_write")
    def put(self, key, value):
        self._remember(key, value)
        if self.directory is None:
            return
        pending = None
        try:
            self.directory.mkdir(parents=True, exist_ok=True)
            with NamedTemporaryFile(dir=self.directory, suffix=".pending", delete=False) as stream:
                pending = Path(stream.name)
                self.np.savez(stream, *value)
            target = self.directory / f"{key}.npz"
            try:
                pending.replace(target)
            except PermissionError:
                # Another worker can already have committed and opened this content.
                if not target.is_file():
                    raise
        except OSError as error:
            _log_cache_error(error)
        finally:
            if pending is not None:
                try:
                    pending.unlink(missing_ok=True)
                except OSError as error:
                    _log_cache_error(error)

    def _remember(self, key, value):
        if key in self.values:
            self.bytes -= sum(array.nbytes for array in self.values.pop(key))
        size = sum(array.nbytes for array in value)
        if size <= self.max_bytes:
            while self.bytes + size > self.max_bytes:
                self.bytes -= sum(array.nbytes for array in self.values.popitem(last=False)[1])
            self.values[key] = value
            self.bytes += size


class _DocumentFeatures:
    def __init__(self, model, directory):
        self.model = model
        self.directory = directory
        np = self.np = model.np
        self.dense = _ArrayCache(np, directory, "dense", 64 * 1024**2)
        self.tokens = _ArrayCache(np, directory, "tokens", 64 * 1024**2)
        self.passages = _ArrayCache(np, directory, "passages-v1", 32 * 1024**2)

    def _dense_arrays(self, archive):
        arrays = tuple(archive[f"arr_{index}"] for index in range(2))
        for rows in arrays:
            self._validate_vectors(rows)
        return arrays

    def _token_arrays(self, archive):
        lengths, rows = archive["arr_0"], archive["arr_1"]
        self._validate_vectors(rows)
        if (lengths.dtype != self.np.int32 or lengths.ndim != 1 or not len(lengths)
                or lengths.min() <= 0 or lengths.max() >= MAX_TOKENS or lengths.sum() != len(rows)):
            raise ValueError("Invalid cached token lengths")
        return lengths, rows

    def _validate_vectors(self, rows):
        if (rows.dtype != self.np.float32 or rows.ndim != 2 or rows.shape[1] != WIDTH
                or not len(rows) or not self.np.isfinite(rows).all()):
            raise ValueError("Invalid cached BGE-M3 vectors")

    @timed("index_lookup_build")
    def documents(self, documents, *, warm=False, persist=False):
        cached = {}
        missing = {}
        for key, document in documents.items():
            value = self.dense.get(key, self._dense_arrays, persist=persist)
            if value is not None and (
                not warm or self.tokens.get(key, self._token_arrays, persist=persist) is not None
            ):
                cached[key] = value
            else:
                missing[key] = document

        count("index_documents", len(documents))
        count("index_rebuilt_documents", len(missing))
        entries = list(missing.items())
        with stage("index_build"):
            for start in range(0, len(entries), _DOCUMENT_BATCH):
                batch = entries[start:start + _DOCUMENT_BATCH]
                wide_rows = [list(_wide_windows(document, self.model.tokenize)) for _, document in batch]
                context_rows = [list(_context_windows(document, self.model.tokenize)) for _, document in batch]
                wide = self.model.encode_windows(wide_rows, project=True)
                context = self.model.encode_windows(context_rows, project=False)
                for (key, _), (windows, tokens), (contextual, _) in zip(batch, wide, context, strict=True):
                    self._put_tokens(key, tokens)
                    if len(contextual) > 1:
                        halfvec = contextual[1:].astype(self.np.float16).astype(self.np.float32)
                        contextual[1:] = self.model.normalize(halfvec)
                    cached[key] = value = (windows.copy(), contextual.copy())
                    self.dense.put(key, value)
        return cached

    def _passage_arrays(self, archive):
        lengths, rows = archive["arr_0"], archive["arr_1"]
        self._validate_vectors(rows)
        if (lengths.dtype != self.np.int32 or lengths.ndim != 1 or not len(lengths)
                or lengths.min() < 1 or lengths.sum() != len(rows)):
            raise ValueError("Invalid passage index")
        return lengths, rows

    def passage_groups(self, documents, groups, *, require_disk=False):
        # A block of nearby passages shares one file. No names, source text, token
        # projections, owners or locators are persisted in the passage cache.
        for doc in documents:
            parts = groups.get(doc.id, ())
            for offset in range(0, len(parts), _DOCUMENT_BATCH):
                batch = [part.document(doc) for part in parts[offset:offset + _DOCUMENT_BATCH]]
                key = hashlib.sha256("".join(map(_content_key, batch)).encode("ascii")).hexdigest()
                value = self.passages.get(key, self._passage_arrays, persist=require_disk)
                if value is None or len(value[0]) != len(batch):
                    windows = [list(_wide_windows(row, self.model.tokenize)) for row in batch]
                    counts = self.np.array([len(rows) for rows in windows], dtype=self.np.int32)
                    encoded = self.model.encode_windows(windows, project=False)
                    value = (counts, self.np.concatenate([rows for rows, _ in encoded]))
                    self.passages.put(key, value)
                    count("passages_built", len(batch))
                if require_disk and (not self.passages.directory or
                                     not (self.passages.directory / f"{key}.npz").is_file()):
                    raise OSError("Passage index is not persistent")
                yield doc.id, offset, value

    def best_passages(self, documents, groups, query):
        best = {}
        # Stream one block at a time. A 1,000-page file still has just one vote
        # in the document ranking. Re-associate identical text with live locators.
        for uid, offset, (counts, rows) in self.passage_groups(documents, groups):
            starts = self.np.r_[0, self.np.cumsum(counts[:-1])]
            scores = self.np.maximum.reduceat(rows @ query, starts)
            winner = int(scores.argmax())
            score = float(scores[winner])
            if uid not in best or score > best[uid][0]:
                best[uid] = (score, offset + winner)
        return best

    def _put_tokens(self, key, tokens):
        value = self.np.asarray([len(row) for row in tokens], dtype=self.np.int32), self.np.concatenate(tokens)
        self.tokens.put(key, value)
        return value

    def token_vectors(self, key, document):
        value = self.tokens.get(key, self._token_arrays)
        if value is None:
            groups = [list(_wide_windows(document, self.model.tokenize))]
            _, tokens = next(self.model.encode_windows(groups, project=True))
            value = self._put_tokens(key, tokens)
        return value

    @timed("token_rank")
    def score_tokens(self, query, ids, keys, documents):
        np = self.np
        scores = {}
        with self.model.lock:
            for doc_id in dict.fromkeys(ids):
                if doc_id not in keys:
                    continue
                key = keys[doc_id]
                lengths, vectors = self.token_vectors(key, documents[key])
                starts = np.r_[0, np.cumsum(lengths[:-1])]
                best = float("-inf")
                for start in range(0, len(starts), 32):
                    stop = min(start + 32, len(starts))
                    first = starts[start]
                    last = starts[stop] if stop < len(starts) else len(vectors)
                    logits = query @ vectors[first:last].T
                    max_sim = np.maximum.reduceat(logits, starts[start:stop] - first, axis=1)
                    best = max(best, float(max_sim.mean(axis=0, dtype=np.float64).max()))
                scores[doc_id] = best
        return scores


@timed("encoder_get")
def _load(model_dir, tokenizer_path, projection_path):
    global _active_files, _model, _retry_after
    files = model_files(model_dir, tokenizer_path, projection_path)
    with _load_lock:
        if files != _active_files:
            _active_files, _model, _retry_after = files, None, 0.0
        if _model is None and monotonic() >= _retry_after:
            try:
                if files not in _verified_files:
                    with stage("model_sha256_verify"):
                        verify_model_files(files)
                    _verified_files.add(files)
                _model = _BgeEncoder(files)
            except Exception as error:
                # Optional ONNX/tokenizer dependencies raise native errors too.
                # Keep the ordinary search path available and omit user text.
                _retry_after = monotonic() + _RETRY_SECONDS
                log.warning("search_deep_model_unavailable error_type=%s", type(error).__name__)
        return _model


def release_model():
    """Drop the idle indexing worker's model and its in-process cache."""
    global _model
    with _load_lock:
        if _model is not None:
            _model.cache = None
            _model = None
            # Files may have been replaced while the worker was idle.
            _verified_files.discard(_active_files)


def _document_map(documents):
    keys, unique = {}, {}
    for document in documents:
        if document.id in keys:
            raise ValueError("Duplicate document ID in semantic search scope")
        keys[document.id] = key = _content_key(document)
        unique.setdefault(key, document)
    return keys, unique


def _log_cache_error(error):
    kind = type(error).__name__, error.errno
    with _cache_error_lock:
        if kind in _cache_errors:
            return
        _cache_errors.add(kind)
    log.warning("search_deep_cache_memory_only error_type=%s errno=%s", *kind)


def _cache(model, cache_dir):
    try:
        directory = Path(cache_dir).expanduser().resolve() / _CACHE_REVISION if cache_dir else None
    except OSError as error:
        _log_cache_error(error)
        directory = None
    if model.cache is None or model.cache.directory != directory:
        model.cache = _DocumentFeatures(model, directory)
    return model.cache


@timed("dense_rank")
def _dense_scores(model, query_vector, indices, documents):
    np = model.np
    wide, contextual = zip(*(documents[key] for key in indices.values()), strict=True)
    wide_vectors = np.concatenate(wide)
    wide_offsets = np.r_[0, np.cumsum([len(rows) for rows in wide[:-1]], dtype=np.int64)]
    wide_matches = np.maximum.reduceat(wide_vectors @ query_vector, wide_offsets)
    coarse_matches = np.stack([rows[0] for rows in contextual]) @ query_vector
    chunk_rows = [(doc_id, rows[1:]) for doc_id, rows in zip(indices, contextual, strict=True) if len(rows) > 1]
    chunk_scores = {}
    chunk_order = ()
    if chunk_rows:
        offsets = np.r_[0, np.cumsum([len(rows) for _, rows in chunk_rows[:-1]], dtype=np.int64)]
        chunks = np.concatenate([rows for _, rows in chunk_rows])
        halfvec_query = model.normalize(query_vector[None, :].astype(np.float16).astype(np.float32))[0]
        similarities = chunks @ halfvec_query
        best_per_doc = np.maximum.reduceat(similarities, offsets)
        chunk_scores = {doc_id: float(score) for (doc_id, _), score in zip(chunk_rows, best_per_doc, strict=True)}
        owners = np.repeat([doc_id for doc_id, _ in chunk_rows], [len(rows) for _, rows in chunk_rows])
        top_chunks = np.lexsort((owners, -similarities))[:_QLVB_CHUNKS]
        chunk_order = tuple(dict.fromkeys(owners[top_chunks].tolist()))[:_QLVB_DEPTH]
    return (dict(zip(indices, map(float, wide_matches), strict=True)),
            dict(zip(indices, map(float, coarse_matches), strict=True)), chunk_scores, chunk_order)


def prepare_documents(documents, *, model_dir=None, tokenizer_path=None, projection_path=None, cache_dir=None,
                      require_disk=False):
    """Populate reusable dense and projected-token features from live note content."""
    if not model_dir:
        return False
    try:
        _, unique = _document_map(documents)
        model = _load(model_dir, tokenizer_path, projection_path)
        if model is None:
            return False
        with model.lock:
            cache = _cache(model, cache_dir)
            cache.documents(unique, warm=True, persist=require_disk)
            if require_disk:
                return cache.directory is not None and all(
                    (cache.directory / lane / f"{key}.npz").is_file()
                    for key in unique for lane in ("dense", "tokens")
                )
        return True
    except Exception as error:
        log.warning("search_deep_prepare_failed error_type=%s", type(error).__name__)
        return False


def prepare_passages(documents, groups, *, model_dir, cache_dir, require_disk=False):
    if not model_dir or (require_disk and not cache_dir):
        return False
    try:
        model = _load(model_dir, None, None)
        if model is None:
            return False
        with model.lock:
            cache = _cache(model, cache_dir)
            for _ in cache.passage_groups(documents, groups, require_disk=require_disk):
                pass
        return True
    except Exception as error:
        log.warning("search_part_prepare_failed error_type=%s", type(error).__name__)
        return False


@timed("semantic_total")
def semantic_features(query, documents, *, model_dir=None, tokenizer_path=None, projection_path=None, cache_dir=None,
                      parts=None):
    """Score supplied notes against a fresh question. Return None if the model is unavailable."""
    if not model_dir or not query.strip():
        return None
    try:
        with stage("content_keys"):
            indices, unique = _document_map(documents)
        if not indices:
            return None
        model = _load(model_dir, tokenizer_path, projection_path)
        if model is None:
            return None
        with model.lock:
            cache = _cache(model, cache_dir)
            rows = cache.documents(unique)
            with stage("query_encode"):
                ids = _shorten(model.tokenize(query.strip()), MAX_TOKENS)
                query_dense, (query_tokens,) = model.encode([ids], project=True)
            with stage("passage_rank"):
                best = cache.best_passages(documents, parts, query_dense[0]) if parts else {}
        dense, coarse, chunks, chunk_order = _dense_scores(model, query_dense[0], indices, rows)
        selected = {}
        for uid, (score, index) in best.items():
            if score >= dense[uid]:
                selected[uid] = index
                dense[uid] = score
                chunks[uid] = max(chunks.get(uid, -1.0), score)
        if selected:
            # Only augment the previous chunk shortlist with matching part owners.
            candidates = dict.fromkeys((*chunk_order, *selected))
            chunk_order = _ordered({key: chunks[key] for key in candidates})[:_QLVB_DEPTH]

        def score_tokens(candidate_ids):
            try:
                return cache.score_tokens(query_tokens, candidate_ids, indices, unique)
            except Exception as error:
                log.warning("search_deep_maxsim_unavailable error_type=%s", type(error).__name__)
                return {}

        return SemanticFeatures(dense, _ordered(dense)[:DEPTH], coarse, chunks, score_tokens, chunk_order, selected)
    except Exception as error:
        log.warning("search_deep_features_unavailable error_type=%s", type(error).__name__)
        return None
