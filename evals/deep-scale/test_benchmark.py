"""Unit checks and a real PostgreSQL smoke test, using only temporary synthetic data."""

import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

import numpy as np

import benchmark


def fixture():
    documents = np.random.default_rng(15).standard_normal((96, benchmark.DIMENSIONS), dtype=np.float32)
    documents /= np.linalg.norm(documents, axis=1, keepdims=True)
    targets = np.arange(0, len(documents), 12, dtype=np.int64)
    return {"documents": documents, "queries": documents[targets], "targets": targets}


class BenchmarkTests(unittest.TestCase):
    def test_input_validation(self):
        with TemporaryDirectory() as temp:
            path = Path(temp) / "fixture.npz"
            source = fixture()
            np.savez(path, **source)
            documents, queries, targets, digest = benchmark.read_input(path)
            for actual, expected in zip((documents, queries, targets), source.values()):
                np.testing.assert_array_equal(actual, expected)
            self.assertEqual(len(digest), 64)

            invalid = {
                "wrong target dtype": {"targets": source["targets"].astype(np.int32)},
                "target out of bounds": {"targets": source["targets"] + len(documents)},
                "wrong document dimensions": {"documents": documents[:, 1:]},
                "unnormalized documents": {"documents": documents * 2},
                "non-finite query": {"queries": np.full_like(queries, np.nan)},
                "pickled query": {"queries": np.array([{"untrusted": True}], dtype=object)},
            }
            for name, updates in invalid.items():
                with self.subTest(name=name):
                    np.savez(path, **(source | updates))
                    with self.assertRaises(ValueError):
                        benchmark.read_input(path)

    def test_numpy_selects_smallest_ids_on_top_five_boundary(self):
        documents = np.zeros((8, benchmark.DIMENSIONS), dtype=np.float32)
        documents[1:, 0] = 1.0
        documents[0, 1] = 1.0
        search, _ = benchmark.numpy_searcher(documents, documents[1:2])
        self.assertEqual(search(0), [1, 2, 3, 4, 5])

    def test_quality_checks_gold_and_reference_separately(self):
        rankings = {"exact": [[0, 1, 2, 3, 4], [0, 1, 2, 3, 4]],
                    "ann": [[0, 1, 2, 3, 5], [5, 1, 2, 3]]}
        target = np.array([4, 5], dtype=np.int64)
        ann = benchmark.quality(rankings, target, ("exact",), document_count=6)["ann"]
        self.assertEqual(ann["short_results"], 1)
        self.assertEqual(ann["gold"], {"top1": {"hits": 1, "rate": 0.5}, "top5": {"hits": 1, "rate": 0.5}})
        self.assertEqual(ann["vs_exact"]["exact"], {
            "neighbor_top1_agreement": 0.5, "neighbor_recall_at_5": 0.7,
            "top1": {"gains": 1, "losses": 0},
            "top5": {"gains": 1, "losses": 1},
        })

    @unittest.skipUnless(os.environ.get("KT_SCALE_TEST_PG_BIN"), "set KT_SCALE_TEST_PG_BIN to run actual PostgreSQL")
    def test_cli_exercises_real_exact_and_hnsw_plans(self):
        with TemporaryDirectory(prefix="kt-scale-test-") as temp:
            path = Path(temp) / "fixture.npz"
            output = Path(temp) / "result.json"
            np.savez(path, **fixture())
            script = Path(benchmark.__file__).resolve()
            process = subprocess.run(
                [sys.executable, str(script), "--input", str(path), "--pg-bin",
                 os.environ["KT_SCALE_TEST_PG_BIN"], "--out", str(output), "--repeats", "2"],
                env=os.environ | {"PGHOSTADDR": "invalid-address", "PGSERVICE": "invalid-service"},
                capture_output=True, encoding="utf-8", errors="replace", timeout=180,
            )
            self.assertEqual(process.returncode, 0, process.stdout + process.stderr)
            report_text = output.read_text(encoding="utf-8")
            result = json.loads(report_text)
            self.assertNotIn(str(path.parent), report_text)
            self.assertNotIn("127.0.0.1", report_text)
            self.assertEqual(result["input"]["documents"], 96)
            self.assertEqual(result["input"]["queries"], 8)
            self.assertGreater(result["storage"]["pg_hnsw_index_bytes"], 0)
            self.assertGreater(result["index_build"]["wall_ms"], 0)
            self.assertEqual(set(result["arms"]), {
                "numpy_exact", "postgres_exact", "hnsw_ef_20", "hnsw_ef_40", "hnsw_ef_80", "hnsw_ef_160",
            })

            for name, arm in result["arms"].items():
                with self.subTest(arm=name):
                    self.assertEqual(arm["latency"]["samples"], 16)
                    self.assertEqual(arm["gold"]["top1"]["hits"], 8)
                    self.assertEqual(arm["gold"]["top5"]["hits"], 8)
                    self.assertEqual(arm["short_results"], 0)
                    if name == "numpy_exact":
                        continue
                    plans = arm["postgres"]["checked_plans"]
                    self.assertEqual(len(plans), 3)
                    for plan in plans:
                        self.assertEqual(plan["rows"], 5)
                        scan, = plan["scans"]
                        if name == "postgres_exact":
                            self.assertEqual(scan["Node Type"], "Seq Scan")
                            self.assertEqual(scan["Actual Rows"], 96)
                            self.assertEqual(arm["vs_exact"]["numpy_exact"]["neighbor_recall_at_5"], 1.0)
                        else:
                            self.assertEqual(scan["Node Type"], "Index Scan")
                            self.assertEqual(scan["Index Name"], "documents_hnsw")
                            self.assertEqual(arm["postgres"]["ef_search"], int(name.rsplit("_", 1)[-1]))
                            self.assertIsNotNone(arm["postgres"]["unforced_plan"])


if __name__ == "__main__":
    unittest.main()
