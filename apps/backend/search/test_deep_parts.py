from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from catalog.models import Item, Source
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from docx import Document
from processing.document_extract import docx_parts
from processing.models import DerivedContent
from storage.models import Asset

from . import deep_encoder, deep_parts
from .deep_lexical import DeepDocument
from .test_deep_encoder import FakeEncoder


class DeepPartTests(TestCase):
    def setUp(self):
        self.owner = get_user_model().objects.create_user("part-reader")
        self.other = get_user_model().objects.create_user("other-reader")
        self.item = Item.objects.create(owner=self.owner, title="Hồ sơ", kind="text", note="Lời ghi riêng")
        self.client.force_login(self.owner)
        self.dir = Path(self.enterContext(TemporaryDirectory()))
        (self.dir / "model.onnx").touch()
        self.enterContext(self.settings(
            SEARCH_DEEP_MODEL_DIR=str(self.dir), SEARCH_BGE_MODEL_DIR=str(self.dir),
            SEARCH_DEEP_CACHE_DIR=str(self.dir / "cache"),
        ))
        self.model = FakeEncoder()
        self.enterContext(patch("search.deep_encoder._load", return_value=self.model))
        self.reader = self.enterContext(patch("search.reranking.score_passages", side_effect=self.rank))

    def part(self, text, locator, item=None, **options):
        fields = dict(item=item or self.item, status="active", kind="document_text", source_locator=locator,
                      processor="local", processor_version="1", input_hash="a" * 64)
        return DerivedContent.objects.create(text=text, **{**fields, **options})

    def doc(self):
        return DeepDocument(str(self.item.pk), self.item.title, self.item.note)

    @staticmethod
    def rank(query, rows):
        return [8.0 if "mountain" in text else -4.0 for text in rows]

    def search(self, **kwargs):
        response = self.client.get("/api/v1/search", {"q": "mountain", "other_sources": True, **kwargs})
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["ranking"], "deep_context")
        return data["results"]

    def test_pdf_hit_warms_on_disk_is_deduplicated_and_keeps_exact_version(self):
        asset = Asset.objects.create(item=self.item, sha256="a" * 64, mime="application/pdf",
                                     original_filename="Hồ sơ.pdf", content_version=7)
        self.part("Phần giới thiệu", {"page": 1}, asset=asset)
        winner = self.part("Đường lên mountain", {"page": 2}, asset=asset)
        self.part("mountain phụ lục", {"page": 3}, asset=asset)
        other = Item.objects.create(owner=self.owner, kind="text", title="Sổ khác")
        self.assertTrue(deep_parts.prepare_item_index(self.item.pk))
        self.assertTrue(deep_parts.prepare_item_index(other.pk))
        files = list(self.dir.rglob("passages-v1/*.npz"))
        self.assertTrue(files)
        self.assertNotIn(winner.text.encode(), files[0].read_bytes())
        query_model = FakeEncoder()
        with patch("search.deep_encoder._load", return_value=query_model):
            result = self.search()
        self.assertEqual(len(query_model.encoded), 1)  # Only the question in a second process.
        self.assertEqual([hit["item_id"] for hit in result], [str(self.item.pk), str(other.pk)])
        evidence = result[0]["evidence"][0]
        self.assertEqual(evidence["source"], "derived_content")
        self.assertEqual(evidence["locator"], {"page": 2})
        self.assertIn("mountain", evidence["snippet"])
        self.assertEqual(evidence["provenance"]["derived_content_id"], winner.pk)
        self.assertEqual(evidence["provenance"]["asset_id"], str(asset.pk))
        self.assertEqual(evidence["provenance"]["asset_version"], 7)
        self.item.refresh_from_db()
        self.assertEqual(self.item.note, "Lời ghi riêng")

    def test_last_section_of_authored_and_extracted_markdown(self):
        text = "# Khởi đầu\n" + "mở đầu " * 1500 + "\n## Lịch trình\nBản đồ mountain"
        row = self.part(text, {})
        hit = self.search()[0]["evidence"][0]
        self.assertEqual(hit["locator"], {"section": "Lịch trình"})
        self.assertIn("mountain", hit["snippet"])
        row.delete()
        self.item.note = text
        self.item.save(update_fields=["note"])
        hit = self.search()[0]["evidence"][0]
        self.assertEqual(hit["source"], "item")
        self.assertEqual(hit["locator"], {"section": "Lịch trình"})
        self.assertFalse(hit["provenance"])

    def test_docx_section_carried_through_paragraphs_and_tables(self):
        path = self.dir / "notes.docx"
        doc = Document()
        doc.add_heading("Tài liệu", 1)
        doc.add_paragraph("Mở đầu")
        doc.add_heading("Bản đồ", 2)
        doc.add_table(1, 1).cell(0, 0).text = "mountain"
        doc.save(path)
        _, parts = docx_parts(path)
        self.assertEqual(parts[1]["locator"], {"block": 2, "section": "Tài liệu"})
        for part in parts:
            self.part(part["text"], part["locator"])
        self.assertEqual(self.search()[0]["evidence"][0]["locator"], {"block": 4, "section": "Bản đồ"})

    def test_timed_transcript_and_caption_only_expose_selected_text_and_time(self):
        transcript = self.part("Giới thiệu\n\nĐịa điểm mountain", {
            "segments": [{"start": 0, "end": 1, "text": "Giới thiệu"},
                         {"start": 9.5, "end": 14, "text": "Địa điểm mountain"}],
            "url": "not public",
        }, kind="video_transcript")
        hit = self.search()[0]["evidence"][0]
        self.assertEqual(hit["locator"], {"start_seconds": 9.5, "end_seconds": 14})
        self.assertNotIn("Giới thiệu", str(hit))
        transcript.delete()
        self.part("mountain", {"cue": 3, "start_seconds": 6.5, "end_seconds": 7.5})
        self.assertEqual(self.search()[0]["evidence"][0]["locator"],
                         {"cue": 3, "start_seconds": 6.5, "end_seconds": 7.5})

    def test_invalid_locator_never_creates_a_phantom_timestamp(self):
        for raw in ({"segments": [{"start": 10, "end": 5, "text": "mountain"}]},
                    {"segments": [{"start": 1, "end": 5, "text": "unrelated"}]},
                    {"page": True, "start_seconds": -1}, {"schema_version": 2, "page": 3}):
            with self.subTest(raw=raw):
                row = self.part("mountain", raw, kind="video_transcript")
                self.assertIsNone(self.search()[0]["evidence"][0]["locator"])
                row.delete()

    def test_fresh_scope_excludes_cross_owner_deleted_stale_mismatched_and_changed_sources(self):
        foreign = Item.objects.create(owner=self.other, kind="text", title="outside")
        deleted = Item.objects.create(owner=self.owner, kind="text", title="deleted", deleted_at=timezone.now())
        self.part("mountain private", {}, foreign)
        self.part("mountain deleted", {}, deleted)
        self.part("mountain stale", {}, status="stale")
        self.part("mountain failed", {}, status="failed")
        asset = Asset.objects.create(item=foreign, sha256="a" * 64)
        self.part("mountain foreign asset", {}, asset=asset)
        changed = Asset.objects.create(item=self.item, sha256="b" * 64)
        self.part("mountain old bytes", {}, asset=changed)
        src = Source.objects.create(item=self.item, original_url="https://example.org/a",
                                    canonical_url="https://example.org/a", identity_hash="d" * 64,
                                    metadata={"fetch": {"provenance": {"body_sha256": "b" * 64}}})
        self.part("mountain web", {"source_id": src.pk, "body_sha256": "c" * 64}, kind="web_text")
        self.part("mountain unknown version", {"source_id": src.pk}, kind="web_text")
        self.assertEqual(deep_parts.passages_for([self.doc()]), {})
        self.assertNotIn("mountain", str(self.search()))
        self.assertFalse(any(self.dir.rglob("passages-v1/*.npz")))
        self.assertTrue(deep_parts.prepare_item_index(deleted.pk))

    def test_replacement_while_ranking_must_not_show_old_evidence(self):
        row = self.part("mountain", {"page": 2})

        def replace_during_read(query, texts):
            DerivedContent.objects.filter(pk=row.pk).update(status="stale")
            return self.rank(query, texts)

        self.reader.side_effect = replace_during_read
        self.assertEqual(self.search(), [])

    def test_cache_changes_for_new_text_and_rebinds_for_new_coordinates(self):
        row = self.part("mountain", {"page": 3})
        self.assertTrue(deep_parts.prepare_item_index(self.item.pk))
        calls = len(self.model.encoded)
        row.source_locator = {"page": 7}
        row.save(update_fields=["source_locator"])
        self.assertTrue(deep_parts.prepare_item_index(self.item.pk))
        self.assertEqual(len(self.model.encoded), calls)
        self.assertEqual(self.search()[0]["evidence"][0]["locator"], {"page": 7})
        row.text = "Đã thay đổi"
        row.save(update_fields=["text"])
        self.assertNotIn("mountain", str(self.search()))

    def test_ordinary_lookup_never_encodes_or_reads_passage_cache(self):
        self.part("mountain", {"page": 3})
        with patch.object(deep_parts, "passages_for", side_effect=AssertionError("deep only")):
            result = self.client.get("/api/v1/search", {"q": "mountain"}).json()
        self.assertEqual(result["ranking"], "lexical")
        self.assertEqual(result["results"][0]["evidence"][0]["locator"], {"page": 3})
        self.assertFalse(self.model.encoded)

    def test_disk_retry_repersists_missing_files_without_reencoding(self):
        self.part("mountain", {"page": 8})
        self.assertTrue(deep_parts.prepare_item_index(self.item.pk))
        files = list(self.dir.rglob("*.npz"))
        self.assertEqual({p.parent.name for p in files}, {"dense", "tokens", "passages-v1"})
        calls = len(self.model.encoded)
        for path in files:
            path.unlink()
        self.assertTrue(deep_parts.prepare_item_index(self.item.pk))
        self.assertEqual(len(self.model.encoded), calls)
        self.assertTrue(all(p.is_file() for p in files))

    def test_corrupt_passage_cache_is_rebuilt_and_idle_worker_releases_encoder(self):
        self.part("mountain", {"page": 14})
        self.assertTrue(deep_parts.prepare_item_index(self.item.pk))
        [path] = self.dir.rglob("passages-v1/*.npz")
        path.write_bytes(b"truncated")
        other = FakeEncoder()
        with patch.object(deep_encoder, "_load", return_value=other), patch.object(deep_encoder, "_model", other):
            self.assertTrue(deep_parts.prepare_item_index(self.item.pk))
            self.assertEqual(len(other.encoded), 1)
            self.assertNotEqual(path.read_bytes(), b"truncated")
            deep_encoder.release_model()
            self.assertIsNone(deep_encoder._model)
            self.assertIsNone(other.cache)
