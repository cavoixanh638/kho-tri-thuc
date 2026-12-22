from pathlib import Path
from io import StringIO
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from catalog.models import Item, ItemTag, Source, Tag

from .deep_lexical import DeepDocument
from .deep_ranking import rank_deep_context
from .deep_qlvb import document_inputs, retrieval_order
from .prepare_bge import MODEL_FILES as RERANKER_FILES
from .services import SearchFilters


class DeepSourceApiTests(TestCase):
    def setUp(self):
        self.owner = get_user_model().objects.create(username="deep-owner")
        self.foreign = get_user_model().objects.create(username="deep-foreign")
        self.client.force_login(self.owner)
        directory = self.enterContext(TemporaryDirectory())
        (Path(directory) / "model.onnx").touch()
        self.enterContext(self.settings(SEARCH_DEEP_MODEL_DIR=directory, SEARCH_BGE_MODEL_DIR="fake-test"))
        self.seen = []
        self.mutate = None
        self.features = self.enterContext(patch("search.deep_encoder.semantic_features", side_effect=self.signals))
        self.enterContext(patch("search.reranking.score_passages", side_effect=lambda q, rows: [0.0] * len(rows)))

    def item(self, title, **fields):
        return Item.objects.create(owner=fields.pop("owner", self.owner), title=title, kind="text", **fields)

    def signals(self, query, documents, **options):
        self.seen.append(tuple(documents))
        if self.mutate:
            self.mutate()
        keys = [doc.id for doc in documents]
        return SimpleNamespace(dense_scores=dict.fromkeys(keys, 0.6), qlvb_orders=lambda: (keys, keys),
                               token_ranker=lambda lane: lane)

    def request(self, **options):
        response = self.client.get("/api/v1/search", {"q": "vườn bách thảo", **options})
        self.assertEqual(response.status_code, 200)
        return response.json()

    def test_only_button_runs_models_and_encodes_current_visible_notes(self):
        note = self.item("Vườn bách thảo", note="Cây lan ở khu nhà kính.")
        hidden = self.item("Trong thùng rác", deleted_at=timezone.now())
        private = self.item("Ghi chú riêng", owner=self.foreign)
        excluded = self.item("Loại trừ")
        self.item("Ngoài nhãn")
        tag = Tag.objects.create(owner=self.owner, name="Đang xem")
        for row in (note, hidden, private, excluded):
            ItemTag.objects.create(tag=tag, item=row)
        scope = {"tag_id": tag.pk, "exclude_item_id": excluded.pk}
        baseline = self.request(**scope)
        self.features.assert_not_called()
        url = "https://example.org/hoa-lan"
        Source.objects.create(item=note, original_url=url, canonical_url=url, identity_hash="a" * 64)
        page = self.request(other_sources="true", **scope)
        self.assertEqual(self.seen[-1], (DeepDocument(str(note.pk), note.title, note.note, "", url),))
        self.assertEqual(page["ranking"], "deep_context")
        self.assertEqual([r["item_id"] for r in page["results"]], [str(note.pk)])
        self.assertIsNone(page["next_cursor"])
        self.assertEqual(self.request(**scope), baseline)
        self.features.assert_called_once()

        note.note = "Nhà kính chuyển sang khu B."
        note.save(update_fields=["note"])
        next_page = self.request(other_sources="true", **scope)
        self.assertEqual(self.seen[-1][0].note, note.note)
        self.assertNotIn("Cây lan", str(next_page["results"][0]["evidence"]))
        self.mutate = lambda: Item.objects.filter(pk=note.pk).update(deleted_at=timezone.now())
        self.assertEqual(self.request(other_sources="true", **scope)["results"], [])

    def test_weak_evidence_is_advisory_and_specific_to_the_verified_page(self):
        for i in range(6):
            self.item(f"Biển đảo {i}", note="Tàu cá đã về bến.")
        with patch("search.reranking.score_passages", side_effect=lambda q, rows: [-12.] * len(rows)):
            page = self.request(other_sources="true")
            self.assertEqual(page["evidence_status"], "insufficient")
            self.assertEqual(len(page["results"]), 5)
            self.assertNotIn("evidence_status", self.request())
            self.assertNotIn("evidence_status", self.request(other_sources="true", detail="tàu cá"))
            self.mutate = lambda: Item.objects.filter(owner=self.owner).update(deleted_at=timezone.now())
            gone = self.request(other_sources="true")
            self.assertEqual(gone["results"], [])
            self.assertNotIn("evidence_status", gone)

    def test_shortcut_never_skips_visibility_check_and_preserves_detail_and_phrase_pools(self):
        first = self.item("Vườn bách thảo", note="Vườn bách thảo có hoa lan.")
        for i in range(6):
            self.item(f"Biển đảo {i}", note="Tàu về bến.")

        def strong(query, documents, **options):
            signals = self.signals(query, documents, **options)
            signals.dense_scores = {d.id: .99 if d.id == str(first.pk) else .01 for d in documents}
            return signals

        self.features.side_effect = strong
        incomplete = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(self.settings(SEARCH_BGE_MODEL_DIR=str(incomplete)))
        with patch("search.reranking.score_passages", return_value=None):
            fallback = self.request(other_sources="true")
            self.assertEqual(fallback["ranking"], "local_lexical")
            self.assertNotIn("evidence_status", fallback)
        for name in RERANKER_FILES:
            path = incomplete / name
            path.parent.mkdir(exist_ok=True)
            path.touch()
        with patch("search.reranking.score_passages", return_value=None):
            truncated = self.request(other_sources="true")
            self.assertEqual(truncated["ranking"], "local_lexical")
        # Model calls are mocked. Use small fixtures with the declared sizes.
        fixtures = {name: (1, "") for name in RERANKER_FILES}
        self.enterContext(patch("search.deep_sources.RERANKER_FILES", fixtures))
        for name in fixtures:
            (incomplete / name).write_bytes(b"x")
        with patch("search.deep_sources.rank_deep_context", wraps=rank_deep_context) as rank:
            for options in ({"q": '"vườn bách thảo"'}, {"q": "“vườn bách thảo”"}, {"q": "«vườn bách thảo»"},
                            {"q": "＂vườn bách thảo＂"}, {"detail": "hoa lan"}):
                with self.subTest(options=options):
                    rank.reset_mock()
                    self.request(other_sources="true", **options)
                    rank.assert_called_once()
                    self.assertFalse(rank.call_args.kwargs["allow_shortcut"])
        self.mutate = lambda: Item.objects.filter(pk=first.pk).update(deleted_at=timezone.now())
        with patch("search.deep_qlvb.retrieval_order") as wide, patch("search.reranking.score_passages") as pairs:
            page = self.request(other_sources="true")
        self.assertEqual(page["ranking"], "deep_context")
        self.assertNotIn("evidence_status", page)
        self.assertEqual(len(page["results"]), 4)
        self.assertNotIn(str(first.pk), [hit["item_id"] for hit in page["results"]])
        wide.assert_not_called()
        pairs.assert_not_called()

    def test_detail_keeps_a_source_from_outside_the_original_five(self):
        notes = [self.item(f"Tư liệu {i}", note="Vườn lan bên hồ") for i in range(9)]
        page = self.request(other_sources="true", q="vườn lan")
        self.assertEqual(len(page["results"]), 5)
        presented = {hit["item_id"] for hit in page["results"]}
        extra = next(note for note in notes if str(note.pk) not in presented)
        url = "https://vuonlan.example.org/anh/"
        Source.objects.create(item=extra, original_url=url, canonical_url=url, identity_hash="b" * 64)
        narrowed = self.request(other_sources="true", q="vườn lan", detail="vuonlan.example.org")
        self.assertEqual(narrowed["ranking"], "deep_context")
        self.assertEqual(narrowed["results"][0]["item_id"], str(extra.pk))
        self.assertIn(page["results"][0]["item_id"], [row["item_id"] for row in narrowed["results"]])

    def test_model_failure_falls_back_and_empty_scope_does_not_encode(self):
        self.item("Vườn bách thảo")
        self.features.side_effect = lambda *args, **kwargs: None
        page = self.request(other_sources="true")
        self.assertIn(page["ranking"], {"local_bge", "local_lexical"})
        self.assertNotIn("evidence_status", page)
        self.assertTrue(page["results"])
        self.features.reset_mock()
        tag = Tag.objects.create(owner=self.owner, name="Nhãn trống")
        self.assertEqual(self.request(other_sources="true", tag_id=tag.pk)["results"], [])
        self.features.assert_not_called()

    def test_quoted_phrase_and_context_windows_are_scoped_and_ordered(self):
        note = self.item("Lịch hẹn", note="Điểm tập trung ở nhà kính.")
        self.item("Nhà bên cạnh", note="Cửa kính.")
        self.item("Nhà kính", owner=self.foreign)
        self.assertEqual(retrieval_order('xem “nhà kính”', SearchFilters(self.owner.pk), None), [str(note.pk)])
        subject = DeepDocument("k", "Khu bảo tồn", "a" * 1850)
        coarse, windows = document_inputs(subject)
        self.assertEqual(coarse, subject.title + "\n" + "a" * 300)
        prefix = "[Khu bảo tồn]\\n"
        self.assertEqual([len(window.removeprefix(prefix)) for window in windows], [1000, 1000, 250])

    def test_preindex_prepares_only_active_document_text(self):
        active = self.item("Cẩm nang", note="Thời vụ", description="Năm 2026")
        self.item("Đã xóa", deleted_at=timezone.now())
        out = StringIO()
        with patch("search.management.commands.prepare_deep_index.prepare_documents", return_value=True) as prepare:
            call_command("prepare_deep_index", stdout=out)
        [doc] = prepare.call_args.args[0]
        self.assertEqual((doc.id, doc.title, doc.note, doc.description),
                         (str(active.pk), "Cẩm nang", "Thời vụ", "Năm 2026"))
        self.assertIn("Prepared 1 active notes", out.getvalue())
