from hashlib import md5, sha256
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, HTTPServer
from tempfile import TemporaryDirectory
from threading import Thread
from types import SimpleNamespace
from unittest.mock import Mock, patch
from uuid import UUID

import requests
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db.models.functions import Now
from django.test import TestCase, override_settings

from jobs.handlers import JobFailure
from jobs.models import Job
from jobs.repository import JobRepository
from jobs.worker import Worker

from .drive import DriveClient, DriveError
from .models import Asset, StorageLocation
from .service import DriveStorage
from .upload_job import UPLOAD_KIND, staging_path, upload_asset
from .uploads import accept_upload


MAX_RANGE = 4 * 1024 * 1024
PAYLOAD = bytes(range(256)) * (MAX_RANGE // 256) + b"original ending"


class OutageDrive:
    def __init__(self, id_prefix, check_staging, *, outage=None, checksums=("sha256", "md5")):
        self.id_prefix = id_prefix
        self.check_staging = check_staging
        self.outage = outage
        self.checksums = checksums
        self.metadata = {}
        self.bodies = {}
        self.reserved_ids = []
        self.upload_ids = []
        self.events = []
        self.corrupt_last_byte = False
        self.change_head_after_download = False

    def _disconnect(self, phase):
        if self.outage == phase:
            self.outage = None
            raise DriveError("drive_unavailable", retryable=True)

    def reserve_file_id(self):
        self.check_staging()
        file_id = f"{self.id_prefix}-{len(self.reserved_ids) + 1}"
        self.reserved_ids.append(file_id)
        return file_id

    def get_file(self, file_id, fields):
        self.check_staging()
        previous = self.events[-1][0] if self.events else None
        self.events.append(("metadata", file_id))
        if file_id not in self.metadata:
            self._disconnect("before_upload")
            raise DriveError("drive_not_found", status=HTTPStatus.NOT_FOUND)
        if previous == "upload":
            self._disconnect("after_upload")
        if previous == "range":
            self._disconnect("after_download")
        return self.metadata[file_id].copy()

    def upload_blob(self, stream, mime, metadata, *, resumable):
        self.check_staging()
        file_id = metadata["id"]
        self.upload_ids.append(file_id)
        self.events.append(("upload", file_id))
        if file_id in self.metadata:
            raise DriveError("drive_conflict", status=HTTPStatus.CONFLICT)
        first_chunk = stream.read(1_024)
        self._disconnect("during_upload")
        body = first_chunk + stream.read()
        remote = {
            "id": file_id,
            "size": str(len(body)),
            "mimeType": mime,
            "appProperties": metadata["appProperties"],
            "version": "1",
            "headRevisionId": "head-1",
        }
        if "sha256" in self.checksums:
            remote["sha256Checksum"] = sha256(body).hexdigest()
        if "md5" in self.checksums:
            remote["md5Checksum"] = md5(body, usedforsecurity=False).hexdigest()
        self.metadata[file_id] = remote
        self.bodies[file_id] = body
        self._disconnect("upload_response")
        return {"id": file_id}

    def read_blob_range(self, file_id, start, end, size):
        self.check_staging()
        self.events.append(("range", file_id, start, end, size))
        body = self.bodies[file_id]
        if size != len(body) or not (0 <= start <= end < size and end - start < MAX_RANGE):
            raise AssertionError("Drive read must be a valid, bounded range")
        if start > 0:
            self._disconnect("during_download")
        part = body[start : end + 1]
        if end == size - 1:
            if self.change_head_after_download:
                self.metadata[file_id].update(version="2", headRevisionId="head-2")
            if self.corrupt_last_byte:
                part = part[:-1] + bytes([part[-1] ^ 1])
        return part


@override_settings(GEMINI_OCR_ENABLED=False)
class DriveOutageTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = get_user_model().objects.create_user(username="outage-owner")

    def setUp(self):
        stage = self.enterContext(TemporaryDirectory())
        self.enterContext(override_settings(UPLOAD_STAGING_ROOT=stage))
        self.enterContext(patch("storage.upload_job.thumbnail_from_staging"))
        self.enterContext(
            patch("storage.upload_job.extract_from_staging", side_effect=self._before_cleanup)
        )
        self.storage_for_owner = self.enterContext(patch("storage.upload_job.storage_for_owner"))

    def _start_upload(self, *, payload=PAYLOAD, **drive_options):
        self.payload = payload
        self.job, created = accept_upload(
            self.owner,
            SimpleUploadedFile("original.bin", payload, content_type="application/octet-stream"),
        )
        self.assertTrue(created)
        asset_id = UUID(self.job.input_ref["asset_id"])
        self.asset = Asset.objects.get(pk=asset_id)
        self.staged = staging_path(asset_id)
        id_prefix = f"file-{asset_id.hex}"
        self.file_id = f"{id_prefix}-1"
        self.drive = OutageDrive(id_prefix, self._assert_stage_exists, **drive_options)
        self.storage_for_owner.return_value = DriveStorage(
            self.drive, SimpleNamespace(owner_id=self.owner.pk, root_folder_id="root")
        )

    def _assert_stage_exists(self):
        self.assertTrue(self.staged.is_file())
        self.assertFalse(
            self.asset.locations.filter(status=StorageLocation.Status.VERIFIED).exists()
        )

    def _before_cleanup(self, asset, path):
        self.assertEqual(path.read_bytes(), self.payload)
        self.assertEqual(asset.locations.get().status, StorageLocation.Status.VERIFIED)

    def _assert_preserved(self, *, retryable, code=None):
        with self.assertRaises(JobFailure) as failure:
            upload_asset(self.job)
        self.assertEqual(failure.exception.retryable, retryable)
        if code is not None:
            self.assertEqual(failure.exception.code, code)
        self.assertEqual(self.staged.read_bytes(), self.payload)
        location = self.asset.locations.get()
        self.assertEqual(location.status, StorageLocation.Status.PENDING)
        self.assertIsNone(location.verified_at)
        self.assertEqual(location.provider_file_id, self.file_id)
        self.asset.item.refresh_from_db()
        self.assertEqual(self.asset.item.asset_storage, "pending" if retryable else "failed")

    def _assert_saved(self, expected_uploads):
        location = self.asset.locations.get()
        self.assertEqual(location.status, StorageLocation.Status.VERIFIED)
        self.assertIsNotNone(location.verified_at)
        self.assertEqual(location.provider_file_id, self.file_id)
        self.asset.item.refresh_from_db()
        self.assertEqual(self.asset.item.asset_storage, "verified")
        self.assertEqual(self.drive.reserved_ids, [self.file_id])
        self.assertEqual(self.drive.upload_ids, [self.file_id] * expected_uploads)
        self.assertEqual(self.drive.bodies, {self.file_id: self.payload})
        self.assertFalse(self.staged.exists())

    def _assert_full_readback(self, events):
        ranges = [event for event in events if event[0] == "range"]
        self.assertGreater(len(ranges), 1)
        size = len(self.payload)
        next_start = 0
        for _, file_id, start, end, total in ranges:
            self.assertEqual(file_id, self.file_id)
            self.assertEqual(total, size)
            self.assertEqual(start, next_start)
            next_start = end + 1
        self.assertEqual(next_start, size)
        first_range = events.index(ranges[0])
        last_range = events.index(ranges[-1])
        self.assertGreater(first_range, 0)
        self.assertEqual(events[first_range - 1], ("metadata", self.file_id))
        self.assertLess(last_range + 1, len(events))
        self.assertEqual(events[last_range + 1], ("metadata", self.file_id))

    def test_upload_outages_preserve_stage_and_retry_one_id(self):
        for phase, remote_committed, upload_attempts in (
            ("before_upload", False, 1),
            ("during_upload", False, 2),
            ("upload_response", True, 1),
            ("after_upload", True, 1),
        ):
            with self.subTest(phase=phase):
                self._start_upload(payload=b"original file" * 128, outage=phase)
                self._assert_preserved(retryable=True, code="drive_unavailable")
                self.assertEqual(bool(self.drive.bodies), remote_committed)
                upload_asset(self.job)
                self._assert_saved(upload_attempts)

    def test_checksum_readback_outages_retry_existing_remote_file(self):
        for phase in ("during_download", "after_download"):
            with self.subTest(phase=phase):
                self._start_upload(outage=phase, checksums=())
                self._assert_preserved(retryable=True, code="drive_unavailable")
                self.assertEqual(self.drive.bodies, {self.file_id: self.payload})
                failed_events = len(self.drive.events)
                upload_asset(self.job)
                self._assert_full_readback(self.drive.events[failed_events:])
                self._assert_saved(expected_uploads=1)

    def test_worker_recovers_from_interrupted_http_body_without_another_upload(self):
        payload = PAYLOAD[:131072]
        self._start_upload(payload=payload, checksums=())
        ranges = []

        class PartialBody(BaseHTTPRequestHandler):
            def do_GET(self):
                ranges.append(self.headers.get("Range"))
                self.send_response(206)
                self.send_header("Content-Range", f"bytes 0-{len(payload) - 1}/{len(payload)}")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                # Close the first connection halfway through its declared body.
                self.wfile.write(payload[: len(payload) // 2] if len(ranges) == 1 else payload)
                self.close_connection = True

            def log_message(self, *args):
                pass

        server = self.enterContext(HTTPServer(("127.0.0.1", 0), PartialBody))
        thread = Thread(target=server.serve_forever, args=(0.05,), daemon=True)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        session = self.enterContext(requests.Session())
        session.trust_env = False
        wire = DriveClient.__new__(DriveClient)
        wire.api = Mock()
        wire.api.files.return_value.get_media.return_value.uri = "https://www.googleapis.com/test"
        wire.credentials = Mock()
        self.drive.read_blob_range = wire.read_blob_range

        def local_request(url, **kwargs):
            return session.get(f"http://127.0.0.1:{server.server_port}/", **kwargs)

        with patch("storage.drive.requests.get", side_effect=local_request):
            self.assertTrue(Worker({UPLOAD_KIND: upload_asset}).run_once())
            self.job.refresh_from_db()
            self.assertEqual(self.job.state, Job.State.RETRY)
            self.assertEqual(self.job.error_code, "drive_unavailable")
            self.assertEqual(self.staged.read_bytes(), payload)
            self.assertEqual(self.asset.locations.get().status, StorageLocation.Status.PENDING)
            Job.objects.filter(pk=self.job.pk).update(retry_at=Now())
            self.assertTrue(Worker({UPLOAD_KIND: upload_asset}).run_once())
        self.job.refresh_from_db()
        self.assertEqual(self.job.state, Job.State.DONE)
        self.assertEqual(self.job.attempt, 2)
        self.assertEqual(ranges, [f"bytes=0-{len(payload) - 1}"] * 2)
        self._assert_saved(expected_uploads=1)

    def test_upload_reads_every_byte_when_sha256_is_absent(self):
        for checksums in ((), ("md5",)):
            with self.subTest(checksums=checksums):
                self._start_upload(checksums=checksums)
                upload_asset(self.job)
                self._assert_full_readback(self.drive.events)
                self._assert_saved(expected_uploads=1)

    def test_newer_reconciliation_wins_during_final_metadata_read(self):
        self._start_upload(checksums=())
        original = self.drive.get_file

        def read_with_reconciliation(file_id, fields):
            result = original(file_id, fields)
            if self.drive.events[-2][0] == "range":
                self.asset.locations.update(
                    status=StorageLocation.Status.FAILED, provider_revision="2"
                )
            return result

        self.drive.get_file = read_with_reconciliation
        with self.assertRaises(JobFailure) as error:
            upload_asset(self.job)
        self.assertTrue(error.exception.retryable)
        self.assertEqual(self.staged.read_bytes(), self.payload)
        location = self.asset.locations.get()
        self.assertEqual(location.status, StorageLocation.Status.FAILED)
        self.assertEqual(location.provider_revision, "2")
        self.assertIsNone(location.verified_at)
        # A retry may still see a stale revision in the provider response.
        self.drive.get_file = original
        with self.assertRaisesRegex(JobFailure, "storage_readback_changed"):
            upload_asset(self.job)
        self.assertEqual(self.staged.read_bytes(), self.payload)
        self.assertEqual(self.drive.upload_ids, [self.file_id])

    def test_reconciliation_during_processing_preserves_local_copy(self):
        self._start_upload(payload=b"original")

        def change_location(asset, path):
            asset.locations.update(status=StorageLocation.Status.FAILED, provider_revision="2")

        with patch("storage.upload_job.thumbnail_from_staging", side_effect=change_location):
            with self.assertRaises(JobFailure):
                upload_asset(self.job)
        self.assertEqual(self.staged.read_bytes(), self.payload)
        self.assertEqual(self.asset.locations.get().provider_revision, "2")
        self.asset.item.refresh_from_db()
        self.assertNotEqual(self.asset.item.asset_storage, "verified")

    def test_worker_that_loses_lease_during_readback_cannot_clean_staging(self):
        self._start_upload(checksums=())
        original = self.drive.read_blob_range
        job = JobRepository.claim([UPLOAD_KIND])

        def expire_during_read(*args):
            data = original(*args)
            Job.objects.filter(pk=job.pk).update(lease_until=Now())
            return data

        with patch.object(self.drive, "read_blob_range", side_effect=expire_during_read):
            with self.assertRaises(JobFailure):
                upload_asset(job)
        self.assertEqual(self.staged.read_bytes(), self.payload)
        self.assertEqual(self.asset.locations.get().status, StorageLocation.Status.PENDING)
        self.assertTrue(Worker({UPLOAD_KIND: upload_asset}).run_once())
        self._assert_saved(expected_uploads=1)

    def test_late_worker_cannot_delete_staging_after_claim_was_reassigned(self):
        self._start_upload(payload=b"keep until new worker rechecks")
        first = JobRepository.claim([UPLOAD_KIND])
        claims = []

        def reassign(asset, path):
            Job.objects.filter(pk=first.pk).update(lease_until=Now())
            claims.append(JobRepository.claim([UPLOAD_KIND]))

        with patch("storage.upload_job.thumbnail_from_staging", side_effect=reassign):
            with self.assertRaisesRegex(JobFailure, "upload_lease_lost"):
                upload_asset(first)
        self.assertEqual(self.staged.read_bytes(), self.payload)
        self.assertNotEqual(first.lease_token, claims[0].lease_token)
        self.drive.check_staging = lambda: self.assertTrue(self.staged.is_file())
        upload_asset(claims[0])
        self.assertTrue(JobRepository.complete(claims[0]))
        self._assert_saved(expected_uploads=1)

    def test_same_size_corrupt_readback_cannot_verify_or_clean_staging(self):
        self._start_upload(checksums=())
        self.drive.corrupt_last_byte = True
        self._assert_preserved(retryable=False, code="storage_checksum_mismatch")
        self.assertEqual(self.drive.upload_ids, [self.file_id])

    def test_head_change_during_readback_cannot_verify_or_clean_staging(self):
        self._start_upload(checksums=())
        self.drive.change_head_after_download = True
        with self.assertRaises(JobFailure):
            upload_asset(self.job)
        self._assert_stage_exists()
        self.assertEqual(self.staged.read_bytes(), self.payload)
        self.assertIsNone(self.asset.locations.get().verified_at)
        self._assert_full_readback(self.drive.events)

    def test_resuming_after_legacy_verification_rechecks_before_cleanup(self):
        self._start_upload(payload=b"file kept after a restart")
        storage = self.storage_for_owner.return_value
        with self.staged.open("rb") as stream:
            storage.save(self.asset, stream)
        self.drive.check_staging = lambda: self.assertTrue(self.staged.is_file())
        self.drive.metadata[self.file_id].pop("sha256Checksum")
        self.drive.metadata[self.file_id].pop("md5Checksum")
        self.drive.corrupt_last_byte = True
        with self.assertRaisesRegex(JobFailure, "storage_checksum_mismatch"):
            upload_asset(self.job)
        self.assertEqual(self.asset.locations.get().status, StorageLocation.Status.FAILED)
        self.assertEqual(self.staged.read_bytes(), self.payload)
        self.assertEqual(self.drive.upload_ids, [self.file_id])
