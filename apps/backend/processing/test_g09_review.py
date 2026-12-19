"""G09 regressions using generated captions and isolated PostgreSQL."""

from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase

from catalog.models import Item, RelatedItem
from jobs.models import Job
from search.services import SearchFilters, SearchService
from storage.models import Asset

from .document_extract import extract_local
from .document_job import extract_from_staging
from .models import DerivedContent
from .read_knowledge import ReadKnowledgeService


class CaptionBoundaryTests(SimpleTestCase):
    def assert_two_cues(self, extension, blank_lines):
        vtt = extension == "vtt"
        header = "WEBVTT\n\n" if vtt else ""
        first = "1\n00:00:00,000 --> 00:00:01,000\nXin chào"
        second = "2\n00:00:03,000 --> 00:00:04,000\nHẹn gặp lại"
        data = header + first + "\n" * (blank_lines + 1) + second
        result = self.extract(extension, data.replace(",", ".") if vtt else data)
        self.assertEqual(result["state"], "done" if blank_lines else "partial")
        self.assertEqual(
            result["parts"],
            [
                {
                    "text": "Xin chào",
                    "locator": {"cue": 1, "start_seconds": 0, "end_seconds": 1},
                },
                {
                    "text": "Hẹn gặp lại",
                    "locator": {"cue": 2, "start_seconds": 3, "end_seconds": 4},
                },
            ],
        )

    def extract(self, extension, text):
        mime = "text/vtt" if extension == "vtt" else "application/x-subrip"
        with TemporaryDirectory() as directory:
            path = Path(directory) / f"captions.{extension}"
            path.write_bytes(text.encode("utf-8"))
            return extract_local(path, mime, path.name)

    def test_srt_without_blank_line(self):
        self.assert_two_cues("srt", 0)

    def test_srt_with_one_blank_line(self):
        self.assert_two_cues("srt", 1)

    def test_srt_with_two_blank_lines(self):
        self.assert_two_cues("srt", 2)

    def test_srt_with_three_blank_lines(self):
        self.assert_two_cues("srt", 3)

    def test_vtt_without_blank_line(self):
        self.assert_two_cues("vtt", 0)

    def test_vtt_with_one_blank_line(self):
        self.assert_two_cues("vtt", 1)

    def test_vtt_with_two_blank_lines(self):
        self.assert_two_cues("vtt", 2)

    def test_vtt_with_three_blank_lines(self):
        self.assert_two_cues("vtt", 3)

    def test_vtt_crlf_with_identifiers_metadata_and_whitespace_separators(self):
        result = self.extract(
            "vtt",
            "WEBVTT - fixture\r\nKind: captions\r\n \t\r\n"
            "NOTE Ví dụ\r\nBỏ qua ghi chú\r\n\r\n\r\n"
            "cue-a\r\n00:00.250 --> 00:01.500 align:start\r\n"
            "Dòng một\r\nDòng hai\r\n \r\n\t\r\n"
            "cue-b\r\n00:03.000 --> 00:04.000\r\nTiếp theo",
        )
        self.assertEqual(
            result,
            {
                "state": "done",
                "processor": "webvtt-cues",
                "parts": [
                    {
                        "text": "Dòng một\nDòng hai",
                        "locator": {"cue": 1, "start_seconds": 0.25, "end_seconds": 1.5},
                    },
                    {
                        "text": "Tiếp theo",
                        "locator": {"cue": 2, "start_seconds": 3, "end_seconds": 4},
                    },
                ],
            },
        )

    def test_vtt_missing_separator_keeps_identifier_out_of_previous_text(self):
        result = self.extract(
            "vtt",
            "WEBVTT\n\ncue-a\n00:00.000 --> 00:01.000\nLời thứ nhất\n"
            "cue-b\n00:02.000 --> 00:03.000\nLời thứ hai",
        )
        self.assertEqual(result["state"], "partial")
        self.assertEqual(
            result["parts"],
            [
                {
                    "text": "Lời thứ nhất",
                    "locator": {"cue": 1, "start_seconds": 0, "end_seconds": 1},
                },
                {
                    "text": "Lời thứ hai",
                    "locator": {"cue": 2, "start_seconds": 2, "end_seconds": 3},
                },
            ],
        )

    def test_absent_separator_does_not_hide_invalid_timing_or_later_cue(self):
        result = self.extract(
            "srt",
            "1\n00:00:00,000 --> 00:00:01,000\nA\n"
            "2\n00:00:03,000 --> 00:00:02,000\nB\n"
            "3\n00:00:04,000 --> 00:00:05,000\nC",
        )
        self.assertEqual(result["state"], "partial")
        self.assertEqual(
            result["parts"],
            [
                {"text": "A", "locator": {"cue": 1, "start_seconds": 0, "end_seconds": 1}},
                {"text": "C", "locator": {"cue": 3, "start_seconds": 4, "end_seconds": 5}},
            ],
        )


