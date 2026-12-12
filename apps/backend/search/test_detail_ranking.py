from django.test import SimpleTestCase

from .detail_ranking import candidate_order, rank_with_detail


class DetailRankingTests(SimpleTestCase):
    def test_empty_or_unconfirmed_detail_preserves_base_page(self):
        documents = {
            "a": {"title": "Thông báo"},
            "b": {"title": "Trạm Ba Ngòi"},
        }
        for detail in ("", "   ", "Trạm Sa Đéc"):
            with self.subTest(detail=detail):
                self.assertEqual(rank_with_detail(detail, ["a"], ["a", "b"], documents), ["a"])
        self.assertEqual(rank_with_detail("tram ba ngoi", ["a"], ["b"], documents), ["b", "a"])

    def test_website_detail_uses_only_the_stored_host_or_address_title(self):
        documents = {
            "path": {"source_url": "https://example.org/thutuc.example.gov.vn/"},
            "subdomain": {"source_url": "https://docs.thutuc.example.gov.vn/"},
            "suffix": {"source_url": "https://thutuc.example.gov.vn.example.org/"},
            "note": {"note": "https://thutuc.example.gov.vn/"},
            "url": {"source_url": "https://www.thutuc.example.gov.vn/"},
            "title": {"title": "https://thutuc.example.gov.vn/qua-trinh"},
        }
        self.assertEqual(
            rank_with_detail("thutuc.example.gov.vn", [], list(documents), documents), ["url", "title"]
        )

    def test_detail_requires_words_in_the_same_stored_field_or_passage(self):
        documents = {
            "split_fields": {"title": "Trạm", "note": "Ba Ngòi"},
            "split_passages": {"supporting_text": ("Trạm", "Ba Ngòi")},
            "one_passage": {"supporting_text": ("Hồ sơ tại Trạm Ba Ngòi",)},
        }
        self.assertEqual(
            rank_with_detail("Trạm Ba Ngòi", [], list(documents), documents), ["one_passage"]
        )

    def test_first_unrefined_result_stays_visible_when_new_matches_fill_page(self):
        documents = {"original": {"title": "Hồ sơ"}}
        matches = [f"doc{index}" for index in range(6)]
        documents.update({doc: {"title": "Trạm Ba Ngòi"} for doc in matches})
        self.assertEqual(
            rank_with_detail("Trạm Ba Ngòi", ["original"], matches, documents), matches[:4] + ["original"]
        )

    def test_candidate_order_preserves_page_and_combines_priors(self):
        self.assertEqual(
            candidate_order(["anchor"], ["same", "app"], ["other", "same"], ["same", "detail"]),
            ["anchor", "same", "other", "app", "detail"],
        )
