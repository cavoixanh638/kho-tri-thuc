"""Pure runner checks; run with python -m unittest discover -s evals/deep-start."""
import json
import unittest
from protocol import cold_summary, compare_quality, digest, latency, reference_rows, retrieval_fixture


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

    def test_gold_is_not_sent_to_child(self):
        fixture = {"items": [], "urls": {}, "cases": [{"id": "q", "query": "query", "filters": {"owner": "main"},
                                                       "accept": ["gold"], "kind": "no", "answer": "secret"}]}
        self.assertEqual(retrieval_fixture(fixture), {"items": [], "urls": {}, "cases": [
            {"id": "q", "query": "query", "filters": {"owner": "main"}}]})

    def test_cold_stage_summary_keeps_coverage_and_exclusive_time(self):
        names = ("cold", "repeat", "different", "switch_owner", "after_edit", "after_delete")
        def row(ms, stages):
            return {"startup": {"ms": 12}, "samples": [
                {"name": name, "ms": ms, "after": {"peak_rss_bytes": 100},
                 "profile": {"stages": stages if name == "cold" else {}}} for name in names]}
        stages = {"load": {"inclusive_ns": 4_000_000, "exclusive_ns": 3_000_000}}
        result = cold_summary([row(10, stages), row(14, {})])
        self.assertEqual(result["cold"]["median_ms"], 12)
        self.assertEqual(result["cold_stages"]["load"]["processes_with_stage"], 1)
        self.assertEqual(result["cold_stages"]["load"]["processes"], 2)
        self.assertEqual(result["cold_stages"]["load"]["exclusive_ms"]["median_ms"], 3)

    def test_reference_must_match_published_order_and_production_arm(self):
        _, baseline = fixture()
        header = {"type": "g05-quality-v1", "arm": "default"}
        rows = [dict(row) for row in baseline]

        def read():
            return reference_rows("\n".join(map(json.dumps, [header, *rows])).encode(), baseline)

        self.assertEqual(read(), baseline)
        header["arm"] = "basic"
        with self.assertRaises(ValueError):
            read()
        header["arm"] = "default"
        rows[1]["button"] = []
        with self.assertRaises(ValueError):
            read()
        rows.pop()
        with self.assertRaises(ValueError):
            read()

    def test_notices_are_separate_from_recall_and_no_answers_are_protected(self):
        cases, baseline = fixture()
        trial = [dict(row) for row in baseline]
        self.assertFalse(compare_quality(cases, baseline, trial, baseline)["notice_check"])
        for i in (25, 920, 940):
            trial[i]["evidence_status"] = "insufficient"
        result = compare_quality(cases, baseline, trial, baseline)
        self.assertTrue(result["quality_gate"])
        self.assertTrue(result["notice_check"])
        self.assertEqual(result["changed_top3"], 0)
        self.assertEqual(result["candidate"]["warned_withheld"], 1)
        self.assertEqual(result["candidate"]["warned_available"], 2)
        self.assertEqual(result["candidate"]["warned_found"], 1)
        trial[1]["evidence_status"] = "insufficient"
        self.assertFalse(compare_quality(cases, baseline, trial, baseline)["quality_gate"])
        trial[2]["evidence_status"] = "unknown"
        with self.assertRaises(ValueError):
            compare_quality(cases, baseline, trial, baseline)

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
