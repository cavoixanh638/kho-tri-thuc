import errno
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock
from unittest import TestCase
from unittest.mock import patch

import numpy as np

from . import deep_encoder as encoder


def _basis(index):
    vector = np.zeros(encoder.WIDTH, dtype=np.float32)
    vector[index] = 1
    return vector


class FakeEncoder:
    encode_windows = encoder._BgeEncoder.encode_windows
    normalize = encoder._BgeEncoder.normalize

    def __init__(self):
        self.np = np
        self.lock = Lock()
        self.cache = None
        self.encoded = []

    @staticmethod
    def tokenize(text):
        return [0] + [3 if "mountain" in word else 4 for word in text.split()] + [2]

    def encode(self, rows, *, project):
        self.encoded.extend(rows)
        dense = np.stack([_basis(3 if 3 in row else 4) for row in rows])
        tokens = tuple(np.stack([_basis(token) for token in row[1:]]) for row in rows) if project else ()
        return dense, tokens


class DeepEncoderTests(TestCase):
    def test_unconfigured_and_missing_bundle_fall_back(self):
        notes = [encoder.EncoderDocument("private", "Title", "Sensitive text")]
        self.assertIsNone(encoder.semantic_features("New question", notes))
        with TemporaryDirectory() as directory, self.assertLogs(encoder.log, "WARNING") as warnings:
            self.assertIsNone(encoder.semantic_features("New question", notes, model_dir=directory))
            self.assertFalse(encoder.prepare_documents(notes, model_dir=directory))
        self.assertEqual(len(warnings.records), 1)
        self.assertNotIn("Sensitive text", warnings.output[0])

    def test_verified_weights_are_hashed_once_per_process(self):
        fake_model = FakeEncoder()
        alternate_model = FakeEncoder()
        with (
            patch.object(encoder, "_active_files", None),
            patch.object(encoder, "_model", None),
            patch.object(encoder, "_retry_after", 0),
            patch.object(encoder, "_verified_files", set()),
            patch.object(encoder, "verify_model_files") as verify,
            patch.object(encoder, "_BgeEncoder", side_effect=[fake_model, alternate_model, fake_model]) as load,
        ):
            self.assertIs(encoder._load("first", None, None), fake_model)
            self.assertIs(encoder._load("first", None, None), fake_model)
            self.assertIs(encoder._load("second", None, None), alternate_model)
            self.assertIs(encoder._load("first", None, None), fake_model)
        self.assertEqual(verify.call_count, 2)
        self.assertEqual(load.call_count, 3)

    def test_document_cache_reused_after_rename_and_rebuilt_after_edit(self):
        notes = [encoder.EncoderDocument("id-1", "Field notes", "Wildlife in a mountain area")]
        prewarm = FakeEncoder()
        request = FakeEncoder()
        with TemporaryDirectory() as directory:
            parameters = dict(model_dir="fixture", cache_dir=directory)
            with patch.object(encoder, "_load", return_value=prewarm):
                self.assertTrue(encoder.prepare_documents(notes, **parameters))
            self.assertEqual(len(prewarm.encoded), 3)

            renamed = [encoder.EncoderDocument("id-2", "Field notes", notes[0].note)]
            with patch.object(encoder, "_load", return_value=request):
                result = encoder.semantic_features("mountain", renamed, **parameters)
                self.assertEqual(result.dense, ("id-2",))
                self.assertEqual(result.dense_scores, {"id-2": 1.0})
                self.assertEqual(result.qlvb_orders(), (("id-2",), ("id-2",)))
                self.assertEqual(result.token_scores(("id-2", "id-1", "id-2")), {"id-2": 1.0})
                self.assertEqual(len(request.encoded), 1)

                edited = [encoder.EncoderDocument("id-2", "Field notes", "Wildlife near the coast")]
                result = encoder.semantic_features("mountain", edited, **parameters)
                self.assertEqual(result.dense_scores, {"id-2": 0.0})
                self.assertEqual(result.token_scores(("id-2",)), {"id-2": 0.5})
                self.assertEqual(len(request.encoded), 5)

    def test_corrupt_disk_cache_is_rebuilt_from_the_note(self):
        notes = [encoder.EncoderDocument("id-1", "Field notes", "The mountain is cold")]
        with TemporaryDirectory() as directory:
            parameters = dict(model_dir="fixture", cache_dir=directory)
            with patch.object(encoder, "_load", return_value=FakeEncoder()):
                self.assertTrue(encoder.prepare_documents(notes, **parameters))
            dense, = (Path(directory) / encoder._CACHE_REVISION / "dense").glob("*.npz")
            dense.write_bytes(b"PK\x03\x04")
            with patch.object(encoder, "_load", return_value=FakeEncoder()):
                result = encoder.semantic_features("mountain", notes, **parameters)
                self.assertEqual(result.dense_scores, {"id-1": 1.0})

    def test_full_disk_falls_back_to_memory_and_warns_once(self):
        notes = [encoder.EncoderDocument("id-1", "Field notes", "The mountain is cold")]
        model = FakeEncoder()
        with (
            TemporaryDirectory() as directory,
            patch.object(encoder, "_load", return_value=model),
            patch.object(encoder, "_cache_errors", set()),
            patch.object(encoder, "NamedTemporaryFile", side_effect=OSError(errno.ENOSPC, "Full")) as write,
            self.assertLogs(encoder.log, "WARNING") as warnings,
        ):
            parameters = dict(model_dir="fixture", cache_dir=directory)
            self.assertTrue(encoder.prepare_documents(notes, **parameters))
            self.assertEqual(write.call_count, 2)
            self.assertFalse(encoder.prepare_documents(notes, require_disk=True, **parameters))
            result = encoder.semantic_features("mountain", notes, **parameters)
            self.assertEqual(result.dense_scores, {"id-1": 1.0})
            self.assertEqual(result.token_scores(("id-1",)), {"id-1": 1.0})
            self.assertEqual(len(model.encoded), 4)
        self.assertEqual(len(warnings.records), 1)
        self.assertIn("search_deep_cache_memory_only", warnings.output[0])

    def test_token_maxsim_takes_best_passage_after_averaging_query_tokens(self):
        model = FakeEncoder()
        features = encoder._DocumentFeatures(model, None)
        vectors = np.stack([_basis(3), _basis(3), _basis(4), _basis(4)])
        features.tokens.put("key-a", (np.array([2, 2], dtype=np.int32), vectors))
        features.tokens.put("key-b", (np.array([4], dtype=np.int32), vectors))
        query = np.stack([_basis(3), _basis(4)])
        documents = {"key-a": encoder.EncoderDocument("a", "A", ""), "key-b": encoder.EncoderDocument("b", "B", "")}
        scores = features.score_tokens(query, ("a", "b"), {"a": "key-a", "b": "key-b"}, documents)
        self.assertEqual(scores, {"a": 0.5, "b": 1.0})

    def test_qlvb_chunks_trim_at_global_chunk_limit_before_deduplication(self):
        model = FakeEncoder()
        query = _basis(3)
        winning = np.repeat(query[None, :], 202, axis=0)
        weaker = np.stack([_basis(4), _basis(4)])
        dense, coarse, chunks, order = encoder._dense_scores(model, query, {"a": "a", "b": "b"}, {
            "a": (query[None, :], winning), "b": (weaker[:1], weaker),
        })
        self.assertEqual(dense, {"a": 1.0, "b": 0.0})
        self.assertEqual(coarse, dense)
        self.assertEqual(chunks, dense)
        self.assertEqual(order, ("a",))

    def test_wide_windows_keep_title_and_fit_subword_budget(self):
        doc = encoder.EncoderDocument("id", "Title", " ".join(f"word{i}" for i in range(320)))
        seen = []

        def tokenize(text):
            seen.append(text)
            return [0] + [7, 8, 9] * len(text.split()) + [2]

        windows = list(encoder._wide_windows(doc, tokenize))
        self.assertGreater(len(windows), 4)
        self.assertTrue(all(len(row) <= 256 and row[-1] == 2 for row in windows))
        self.assertTrue(all(text.startswith("Title\n") for text in seen))
        self.assertTrue(seen[-1].endswith("word319"))
