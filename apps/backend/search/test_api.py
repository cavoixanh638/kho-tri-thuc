from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.utils import timezone

from catalog.models import Item, ItemProject, ItemTag, ItemTopic, Project, Source, Tag, Topic
from processing.models import DerivedContent

from .services import MAX_DETAIL_LENGTH, MAX_QUERY_LENGTH


class SearchApiTests(TestCase):
    def test_text_and_group_browse_with_owner_scope_and_filter_cursor(self):
        users = get_user_model().objects
        owner = users.create(username="owner")
        another = users.create(username="other")
        active = [
            Item.objects.create(owner=owner, kind=Item.Kind.TEXT, title=title)
            for title in ("Đô thị số", "Quy hoạch mới")
        ]
        hidden = Item.objects.create(
            owner=owner, kind=Item.Kind.TEXT, title="Đô thị", deleted_at=timezone.now()
        )
        private = Item.objects.create(
            owner=another, kind=Item.Kind.TEXT, title="Đô thị"
        )
        topic = Topic.objects.create(owner=owner, name="Quy hoạch")
        for item in [*active, hidden, private]:
            ItemTopic.objects.create(item=item, topic=topic)
        self.assertEqual(
            self.client.get("/api/v1/search", {"q": "do thi"}).status_code, 401
        )
        self.client.force_login(owner)
        full_text = self.client.get("/api/v1/search", {"q": "do thi"})
        self.assertEqual(full_text.status_code, 200)
        self.assertEqual(
            [row["item_id"] for row in full_text.json()["results"]], [str(active[0].pk)]
        )

        first = self.client.get(
            "/api/v1/search", {"topic_id": topic.pk, "limit": 1}
        ).json()
        self.assertEqual(len(first["results"]), 1)
        cursor = first["next_cursor"]
        second = self.client.get(
            "/api/v1/search",
            {
                "topic_id": topic.pk,
                "limit": 1,
                "cursor_score": cursor["score"],
                "cursor_item_id": cursor["item_id"],
            },
        ).json()
        self.assertEqual(len(second["results"]), 1)
        self.assertIsNone(second["next_cursor"])
        self.assertSetEqual(
            {row["item_id"] for row in first["results"] + second["results"]},
            {str(item.pk) for item in active},
        )

    def test_search_finds_the_end_of_a_supported_long_note(self):
        owner = get_user_model().objects.create(username="long-note-owner")
        item = Item.objects.create(
            owner=owner,
            kind=Item.Kind.TEXT,
            note=("nội dung " * 7000) + "từkhóacuốicùng",
        )
        self.client.force_login(owner)
        response = self.client.get("/api/v1/search", {"q": "từkhóacuốicùng"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [entry["item_id"] for entry in response.json()["results"]], [str(item.pk)]
        )


@override_settings(SEARCH_BGE_MODEL_DIR="", SEARCH_QUOTE_EVIDENCE_ENABLED=True)
class AlternativeSearchApiTests(TestCase):
    def setUp(self):
        self.owner = get_user_model().objects.create(username="alternative-owner")
        self.other_owner = get_user_model().objects.create(username="alternative-private")
        self.client.force_login(self.owner)

    def make_item(self, title, **fields):
        return Item.objects.create(
            owner=fields.pop("owner", self.owner), kind=Item.Kind.TEXT, title=title, **fields
        )

    def search(self, **params):
        response = self.client.get("/api/v1/search", {"other_sources": "true", **params})
        self.assertEqual(response.status_code, 200, response.content)
        return response.json()

    def test_pools_are_bounded_preserve_original_query_and_do_not_use_quote_provider(self):
        for index in range(12):
            self.make_item(f"Hồ sơ định danh {index}", note="Hướng dẫn cập nhật hồ sơ định danh")
        params = {"q": "  hồ sơ   định danh  ", "limit": 25}
        standard = self.client.get("/api/v1/search", params).json()
        self.assertGreater(len(standard["results"]), 5)

        with (
            patch("search.reranking.score_passages", side_effect=lambda q, texts: (0.0,) * len(texts)) as bge,
            patch("search.quote_reader.verify") as verify,
        ):
            result = self.search(**params, detail="hướng dẫn")
        verify.assert_not_called()
        original_query, documents = bge.call_args.args
        self.assertEqual(original_query, params["q"])
        self.assertGreaterEqual(len(documents), 5)
        self.assertLessEqual(len(documents), 11)
        self.assertEqual(len({row["item_id"] for row in result["results"]}), 5)
        self.assertEqual(result["match_kind"], "other_sources")
        self.assertEqual(result["ranking"], "local_bge")
        self.assertFalse(result["can_expand"])
        self.assertIsNone(result["next_cursor"])
        self.assertEqual(self.client.get("/api/v1/search", params).json(), standard)

    def test_alternative_retrieval_runs_even_if_standard_search_has_a_match(self):
        exact = self.make_item("Định danh điện tử")
        another = self.make_item("Định danh bằng hộ chiếu")
        params = {"q": "định danh điện tử"}
        standard = self.client.get("/api/v1/search", params).json()
        self.assertEqual([row["item_id"] for row in standard["results"]], [str(exact.pk)])
        result = self.search(**params)
        self.assertEqual([row["item_id"] for row in result["results"]], [str(exact.pk), str(another.pk)])

    def test_group_scope_applies_to_broader_and_detail_candidates(self):
        topic = Topic.objects.create(owner=self.owner, name="Lưu trữ")
        foreign_topic = Topic.objects.create(owner=self.other_owner, name="Riêng")
        project = Project.objects.create(owner=self.owner, name="Hồ sơ")
        tag = Tag.objects.create(owner=self.owner, name="Cập nhật")
        active = self.make_item("Thủ tục định danh hiện hành")
        excluded = self.make_item("Thông báo định danh", note="Cửa Bắc Trạm Ba Ngòi")
        wrong_group = self.make_item("Cửa Bắc Trạm Ba Ngòi")
        deleted = self.make_item(
            "Hồ sơ định danh", note="Cửa Bắc Trạm Ba Ngòi", deleted_at=timezone.now()
        )
        private = self.make_item("Hồ sơ định danh", note="Cửa Bắc Trạm Ba Ngòi", owner=self.other_owner)
        for item in (active, excluded, wrong_group, deleted, private):
            ItemTopic.objects.create(item=item, topic=topic)
            ItemProject.objects.create(item=item, project=project)
            if item != wrong_group:
                ItemTag.objects.create(item=item, tag=tag)
        ItemTopic.objects.create(item=active, topic=foreign_topic)
        result = self.search(
            q="định danh", detail="Cửa Bắc Trạm Ba Ngòi", topic_id=topic.pk, project_id=project.pk,
            tag_id=tag.pk, exclude_item_id=excluded.pk,
        )
        self.assertEqual([row["item_id"] for row in result["results"]], [str(active.pk)])
        self.assertEqual(result["ranking"], "local_lexical")
        self.assertEqual(self.search(q="định danh", topic_id=foreign_topic.pk)["results"], [])

    def test_confirmed_detail_can_find_a_source_outside_initial_candidates(self):
        baseline = self.make_item("Hồ sơ định danh")
        detail_match = self.make_item("Trạm Ba Ngòi")
        DerivedContent.objects.create(
            item=detail_match, kind="transcript", text="Văn phòng tiếp dân tại Trạm Ba Ngòi.",
            processor="fixture", processor_version="1", input_hash="example",
        )
        stale_only = self.make_item("Bản sao")
        DerivedContent.objects.create(
            item=stale_only, kind="transcript", text="Văn phòng tiếp dân tại Trạm Ba Ngòi.",
            processor="fixture", processor_version="1", input_hash="older", status=DerivedContent.Status.STALE,
        )
        original = self.search(q="hồ sơ định danh")
        self.assertEqual([row["item_id"] for row in original["results"]], [str(baseline.pk)])
        self.assertEqual(self.search(q="hồ sơ định danh", detail="  "), original)
        self.assertEqual(self.search(q="hồ sơ định danh", detail="xyzkhôngcókếtquả"), original)
        refined = self.search(q="hồ sơ định danh", detail="Trạm Ba Ngòi")
        self.assertEqual(
            [row["item_id"] for row in refined["results"]], [str(detail_match.pk), str(baseline.pk)]
        )

    def test_website_detail_matches_stored_hosts_within_scope(self):
        baseline = self.make_item("Hồ sơ định danh")
        topic = Topic.objects.create(owner=self.owner, name="Thủ tục")
        ItemTopic.objects.create(item=baseline, topic=topic)
        link_title = self.make_item("https://thutuc.example.gov.vn/trang-goc")
        ItemTopic.objects.create(item=link_title, topic=topic)
        matches = []
        for index, (url, visible) in enumerate((
            ("https://www.thutuc.example.gov.vn/x", True),
            ("https://example.vn/thutuc.example.gov.vn/x", True),
            ("https://thutuc.example.gov.vn.example.org/u", True),
            ("https://docs.thutuc.example.gov.vn/x", True),
            ("https://thutuc.example.gov.vn/x", False),
        )):
            item = Item.objects.create(
                owner=self.owner if visible else self.other_owner, kind=Item.Kind.LINK, title=f"Tra cứu trực tuyến {index}"
            )
            ItemTopic.objects.create(item=item, topic=topic)
            Source.objects.create(item=item, original_url=url, canonical_url=url, identity_hash=str(index))
            if index == 0:
                matches.append(item.pk)
        result = self.search(q="hồ sơ định danh", detail="thutuc.example.gov.vn", topic_id=topic.pk)
        self.assertEqual(
            {row["item_id"] for row in result["results"]}, {str(pk) for pk in [baseline.pk, link_title.pk, *matches]}
        )

    def test_empty_and_incompatible_inputs(self):
        self.make_item("Định danh")
        for query in ("", " … ", "từkhóakhôngcókếtquả"):
            with self.subTest(query=query):
                self.assertEqual(self.search(q=query)["results"], [])
        for params in (
            {"q": "hồ sơ", "expand": "true"},
            {"q": "hồ sơ", "cursor_score": 1, "cursor_item_id": self.make_item("Hồ sơ").pk},
            {"q": "x" * (MAX_QUERY_LENGTH + 1)},
            {"q": "hồ sơ", "detail": "x" * (MAX_DETAIL_LENGTH + 1)},
            {"q": "hồ sơ", "detail": "x\x00y"},
            {"q": "hồ sơ", "other_sources": "false", "detail": "Hà Nội"},
        ):
            with self.subTest(params=params):
                response = self.client.get("/api/v1/search", {"other_sources": "true", **params})
                self.assertEqual(response.status_code, 422)
                self.assertEqual(response.json(), {"code": "invalid_search"})
