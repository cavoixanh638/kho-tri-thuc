"""Exercise real upload + history routers together, with no external services."""
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
from types import SimpleNamespace
from unittest.mock import patch
from uuid import UUID

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connections
from django.test import Client, TransactionTestCase, override_settings
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from catalog.models import Item
from jobs.models import Job
from jobs.worker import Worker
from storage import uploads
from storage.models import Asset
from storage.service import DriveStorage
from storage.test_drive_storage import FakeDrive
from storage.upload_job import UPLOAD_KIND, staging_path, upload_asset

from .models import CaptureEvent

DATA = "Ghi chú gửi từ máy thử".encode()
NAME = "Tài liệu thử nghiệm.txt"


@override_settings(GEMINI_OCR_ENABLED=False)
class FileCaptureApiTests(TransactionTestCase):
    def setUp(self):
        self.owner = get_user_model().objects.create_user(username="qa-file-owner")
        self.client.force_login(self.owner)
        self.stage = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.enterContext(override_settings(UPLOAD_STAGING_ROOT=str(self.stage)))

    def upload(self, key="same-key", *, client=None, name=NAME):
        response = (client or self.client).post(
            "/api/v1/uploads",
            {"file": SimpleUploadedFile(name, DATA, content_type="text/plain"),
             "note": "Giữ nguyên chú thích"},
            HTTP_IDEMPOTENCY_KEY=key,
        )
        self.assertIn(response.status_code, (200, 201), response.content)
        return response

    def history(self, client=None, **params):
        response = (client or self.client).get("/api/v1/captures", params)
        self.assertEqual(response.status_code, 200)
        return response.json()["results"]

    def test_receipt_and_history_match_before_any_worker_runs(self):
        response = self.upload(name="C:\\fakepath\\" + NAME)
        self.assertEqual(response.status_code, 201)
        receipt = response.json()
        self.assertEqual(receipt["state"], "queued")
        item = Item.objects.get(pk=receipt["item_id"])
        self.assertEqual(item.note, "Giữ nguyên chú thích")
        event = CaptureEvent.objects.get(pk=receipt["capture_id"])
        self.assertEqual(event.server_received_at, item.saved_at)
        # Both HTTP endpoints use Django's millisecond JSON precision.
        self.assertEqual(
            parse_datetime(receipt["received_at"]).isoformat(timespec="milliseconds"),
            item.saved_at.isoformat(timespec="milliseconds"),
        )
        row, = self.history()
        self.assertEqual(row["capture_id"], receipt["capture_id"])
        self.assertEqual(row["item_id"], str(item.pk))
        self.assertEqual(row["received_at"], receipt["received_at"])
        self.assertEqual(row["source_channel"], "upload")
        self.assertEqual((row["raw_kind"], row["raw_text"], row["original_url"]), ("file", NAME, ""))
        self.assertNotIn("idempotency_key", row)
        self.assertNotIn("fakepath", str(row))
        self.assertEqual(self.client.get(f"/api/v1/items/{item.pk}/captures").json()["results"], [row])
        self.assertEqual(self.client.get(f"/api/v1/items/{item.pk}").json()["title"], NAME)
        self.assertEqual(self.upload(name="other.txt").json(), receipt)
        self.assertEqual(self.history(), [row])

    def test_duplicate_names_new_keys_and_vietnam_midnight(self):
        for minute, key in [(59, "before"), (0, "after")]:
            instant = datetime(2026, 12, 13, 16 if minute else 17, minute, tzinfo=UTC)
            with patch.object(uploads, "timezone") as clock:
                clock.now.return_value = instant
                self.upload(key)
        rows = self.history()
        self.assertEqual(len(rows), 2)
        self.assertNotEqual(rows[0]["capture_id"], rows[1]["capture_id"])
        self.assertNotEqual(rows[0]["item_id"], rows[1]["item_id"])
        for day, expected in ((13, rows[1]), (14, rows[0])):
            self.assertEqual(self.history(
                received_from=f"2026-12-{day}T00:00:00+07:00",
                received_before=f"2026-12-{day + 1}T00:00:00+07:00",
            ), [expected])

    def test_text_link_and_file_keys_are_scoped_to_their_channel_and_owner(self):
        received = self.upload().json()
        for kind, payload, key in [
            ("text", {"text": "Cùng mã gửi với tệp"}, "same-key"),
            ("link", {"url": "https://example.test/info"}, "new-key"),
        ]:
            response = self.client.post(
                "/api/v1/captures", {"kind": kind, **payload},
                content_type="application/json", HTTP_IDEMPOTENCY_KEY=key,
            )
            self.assertEqual(response.status_code, 201, response.content)
        self.assertCountEqual([row["raw_kind"] for row in self.history()], ["file", "text", "link"])
        invalid = self.client.post(
            "/api/v1/captures", {"kind": "file", "text": "no asset"},
            content_type="application/json",
        )
        self.assertEqual(invalid.status_code, 422)
        other = Client()
        other.force_login(get_user_model().objects.create_user(username="qa-other"))
        self.assertEqual(self.history(other), [])
        self.assertEqual(other.get(f"/api/v1/items/{received['item_id']}/captures").status_code, 404)
        another = self.upload(client=other).json()
        self.assertNotEqual(another["capture_id"], received["capture_id"])
        self.assertEqual(len(self.history(other)), 1)

    def test_concurrent_replay_creates_one_receipt_one_stage_one_event(self):
        gate = Barrier(2, timeout=15)
        stage = uploads._stage

        def wait_for_both(*args):
            value = stage(*args)
            gate.wait()
            return value

        def post(_):
            try:
                client = Client()
                client.force_login(self.owner)
                response = self.upload(client=client)
                return response.status_code, response.json()
            finally:
                connections.close_all()

        with patch.object(uploads, "_stage", side_effect=wait_for_both):
            with ThreadPoolExecutor(max_workers=2) as executor:
                first, second = sorted(executor.map(post, range(2)))
        self.assertEqual((first[0], second[0]), (200, 201))
        self.assertEqual(first[1], second[1])
        self.assertEqual([r["capture_id"] for r in self.history()], [first[1]["capture_id"]])
        self.assertEqual((Item.objects.count(), Asset.objects.count(), Job.objects.count()), (1, 1, 1))
        self.assertEqual(len(list(self.stage.iterdir())), 1)

    def test_enqueue_failure_rolls_back_all_catalog_rows(self):
        with patch.object(uploads.JobRepository, "enqueue", side_effect=RuntimeError("job failed")):
            with self.assertRaisesRegex(RuntimeError, "job failed"):
                self.upload()
        for model in (Item, Asset, CaptureEvent, Job):
            self.assertFalse(model.objects.exists())
        self.assertEqual(self.upload().status_code, 201)
        self.assertEqual(len(self.history()), 1)

    def test_drive_retry_after_remote_commit_keeps_the_same_immutable_receipt(self):
        receipt = self.upload().json()
        rows = self.history()
        job = Job.objects.get(kind=UPLOAD_KIND)
        path = staging_path(UUID(receipt["asset_id"]))
        drive = FakeDrive()
        drive.lose_upload_response = True
        storage = DriveStorage(drive, SimpleNamespace(owner_id=self.owner.pk, root_folder_id="qa"))
        worker = Worker({UPLOAD_KIND: upload_asset})
        with patch("storage.upload_job.storage_for_owner", return_value=storage):
            self.assertTrue(worker.run_once())
            job.refresh_from_db()
            self.assertEqual(job.state, Job.State.RETRY)
            self.assertEqual(path.read_bytes(), DATA)
            self.assertEqual(self.history(), rows)
            Job.objects.filter(pk=job.pk).update(retry_at=timezone.now())
            self.assertTrue(worker.run_once())
        job.refresh_from_db()
        self.assertEqual(job.state, Job.State.DONE)
        self.assertFalse(path.exists())
        self.assertEqual((drive.uploads, drive.reservations), (1, 1))
        replay = self.upload().json()
        for field in ("capture_id", "item_id", "asset_id", "received_at"):
            self.assertEqual(replay[field], receipt[field])
        self.assertEqual(self.history(), rows)

    def test_legacy_replay_does_not_invent_a_past_event(self):
        item = Item.objects.create(owner=self.owner, kind=Item.Kind.FILE, title=NAME)
        asset = Asset.objects.create(item=item, original_filename=NAME)
        digest = sha256(f"{self.owner.pk}:same-key".encode()).hexdigest()
        Job.objects.create(
            kind=UPLOAD_KIND, item=item, idempotency_key=f"request:{digest}",
            input_ref={"asset_id": str(asset.pk)},
        )
        replay = self.upload()
        self.assertEqual(replay.status_code, 200)
        self.assertEqual(replay.json(), {
            "item_id": str(item.pk), "asset_id": str(asset.pk), "state": "queued",
        })
        self.assertEqual(self.history(), [])
        self.assertFalse(list(self.stage.iterdir()))
