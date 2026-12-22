from dataclasses import replace
from unittest import TestCase
from unittest.mock import Mock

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
        args = {"get_orders": lambda: (["foreign", "rice"], ["lake", "port", "deleted"]), "allow_shortcut": True,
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

    def test_strong_page_skips_both_retrievers_and_pairs_but_uses_two_scoped_token_matches(self):
        self.docs += tuple(DeepDocument(f"item{i}", "Bến tàu", "Phà ra đảo.") for i in range(20))
        self.scores.update({f"item{i}": .08 - i * .001 for i in range(20)})
        prior = self.run_page(allow_shortcut=False)
        orders, pairs = Mock(), Mock()
        tokens = Mock(side_effect=lambda ids: tuple(reversed(ids)))
        quick = self.run_page(get_orders=orders, score_pairs=pairs, token_ranker=tokens)
        self.assertEqual(quick.page[:3], prior.page[:3])
        self.assertEqual(quick.page[3:], ("item4", "item3"))
        self.assertEqual(quick.excerpts["lake"], self.docs[0].note)
        self.assertEqual(quick.pair_count, 0)
        self.assertLessEqual(len(tokens.call_args.args[0]), 16)
        orders.assert_not_called()
        pairs.assert_not_called()

    def test_partial_duplicate_or_foreign_token_ranks_keep_the_original_route(self):
        self.docs += (DeepDocument("a", "Một", ""), DeepDocument("b", "Hai", ""))
        self.scores.update(a=.1, b=.02)
        prior = self.run_page(allow_shortcut=False)
        for ranks in ((), ("lake",) * 5, ("lake", "port", "rice", "a", "foreign")):
            with self.subTest(ranks=ranks):
                actual = self.run_page(token_ranker=lambda _: ranks)
                self.assertEqual(actual, prior)
                self.assertGreater(actual.pair_count, 0)

    def test_weak_evidence_only_uses_the_verification_score_on_uncertain_pages(self):
        ranked = replace(self.run_page(), page_logits={"lake": -6.0, "rice": -4.0, "port": 3.0})
        for route in ("one", "verify"):
            self.assertFalse(replace(ranked, route=route, confidence=0.0).weak_evidence_for(["lake"]))
        weak = replace(ranked, route="withheld", confidence=.0249)
        # A strong result no longer shown (limit or deletion) cannot veto this notice.
        self.assertTrue(weak.weak_evidence_for(["lake"]))
        for late_match in ("rice", "port", "unscored"):
            self.assertFalse(weak.weak_evidence_for(["lake", late_match]))
        self.assertFalse(weak.weak_evidence_for([]))
        self.assertFalse(replace(weak, confidence=.025).weak_evidence_for(["lake"]))

    def test_missing_or_nonfinite_model_signals_do_not_produce_a_deep_page(self):
        self.assertIsNone(self.run_page(dense_scores={"lake": 0.98}))
        self.assertIsNone(self.run_page(score_pairs=lambda query, texts: [float("nan")] * len(texts)))
