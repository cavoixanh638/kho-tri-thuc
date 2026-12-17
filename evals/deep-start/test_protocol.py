"""Pure runner checks; run with python -m unittest discover -s evals/deep-start."""
import unittest
from protocol import compare_quality, digest, latency


def fixture():
    cases, rows = [], []
    for i in range(1000):
        key = str(i)
        accept = [key] if i < 940 else []
        cases.append({"id": key, "accept": accept, "kind": "no" if i < 19 else "fixture"})
        rows.append({"id": key, "default": [key] if i < 392 else [],
                     "button": [key] if i < 920 else ["distractor"],
                     "ranking": "deep_context", "default_digest": digest([key])})
    return cases, rows


class ProtocolTests(unittest.TestCase):
    def test_latency_nearest_rank(self):
        self.assertEqual(latency([4, 1, 3, 2]), {"n": 4, "min_ms": 1, "median_ms": 2.5,
                                               "p95_ms": 4, "max_ms": 4})
        with self.assertRaises(ValueError):
            latency([float("nan")])

    def test_quality_gate_and_deltas(self):
        cases, baseline = fixture()
        trial = [dict(row) for row in baseline]
        self.assertTrue(compare_quality(cases, baseline, trial, baseline)["quality_gate"])
        trial[100]["button"] = ["distractor"]
        trial[920]["button"] = ["920"]
        outcome = compare_quality(cases, baseline, trial, baseline)
        self.assertEqual(outcome["candidate"]["with_source"], 920)
        self.assertEqual(outcome["lost_vs_live"], ["100"])
        self.assertEqual(outcome["gained_vs_live"], ["920"])
        self.assertFalse(outcome["quality_gate"])

    def test_default_digest_change_and_incomplete_corpus_fail(self):
        cases, baseline = fixture()
        trial = [dict(row) for row in baseline]
        trial[999]["default_digest"] = "changed"
        self.assertEqual(compare_quality(cases, baseline, trial, baseline)["default_full_equal"], 999)
        self.assertFalse(compare_quality(cases, baseline, trial, baseline)["quality_gate"])
        with self.assertRaises(ValueError):
            compare_quality(cases, baseline, trial[:-1], baseline)
        trial[999]["ranking"] = "local_lexical"
        with self.assertRaises(ValueError):
            compare_quality(cases, baseline, trial, baseline)


if __name__ == "__main__":
    unittest.main()
