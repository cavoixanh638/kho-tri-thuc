from unittest import TestCase

from .deep_lexical import DeepDocument
from .deep_ranking import rank_deep_context


class DeepRankingTests(TestCase):
    def setUp(self):
        self.docs = (
            DeepDocument("lake", "Hồ nước mặn", "Hồ nước mặn nằm giữa sa mạc."),
            DeepDocument("rice", "Lịch gieo lúa", "Mạ được gieo đầu mùa mưa."),
            DeepDocument("port", "Bến cảng", "Tàu cập bến lúc bình minh."),
        )
        self.scores = {"lake": 0.98, "port": 0.25, "rice": 0.1}

    def run_page(self, **overrides):
        args = {"app_order": ["foreign", "rice"], "qlvb_order": ["lake", "port", "deleted"],
                "dense_scores": self.scores, "token_ranker": tuple,
                "score_pairs": lambda query, texts: [2.0 if "Hồ" in text else 0.0 for text in texts]}
        return rank_deep_context("Hồ nước mặn nằm ở đâu?", self.docs, **{**args, **overrides})

    def test_fast_page_keeps_distinct_scoped_documents_and_real_excerpts(self):
        result = self.run_page()
        self.assertEqual(result.route, "one")
        self.assertEqual(result.page[0], "lake")
        self.assertEqual(set(result.page), {"lake", "port", "rice"})
        self.assertEqual(len(result.page), len(set(result.page)))
        self.assertEqual(result.excerpts["lake"], self.docs[0].note)

    def test_missing_or_nonfinite_model_signals_do_not_produce_a_deep_page(self):
        self.assertIsNone(self.run_page(dense_scores={"lake": 0.98}))
        self.assertIsNone(self.run_page(score_pairs=lambda query, texts: [float("nan")] * len(texts)))
