"""Isolated Drive recovery regressions; no OAuth/Drive network calls."""
from hashlib import sha256
from io import BytesIO
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from catalog.models import Item, ItemTopic, Topic
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from ingestion.models import CaptureEvent
from jobs.handlers import JobFailure
from jobs.models import Job

from .drive import DriveError
from .models import Asset, StorageLocation
from .reconcile import RECONCILE_FIELDS, probe_location, reconcile_location
from .service import DriveStorage
from .test_drive_storage import FakeDrive
from .upload_job import UPLOAD_KIND, staging_path, upload_asset


@override_settings(GEMINI_OCR_ENABLED=False)
class DrivePermissionRecoveryTests(TestCase):
    payload = b"synthetic original bytes"

    @classmethod
    def setUpTestData(cls):
        cls.owner = get_user_model().objects.create_user(username="g07-fixture")
        cls.item = Item.objects.create(
            owner=cls.owner, kind=Item.Kind.FILE, title="Original", note="Authored note"
        )
        cls.event = CaptureEvent.objects.create(
            owner=cls.owner, item=cls.item, raw_kind=CaptureEvent.Kind.TEXT,
            raw_text="Original receipt",
        )
        cls.topic = Topic.objects.create(owner=cls.owner, name="Fixture topic")
        cls.assignment = ItemTopic.objects.create(
            item=cls.item, topic=cls.topic, user_pinned=True
        )
        cls.asset = Asset.objects.create(
            item=cls.item, mime="application/octet-stream",
            size=len(cls.payload), sha256=sha256(cls.payload).hexdigest(),
            original_filename="fixture.bin",
        )
        cls.job = Job.objects.create(
            kind=UPLOAD_KIND, item=cls.item, idempotency_key="g07-fixture",
            input_ref={"asset_id": str(cls.asset.pk)},
        )

    def setUp(self):
        self.drive = FakeDrive()
        self.account = SimpleNamespace(owner_id=self.owner.pk, root_folder_id="root")
        self.storage = DriveStorage(self.drive, self.account)
        self.stage = self.enterContext(TemporaryDirectory())
        self.enterContext(override_settings(UPLOAD_STAGING_ROOT=self.stage))
        self.location = self.storage.save(self.asset, BytesIO(self.payload))
        Item.objects.filter(pk=self.item.pk).update(asset_storage="verified")
        self.remote = self.drive.files[self.location.provider_file_id]
        self.remote["capabilities"] = {"canDownload": True}

    def reconcile(self):
        self.location.refresh_from_db()
        return reconcile_location(
            self.location, client=self.drive, account=self.account
        )

    def assert_api_status(self, summary, location_status):
        self.client.force_login(self.owner)
        response = self.client.get(f"/api/v1/items/{self.item.pk}")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["asset_storage"], summary)
        self.assertEqual(response.json()["assets"][0]["status"], location_status)

    def test_metadata_permission_denied_then_restored_keeps_original_catalogue(self):
        saved_at = self.item.saved_at
        received_at = self.event.server_received_at
        verified_at = self.location.verified_at
        self.remote.update(version="2", capabilities={"canDownload": False})
        result = probe_location(self.location, client=self.drive, account=self.account)
        self.assertEqual(result.detail, "drive_read_forbidden")
        self.assertIn("capabilities(canDownload)", RECONCILE_FIELDS)
        self.location.refresh_from_db()
        self.assertEqual(self.location.status, StorageLocation.Status.VERIFIED)

        result = self.reconcile()
        self.assertTrue(result.applied)
        self.location.refresh_from_db()
        self.assertEqual(self.location.status, StorageLocation.Status.INACCESSIBLE)
        self.assertEqual(self.location.provider_revision, "1")
        self.assertEqual(self.location.verified_at, verified_at)
        self.assert_api_status("failed", "inaccessible")
        self.remote.update(capabilities={"canDownload": True})
        self.assertEqual(self.reconcile().outcome, "verified")
        self.assert_api_status("verified", "verified")
        self.item.refresh_from_db()
        self.event.refresh_from_db()
        self.assignment.refresh_from_db()
        self.asset.refresh_from_db()
        self.assertEqual(self.item.saved_at, saved_at)
        self.assertEqual(self.event.server_received_at, received_at)
        self.assertEqual(self.event.raw_text, "Original receipt")
        self.assertEqual(self.item.note, "Authored note")
        self.assertTrue(self.assignment.user_pinned)
        self.assertEqual(self.assignment.topic_id, self.topic.pk)
        self.assertEqual(self.asset.content_version, 1)
        self.assertEqual(self.drive.uploads, 1)
        self.assertEqual(self.asset.locations.count(), 1)

    def test_permission_denial_with_local_stage_cannot_clean_or_reupload(self):
        path = staging_path(self.asset.pk)
        path.write_bytes(self.payload)
        self.remote["capabilities"] = {"canDownload": False}
        self.reconcile()
        with patch("storage.upload_job.storage_for_owner", return_value=self.storage):
            with self.assertRaisesRegex(JobFailure, "drive_read_forbidden"):
                upload_asset(self.job)
        self.assertEqual(path.read_bytes(), self.payload)
        self.assertEqual(self.drive.uploads, 1)
        self.assert_api_status("failed", "inaccessible")
        self.remote["capabilities"] = {"canDownload": True}
        with (
            patch("storage.upload_job.storage_for_owner", return_value=self.storage),
            patch("storage.upload_job.extract_from_staging"),
            patch("storage.upload_job.thumbnail_from_staging"),
            patch("processing.transcript_job.enqueue_transcript"),
            patch("processing.gemini_ocr_job.enqueue_image_ocr"),
        ):
            upload_asset(self.job)
        self.assertFalse(path.exists())
        self.assertEqual(self.drive.uploads, 1)
        self.assert_api_status("verified", "verified")

    def test_previously_verified_404_never_becomes_new_upload(self):
        # Simulate revocation via 404 (provider may conceal existence).
        with patch.object(
            self.drive, "get_file", side_effect=DriveError("drive_not_found", status=404)
        ):
            self.assertEqual(self.reconcile().outcome, "inaccessible")
            with self.assertRaisesRegex(DriveError, "drive_not_found"):
                self.storage.save(self.asset, BytesIO(self.payload))
        self.assertEqual(self.drive.reservations, 1)
        self.assertEqual(self.drive.uploads, 1)
        self.assert_api_status("failed", "inaccessible")
        self.assertEqual(self.reconcile().outcome, "verified")
        self.assert_api_status("verified", "verified")

    def test_upload_observes_download_denial_before_reconciliation(self):
        path = staging_path(self.asset.pk)
        path.write_bytes(self.payload)
        self.remote.update(version="2", capabilities={"canDownload": False})
        with patch("storage.upload_job.storage_for_owner", return_value=self.storage):
            with self.assertRaisesRegex(JobFailure, "drive_read_forbidden"):
                upload_asset(self.job)
        self.assert_api_status("failed", "inaccessible")
        self.location.refresh_from_db()
        self.assertEqual(self.location.provider_revision, "1")
        self.assertEqual(path.read_bytes(), self.payload)
        self.assertEqual(self.drive.uploads, 1)
        self.remote["capabilities"]["canDownload"] = True
        self.assertEqual(self.reconcile().outcome, "verified")
        self.assert_api_status("verified", "verified")

    def test_slow_denial_cannot_override_a_newer_drive_observation(self):
        path = staging_path(self.asset.pk)
        path.write_bytes(self.payload)

        def stale_denial(*args):
            StorageLocation.objects.filter(pk=self.location.pk).update(provider_revision="3")
            return {**self.remote, "version": "2", "capabilities": {"canDownload": False}}

        with (
            patch.object(self.drive, "get_file", side_effect=stale_denial),
            patch("storage.upload_job.storage_for_owner", return_value=self.storage),
        ):
            with self.assertRaisesRegex(JobFailure, "storage_verification_superseded"):
                upload_asset(self.job)
        self.assert_api_status("verified", "verified")
        self.assertEqual(path.read_bytes(), self.payload)
        self.assertEqual(self.drive.uploads, 1)

    def test_revoke_while_worker_processes_verified_staging_preserves_bytes(self):
        path = staging_path(self.asset.pk)
        path.write_bytes(self.payload)

        def revoke(*args):
            self.remote["capabilities"]["canDownload"] = False
            self.assertEqual(self.reconcile().outcome, "inaccessible")

        with (
            patch("storage.upload_job.storage_for_owner", return_value=self.storage),
            patch("storage.upload_job.extract_from_staging"),
            patch("processing.transcript_job.enqueue_transcript"),
            patch("processing.gemini_ocr_job.enqueue_image_ocr"),
            patch("storage.upload_job.thumbnail_from_staging", side_effect=revoke),
        ):
            with self.assertRaisesRegex(JobFailure, "storage_verification_superseded"):
                upload_asset(self.job)
        self.assert_api_status("failed", "inaccessible")
        self.assertEqual(path.read_bytes(), self.payload)
        self.assertEqual(self.drive.uploads, 1)

    def test_retryable_provider_failure_is_not_permission_loss(self):
        with patch.object(
            self.drive, "get_file",
            side_effect=DriveError("drive_rate_limited", status=403, retryable=True),
        ):
            with self.assertRaisesRegex(DriveError, "drive_rate_limited"):
                self.reconcile()
        self.assert_api_status("verified", "verified")

    def test_old_worker_without_staging_cannot_restore_stale_verified_summary(self):
        self.assertFalse(staging_path(self.asset.pk).exists())

        def revoke_during_processing(*args):
            self.remote["capabilities"] = {"canDownload": False}
            self.reconcile()

        with (
            patch("storage.upload_job.storage_for_owner") as lookup,
            patch("processing.transcript_job.enqueue_transcript"),
            patch("processing.gemini_ocr_job.enqueue_image_ocr"),
            patch("storage.upload_job.thumbnail_from_staging", side_effect=revoke_during_processing),
        ):
            with self.assertRaisesRegex(JobFailure, "storage_verification_superseded"):
                upload_asset(self.job)
            lookup.assert_not_called()
        self.assert_api_status("failed", "inaccessible")
        self.assertEqual(self.drive.uploads, 1)

    def test_multiple_assets_cannot_hide_an_inaccessible_mapping(self):
        another = Asset.objects.create(
            item=self.item, original_filename="second.bin", mime=self.asset.mime,
            size=self.asset.size, sha256=self.asset.sha256,
        )
        second = self.storage.save(another, BytesIO(self.payload))
        self.drive.files[second.provider_file_id]["capabilities"] = {"canDownload": False}
        reconcile_location(second, client=self.drive, account=self.account)
        self.assertEqual(self.reconcile().outcome, "verified")
        self.item.refresh_from_db()
        self.assertEqual(self.item.asset_storage, "failed")
        self.assertEqual(self.item.assets.count(), 2)
