import unittest
from unittest.mock import patch

from topic_examples_experiment import score_queries


class TopicExampleTests(unittest.TestCase):
    def test_missing_example_emits_only_wrong_group_suggestions(self):
        examples = [
            {"id": "e1", "text": "alpha beta gamma", "article": "group-a"},
            {"id": "e2", "text": "alpha beta epsilon", "article": "group-b"},
        ]
        queries = [{"id": "q1", "text": "alpha beta delta", "article": "group-a"}]
        report = score_queries(examples, queries, omit_correct_example=True)
        self.assertEqual(report["wrong_group_suggestions"], 1)

    def test_query_ranking_receives_only_id_and_text(self):
        examples = [{"id": "e1", "text": "alpha beta gamma", "article": "group-a"}]
        queries = [{"id": "q1", "text": "alpha beta delta", "article": "group-a"}]
        queries.append({"id": "q2", "text": "delta", "article": "group-b"})
        with patch("topic_examples_experiment.rank_related", side_effect=[{"q1": ["e1"]}, {"q2": []}]) as rank:
            result = score_queries(examples, queries)
        self.assertEqual(result["correct_group_hit_at1"]["hits"], 1)
        for invocation, query in zip(rank.call_args_list, queries, strict=True):
            rows = invocation.args[0]
            self.assertEqual([row["id"] for row in rows], ["e1", query["id"]])
            self.assertTrue(all(set(row) == {"id", "text"} for row in rows))


if __name__ == "__main__":
    unittest.main()
