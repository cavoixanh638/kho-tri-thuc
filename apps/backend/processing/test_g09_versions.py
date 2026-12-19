"""G09 regression tests for versioned evidence and immutable authored notes."""

import hashlib
import tempfile
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4
from unittest.mock import patch

from catalog.models import Item, Source
from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase, TransactionTestCase
from django.utils import timezone
from ingestion.models import CaptureEvent
from jobs.models import Job
from jobs.repository import JobRepository
from jobs.worker import Worker
from storage.models import Asset

from .document_extract import PROCESSOR_VERSION
from .document_job import document_organize_key, extract_from_staging
from .models import DerivedContent
from .read_knowledge import ReadKnowledgeService
from .source_fetch import SourceProvenance, SourceResult, SourceStatus
from .source_jobs import fetch_source_job


class DocumentKeyTests(SimpleTestCase):
    def test_key_fits_postgres_and_distinguishes_asset_bytes_and_version(self):
        asset = SimpleNamespace(pk=uuid4(), sha256="a" * 64)
        key = document_organize_key(asset, PROCESSOR_VERSION)
        limit = Job._meta.get_field("idempotency_key").max_length
        self.assertLessEqual(len(key), limit)
        self.assertEqual(key, document_organize_key(asset, PROCESSOR_VERSION))
        versions = (PROCESSOR_VERSION, "parser-" + "b" * 57, "parser-" + "c" * 57)
        keys = {document_organize_key(asset, version) for version in versions}
        self.assertEqual(len(keys), 3)
        self.assertTrue(all(len(value) <= limit for value in keys))
        changed = SimpleNamespace(pk=asset.pk, sha256="b" * 64)
        other = SimpleNamespace(pk=uuid4(), sha256=asset.sha256)
        self.assertNotEqual(key, document_organize_key(changed, PROCESSOR_VERSION))
        self.assertNotEqual(key, document_organize_key(other, PROCESSOR_VERSION))


