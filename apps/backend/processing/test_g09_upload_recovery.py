"""G09/G07 integration: real PostgreSQL, fake Drive, generated Markdown."""

from hashlib import sha256
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
from uuid import UUID

from catalog.models import Item
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TransactionTestCase, override_settings
from django.utils import timezone
from ingestion.models import CaptureEvent
from jobs.models import Job
from jobs.worker import Worker
from storage.models import Asset, StorageLocation
from storage.service import DriveStorage
from storage.test_drive_storage import FakeDrive
from storage.upload_job import UPLOAD_KIND, staging_path, upload_asset
from storage.uploads import accept_upload

from .document_extract import PROCESSOR_VERSION
from .document_job import extract_from_staging
from .models import DerivedContent


class SourceUploadRecoveryTests(TransactionTestCase):
    def test_lost_response_then_verified_extraction_and_replay(self):
        owner = get_user_model().objects.create_user(username="g09-recovery")
        payload = "# Bài mẫu\n\nNội dung tiếng Việt".encode()
        note = "Ghi chú nguyên văn"
        stage = self.enterContext(TemporaryDirectory())
        self.enterContext(override_settings(UPLOAD_STAGING_ROOT=stage))

        def submit():
            return accept_upload(
                owner,
                SimpleUploadedFile("fixture.md", payload, content_type="text/markdown"),
                request_key="g09-recovery",
                note=note,
            )

        job, created = submit()
        self.assertTrue(created)
        asset = Asset.objects.get(pk=UUID(job.input_ref["asset_id"]))
        item = asset.item
        event = CaptureEvent.objects.get(item=item, raw_kind=CaptureEvent.Kind.FILE)
        event_time, saved_at = event.server_received_at, item.saved_at
        path = staging_path(asset.pk)
        drive = FakeDrive()
        drive.lose_upload_response = True
        storage = DriveStorage(
            drive, SimpleNamespace(owner_id=owner.pk, root_folder_id="root")
        )

        def extract_verified(verified_asset, staged):
            self.assertEqual(verified_asset.pk, asset.pk)
            self.assertEqual(staged.read_bytes(), payload)
            self.assertEqual(
                verified_asset.locations.get().status, StorageLocation.Status.VERIFIED
            )
            extract_from_staging(verified_asset, staged)

        worker = Worker({UPLOAD_KIND: upload_asset})
        with (
            patch("storage.upload_job.storage_for_owner", return_value=storage),
            patch("storage.upload_job.extract_from_staging", side_effect=extract_verified) as extraction,
        ):
            self.assertTrue(worker.run_once())
            job.refresh_from_db()
            self.assertEqual(job.state, Job.State.RETRY)
            self.assertEqual(path.read_bytes(), payload)
            self.assertEqual(asset.locations.get().status, StorageLocation.Status.PENDING)
            self.assertFalse(DerivedContent.objects.filter(asset=asset).exists())
            extraction.assert_not_called()
            replay, created = submit()
            self.assertFalse(created)
            self.assertEqual(replay.pk, job.pk)

            Job.objects.filter(pk=job.pk).update(retry_at=timezone.now())
            self.assertTrue(worker.run_once())
            job.refresh_from_db()
            self.assertEqual(job.state, Job.State.DONE)
            extraction.assert_called_once()
            self.assertFalse(path.exists())
            replay, created = submit()
            self.assertFalse(created)
            self.assertEqual(replay.pk, job.pk)
            self.assertFalse(worker.run_once())

        self.assertEqual((drive.reservations, drive.uploads), (1, 1))
        location = asset.locations.get()
        self.assertEqual(location.status, StorageLocation.Status.VERIFIED)
        self.assertEqual(
            drive.files[location.provider_file_id]["sha256Checksum"], sha256(payload).hexdigest()
        )
        self.assertEqual(Asset.objects.filter(item=item).count(), 1)
        self.assertEqual(CaptureEvent.objects.filter(item=item).count(), 1)
        event.refresh_from_db()
        item.refresh_from_db()
        self.assertEqual(event.server_received_at, event_time)
        self.assertEqual(item.saved_at, saved_at)
        self.assertEqual(item.note, note)
        self.assertEqual(item.content_extract, "done")
        self.assertEqual(item.asset_storage, "verified")
        part = DerivedContent.objects.get(asset=asset, status=DerivedContent.Status.ACTIVE)
        self.assertEqual(part.input_hash, asset.sha256)
        self.assertEqual(part.processor_version, PROCESSOR_VERSION)
        self.assertEqual(part.text, payload.decode())
        self.assertEqual(Job.objects.filter(item=item, kind="organize").count(), 1)
        self.assertEqual(Item.objects.filter(owner=owner).count(), 1)