class ReplacedCaptionTests(TestCase):
    old_bytes = b"1\n00:00:01,000 --> 00:00:02,000\nkttnaviolet"
    new_bytes = b"1\n00:00:03,000 --> 00:00:04,000\nreplacement"
    failed = {"state": "failed", "parts": [], "processor": "light-documents"}

    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "fixture.srt"
        self.owner = get_user_model().objects.create_user(username="g09-review")
        self.item = Item.objects.create(owner=self.owner, kind=Item.Kind.FILE, note="Giữ nguyên")
        self.asset = Asset.objects.create(
            item=self.item,
            mime="application/x-subrip",
            original_filename=self.path.name,
            size=len(self.old_bytes),
            sha256=sha256(self.old_bytes).hexdigest(),
        )
        self.path.write_bytes(self.old_bytes)
        extract_from_staging(self.asset, self.path)
        self.original = DerivedContent.objects.get(asset=self.asset)
        self.assertEqual(self.matches(), [("kttnaviolet", self.original.source_locator)])
        peer = Item.objects.create(owner=self.owner, kind=Item.Kind.TEXT)
        a, b = sorted((self.item.pk, peer.pk))
        self.relation = RelatedItem.objects.create(
            item_a_id=a, item_b_id=b, reason="Cùng nội dung",
            method_version="fixture", source_version=self.asset.sha256,
        )

    def matches(self):
        results = SearchService().search(SearchFilters(owner_id=self.owner.pk), "kttnaviolet")
        return [(e.snippet, e.locator) for hit in results.hits for e in hit.evidence]

    def replace(self, data):
        # Model a verified revision update. The upload adapter owns verification.
        self.asset.sha256 = sha256(data).hexdigest()
        self.asset.size = len(data)
        self.asset.content_version += 1
        self.asset.save(update_fields=["sha256", "size", "content_version"])
        self.path.write_bytes(data)

    def assert_replacement(self, data, state, expected_parts):
        self.replace(data)
        for _ in range(2):
            extract_from_staging(self.asset, self.path)

        self.original.refresh_from_db()
        self.item.refresh_from_db()
        self.relation.refresh_from_db()
        self.assertEqual(self.item.content_extract, state)
        self.assertEqual(self.item.note, "Giữ nguyên")
        self.assertEqual(self.path.read_bytes(), data)
        self.assertEqual(self.original.status, DerivedContent.Status.STALE)
        self.assertEqual(self.original.input_hash, sha256(self.old_bytes).hexdigest())
        self.assertEqual(self.original.text, "kttnaviolet")
        self.assertEqual(
            self.original.source_locator, {"cue": 1, "start_seconds": 1, "end_seconds": 2}
        )
        self.assertEqual(self.relation.status, RelatedItem.Status.STALE)
        self.assertEqual(self.matches(), [])
        self.assertEqual(
            [part["text"] for part in ReadKnowledgeService().read(self.item)["parts"]],
            expected_parts,
        )
        self.assertEqual(
            DerivedContent.objects.filter(asset=self.asset).count(), 1 + len(expected_parts)
        )
        self.assertEqual(
            Job.objects.filter(item=self.item, kind="organize").count(),
            2 if expected_parts else 1,
        )

    def test_valid_replacement(self):
        self.assert_replacement(self.new_bytes, "done", ["replacement"])

    def test_blank_replacement(self):
        self.assert_replacement(b"\n\n", "not_available", [])

    def test_end_before_start(self):
        self.assert_replacement(
            b"1\n00:00:06,000 --> 00:00:02,000\nreplacement", "not_available", []
        )

    def test_undecodable_replacement(self):
        self.assert_replacement(b"\xff", "failed", [])

    def test_transient_failure_with_same_hash_preserves_readable_version(self):
        with (
            patch("processing.document_job.PROCESSOR_VERSION", "new-parser"),
            patch("processing.document_job.extract_document", return_value=self.failed) as parse,
        ):
            extract_from_staging(self.asset, self.path)
        parse.assert_called_once()
        self.item.refresh_from_db()
        self.original.refresh_from_db()
        self.relation.refresh_from_db()
        self.assertEqual(self.item.content_extract, "done")
        self.assertEqual(self.original.status, DerivedContent.Status.ACTIVE)
        self.assertEqual(self.relation.status, RelatedItem.Status.ACTIVE)
        self.assertEqual(self.matches(), [("kttnaviolet", self.original.source_locator)])
        self.assertEqual(DerivedContent.objects.filter(asset=self.asset).count(), 1)

    def test_retry_of_failed_new_hash_can_publish_text_once(self):
        self.replace(self.new_bytes)
        with patch("processing.document_job.extract_document", return_value=self.failed):
            extract_from_staging(self.asset, self.path)
        self.assertEqual(self.matches(), [])

        for _ in range(2):
            extract_from_staging(self.asset, self.path)
        self.item.refresh_from_db()
        self.assertEqual(self.item.content_extract, "done")
        current = DerivedContent.objects.get(asset=self.asset, status=DerivedContent.Status.ACTIVE)
        self.assertEqual(current.text, "replacement")
        self.assertEqual(current.input_hash, self.asset.sha256)
        self.assertEqual(DerivedContent.objects.filter(asset=self.asset).count(), 2)

    def test_in_flight_parse_cannot_publish_after_version_only_change(self):
        def parse_then_supersede(path, *, mime, filename):
            result = extract_local(path, mime, filename)
            # Storage reconciliation can supersede bytes by changing the version
            # and deactivating derived text while keeping the stored original hash.
            Asset.objects.filter(pk=self.asset.pk).update(content_version=2)
            DerivedContent.objects.filter(pk=self.original.pk).update(
                status=DerivedContent.Status.STALE
            )
            Item.objects.filter(pk=self.item.pk).update(content_extract="not_available")
            return result

        with (
            patch("processing.document_job.PROCESSOR_VERSION", "in-flight-parser"),
            patch("processing.document_job.extract_document", side_effect=parse_then_supersede),
        ):
            extract_from_staging(self.asset, self.path)

        self.item.refresh_from_db()
        self.assertEqual(self.item.content_extract, "not_available")
        self.assertEqual(self.matches(), [])
        self.assertEqual(DerivedContent.objects.filter(asset=self.asset).count(), 1)
        self.assertEqual(Job.objects.filter(item=self.item, kind="organize").count(), 1)