class DocumentVersionTests(TestCase):
    def test_reextract_same_bytes_new_parser_preserves_old_locator_and_reorganizes(self):
        owner = get_user_model().objects.create_user(username="g09-document")
        item = Item.objects.create(owner=owner, kind=Item.Kind.FILE, note="Bài tự viết")
        saved_at = item.saved_at
        data = "# Nội dung gốc".encode()
        asset = Asset.objects.create(
            item=item,
            mime="text/markdown",
            original_filename="fixture.md",
            size=len(data),
            sha256=hashlib.sha256(data).hexdigest(),
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "fixture.md"
            path.write_bytes(data)
            extract_from_staging(asset, path)
            extract_from_staging(asset, path)
            first = DerivedContent.objects.get(asset=asset)
            self.assertEqual(first.processor_version, PROCESSOR_VERSION)
            self.assertEqual(Job.objects.filter(item=item, kind="organize").count(), 1)
            next_version = "g09-next-" + "v" * 55
            with patch("processing.document_job.PROCESSOR_VERSION", next_version):
                extract_from_staging(asset, path)
                extract_from_staging(asset, path)
            self.assertEqual(path.read_bytes(), data)
        first.refresh_from_db()
        item.refresh_from_db()
        self.assertEqual(first.status, DerivedContent.Status.STALE)
        self.assertEqual(first.source_locator, {})
        self.assertEqual(first.text, data.decode())
        current = DerivedContent.objects.get(asset=asset, status=DerivedContent.Status.ACTIVE)
        self.assertEqual(current.processor_version, next_version)
        self.assertEqual(DerivedContent.objects.filter(asset=asset).count(), 2)
        self.assertEqual(Job.objects.filter(item=item, kind="organize").count(), 2)
        self.assertEqual(item.note, "Bài tự viết")
        self.assertEqual(item.saved_at, saved_at)
        keys = list(Job.objects.filter(item=item, kind="organize").values_list("idempotency_key", flat=True))
        self.assertEqual(len(set(keys)), 2)
        self.assertTrue(all(len(key) <= 128 for key in keys))

    def test_changed_verified_bytes_create_new_version_without_duplicate_retry(self):
        owner = get_user_model().objects.create_user(username="g09-changed-bytes")
        item = Item.objects.create(owner=owner, kind=Item.Kind.FILE, note="Bản ghi nguyên văn")
        old_data = "1\n00:00:01,000 --> 00:00:02,000\nNội dung cũ".encode()
        new_data = "1\n00:00:03,000 --> 00:00:04,000\nNội dung mới".encode()
        asset = Asset.objects.create(
            item=item, mime="application/x-subrip", original_filename="fixture.srt",
            size=len(old_data), sha256=hashlib.sha256(old_data).hexdigest(),
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "fixture.srt"
            path.write_bytes(old_data)
            extract_from_staging(asset, path)
            first = DerivedContent.objects.get(asset=asset)
            # Model a verified new content version; no actual Drive is used.
            asset.sha256 = hashlib.sha256(new_data).hexdigest()
            asset.size = len(new_data)
            asset.content_version += 1
            asset.save(update_fields=["sha256", "size", "content_version"])
            path.write_bytes(new_data)
            extract_from_staging(asset, path)
            extract_from_staging(asset, path)
            self.assertEqual(path.read_bytes(), new_data)
        first.refresh_from_db()
        item.refresh_from_db()
        self.assertEqual(first.status, DerivedContent.Status.STALE)
        self.assertEqual(first.source_locator["start_seconds"], 1)
        self.assertEqual(first.input_hash, hashlib.sha256(old_data).hexdigest())
        current = DerivedContent.objects.get(asset=asset, status=DerivedContent.Status.ACTIVE)
        self.assertEqual(current.source_locator["start_seconds"], 3)
        self.assertEqual(current.input_hash, asset.sha256)
        self.assertEqual(current.text, "Nội dung mới")
        self.assertEqual(DerivedContent.objects.filter(asset=asset).count(), 2)
        self.assertEqual(Job.objects.filter(item=item, kind="organize").count(), 2)
        self.assertEqual(item.note, "Bản ghi nguyên văn")


class WebVersionTests(TransactionTestCase):
    def test_changed_response_hash_replaces_active_locator_once(self):
        url = "https://example.test/article"
        owner = get_user_model().objects.create_user(username="g09-web")
        item = Item.objects.create(owner=owner, kind=Item.Kind.LINK, note="Bài tự viết")
        capture = CaptureEvent.objects.create(
            owner=owner, item=item, raw_kind=CaptureEvent.Kind.LINK,
            original_url=url, raw_text="Ghi chú nguồn",
        )
        source = Source.objects.create(
            item=item, original_url=url, canonical_url=url, identity_hash="g09-web",
        )
        worker = Worker({"fetch_source": fetch_source_job})
        first = None
        for index, body_hash in enumerate(("a" * 64, "b" * 64, "b" * 64)):
            job = JobRepository.enqueue(
                kind="fetch_source", idempotency_key=f"g09-{index}", item=item,
                input_ref={"source_id": source.pk, "capture_id": str(capture.pk)},
            )
            result = SourceResult(
                SourceStatus.FETCHED,
                SourceProvenance(
                    url, timezone.now(), response_url=url, http_status=200,
                    content_type="text/html", body_sha256=body_hash,
                ),
                text="Văn bản không đổi",
            )
            with patch("processing.source_jobs.fetch_source", return_value=result):
                self.assertTrue(worker.run_once())
            job.refresh_from_db()
            self.assertEqual(job.state, Job.State.DONE)
            if index == 0:
                first = DerivedContent.objects.get(item=item)
        first.refresh_from_db()
        item.refresh_from_db()
        capture.refresh_from_db()
        self.assertEqual(first.status, DerivedContent.Status.STALE)
        self.assertEqual(first.source_locator["body_sha256"], "a" * 64)
        current = DerivedContent.objects.get(item=item, status=DerivedContent.Status.ACTIVE)
        self.assertEqual(current.source_locator["body_sha256"], "b" * 64)
        self.assertEqual(DerivedContent.objects.filter(item=item).count(), 2)
        self.assertEqual(Job.objects.filter(item=item, kind="organize").count(), 2)
        self.assertEqual(item.note, "Bài tự viết")
        self.assertEqual(capture.raw_text, "Ghi chú nguồn")
        knowledge = ReadKnowledgeService().read(item)
        self.assertEqual(knowledge["parts"][0]["source"]["state"], "current")
        self.assertEqual(knowledge["text"], item.note)
