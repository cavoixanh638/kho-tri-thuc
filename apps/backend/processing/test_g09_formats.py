"""G09: synthetic fixtures; no provider connection, account or paid service."""

import hashlib
import ipaddress
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from PIL import Image
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from .document_extract import extract_document, extract_local
from .source_document_text import read_unicode
from .source_fetch import SourceMaterial, SourceMetadata, SourceProvenance, SourceResult
from .source_fetch import SourceStatus, fetch_source
from .source_http import Response


class SourceIntakeFormatTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def extract(self, name, payload, mime="application/octet-stream"):
        path = self.root / name
        path.write_bytes(payload)
        result = extract_document(path, mime=mime, filename=name)
        self.assertEqual(hashlib.sha256(path.read_bytes()).digest(), hashlib.sha256(payload).digest())
        return result

    def test_unicode_markdown_bom_and_bounded_multibyte(self):
        text = "# Bài viết\n\nTiếng Việt: Đắk Lắk 😃"
        for encoding in ("utf-8-sig", "utf-16", "utf-32"):
            with self.subTest(encoding=encoding):
                result = self.extract("note.md", text.encode(encoding))
                self.assertEqual(result["state"], "done")
                self.assertEqual(result["processor"], "utf-8-markdown")
                self.assertEqual(result["parts"][0]["text"], text)
        path = self.root / "large.md"
        path.write_bytes(("a" + "😃" * 100).encode())
        self.assertEqual(read_unicode(path, 5), ("partial", "a😃😃😃😃"))
        self.assertEqual(self.extract("bad.txt", b"\xff")["state"], "failed")

    def test_html_upload_does_not_include_head_or_scripts(self):
        body = (
            "<head><title>Chỉ tiêu đề</title></head>"
            "<body><nav>Quảng cáo</nav><main><p>Đoạn tiếng Việt</p>"
            "<script>hidden()</script><p>Đoạn thứ hai</p></main></body>"
        )
        result = self.extract("source.html", body.encode("utf-16"))
        self.assertEqual(result["state"], "done")
        self.assertEqual(result["parts"], [{"text": "Đoạn tiếng Việt\nĐoạn thứ hai", "locator": {}}])
        self.assertEqual(
            self.extract("empty.htm", b"<title>Only a title</title>")["state"],
            "not_available",
        )

    def test_srt_cues_unicode_and_invalid_time(self):
        text = (
            "1\r\n00:00:01,250 --> 00:00:03,500\r\nXin chào Việt Nam\r\n\r\n"
            "2\r\n00:00:05,000 --> 00:00:04,000\r\nInvalid\r\n\r\n"
            "3\r\n00:01:00,000 --> 00:01:03,000\r\nCâu tiếp theo"
        )
        result = self.extract("captions.srt", text.encode("utf-8-sig"))
        self.assertEqual(result["state"], "partial")
        self.assertEqual(
            result["parts"],
            [
                {"text": "Xin chào Việt Nam", "locator": {"cue": 1, "start_seconds": 1.25, "end_seconds": 3.5}},
                {"text": "Câu tiếp theo", "locator": {"cue": 3, "start_seconds": 60, "end_seconds": 63}},
            ],
        )

    def test_vtt_skips_notes_and_never_fabricates_times(self):
        text = (
            "WEBVTT\n\nNOTE hidden\nnot a cue\n\n"
            "cue-a\n00:01.000 --> 00:02.000 align:start\nCó lời\n\n"
            "00:03.000 --> 00:04.000\nTiếng Việt"
        )
        result = self.extract("captions.vtt", text.encode(), "text/vtt")
        self.assertEqual(result["state"], "done")
        self.assertEqual([p["text"] for p in result["parts"]], ["Có lời", "Tiếng Việt"])
        self.assertEqual(result["parts"][0]["locator"]["start_seconds"], 1)
        self.assertEqual(self.extract("bad.vtt", b"not WEBVTT")["state"], "failed")
        self.assertEqual(self.extract("empty.srt", b"")["state"], "not_available")

    def test_caption_clipping_drops_incomplete_final_block(self):
        path = self.root / "bounded.srt"
        first = "1\n00:00:01,000 --> 00:00:02,000\nFirst\n\n"
        path.write_text(first + "2\n00:00:02,000 --> 00:00:03,000\n" + "x" * 200, encoding="utf-8")
        with patch("processing.document_extract.MAX_TEXT", len(first) + 35):
            result = extract_local(path, "application/x-subrip", "bounded.srt")
        self.assertEqual(result["state"], "partial")
        self.assertEqual([part["text"] for part in result["parts"]], ["First"])

    def test_pdf_two_columns_and_image_only_page_report_partial(self):
        text_pdf = self.root / "columns.pdf"
        writer = PdfWriter()
        page = writer.add_blank_page(width=400, height=400)
        font = DictionaryObject(
            {NameObject("/Type"): NameObject("/Font"),
             NameObject("/Subtype"): NameObject("/Type1"),
             NameObject("/BaseFont"): NameObject("/Helvetica")}
        )
        page[NameObject("/Resources")] = DictionaryObject(
            {NameObject("/Font"): DictionaryObject({NameObject("/F1"): writer._add_object(font)})}
        )
        stream = DecodedStreamObject()
        stream.set_data(
            b"BT /F1 12 Tf 10 300 Td (Left column) Tj ET "
            b"BT /F1 12 Tf 220 300 Td (Right column) Tj ET"
        )
        page[NameObject("/Contents")] = writer._add_object(stream)
        writer.write(text_pdf)
        result = extract_document(text_pdf, mime="application/pdf", filename="columns.pdf")
        self.assertEqual(result["state"], "done")
        self.assertEqual(result["parts"][0]["locator"], {"page": 1})
        for token in ("Left column", "Right column"):
            self.assertIn(token, result["parts"][0]["text"])
        scan = self.root / "scan.pdf"
        Image.new("RGB", (100, 100), "white").save(scan, "PDF")
        self.assertEqual(extract_document(scan, mime="application/pdf", filename="scan.pdf")["state"], "not_available")
        mixed = self.root / "mixed.pdf"
        writer.append(scan)
        writer.write(mixed)
        result = extract_document(mixed, mime="application/pdf", filename="mixed.pdf")
        self.assertEqual(result["state"], "partial")
        self.assertEqual([part["locator"] for part in result["parts"]], [{"page": 1}])

    def test_simulated_platform_title_only_not_web_text_or_transcript(self):
        resolver = Mock(return_value=(ipaddress.ip_address("93.184.216.34"),))
        for url in (
            "https://www.youtube.com/watch?v=fixture",
            "https://www.facebook.com/watch/?v=123",
            "https://www.tiktok.com/@fixture/video/123",
        ):
            with self.subTest(url=url):
                body = "<head><title>Tiêu đề video</title></head><h1>Tiêu đề video</h1>".encode()
                transport = Mock(return_value=Response(200, media_type="text/html", body=body))
                result = fetch_source(url, resolver=resolver, transport=transport)
                self.assertEqual(result.status, SourceStatus.FETCHED)
                self.assertEqual(result.available, (SourceMaterial.METADATA,))
                self.assertIsNone(result.text)
                transport.assert_called_once()

    def test_empty_material_not_reported_as_readable(self):
        from datetime import UTC, datetime

        result = SourceResult(
            SourceStatus.FETCHED,
            SourceProvenance("https://example.test", datetime.now(UTC)),
            SourceMetadata("", " "),
            text=" \n",
        )
        self.assertEqual(result.available, ())
