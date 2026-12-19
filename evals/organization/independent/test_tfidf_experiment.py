import unittest

from tfidf_experiment import evaluate, rank_related


class TfidfExperimentTests(unittest.TestCase):
    def test_excludes_self_and_empty_text(self):
        ranked = rank_related([
            {"id": "a", "text": "alpha beta gamma"},
            {"id": "b", "text": "alpha beta delta"},
            {"id": "empty", "text": ""},
        ])
        self.assertNotIn("a", ranked["a"])
        self.assertNotIn("empty", ranked["empty"])
        self.assertEqual(ranked["empty"], [])

    def test_no_shared_terms_means_no_suggestion(self):
        self.assertEqual(rank_related([
            {"id": "a", "text": "apples"}, {"id": "b", "text": "oranges"},
        ]), {"a": [], "b": []})

    def test_rejects_source_labels_or_extra_fields_at_ranking_boundary(self):
        with self.assertRaises(ValueError):
            rank_related([{"id": "a", "text": "same", "source_article": "hidden"}])

    def test_source_anchor_is_scored_only_after_ranking(self):
        report = evaluate({"a": ["b"], "b": ["a"], "c": []},
                          {"a": "x", "b": "x", "c": "y"})
        self.assertEqual(report["same_article_hit_at1"]["hits"], 2)
        self.assertAlmostEqual(report["random_opportunity"]["1"], 1 / 3)

    def test_rejects_missing_queries_and_self_matches_in_report(self):
        for ranking in ({}, {"a": ["a"]}, {"a": ["unknown"]}):
            with self.subTest(ranking=ranking), self.assertRaises(ValueError):
                evaluate(ranking, {"a": "story"})

    def test_uniform_chance_with_one_peer_per_item(self):
        articles = {"a": "x", "b": "x", "c": "y", "d": "y"}
        report = evaluate({key: [] for key in articles}, articles)
        self.assertAlmostEqual(report["random_opportunity"]["1"], 1 / 3)
        self.assertEqual(report["random_opportunity"]["5"], 1.0)


if __name__ == "__main__":
    unittest.main()
