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
from .deep_qlvb import document_inputs, retrieval_order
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
