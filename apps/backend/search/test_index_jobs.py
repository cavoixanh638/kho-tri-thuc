import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from unittest.mock import Mock, patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.db import transaction
from django.test import TransactionTestCase, override_settings
from django.utils import timezone

from catalog.models import Item
from jobs.handlers import DEEP_SEARCH_HANDLERS, HANDLERS
from jobs.models import Job
from jobs.repository import MAX_ATTEMPTS, JobRepository
from jobs.worker import Worker
from processing.document_job import extract_from_staging
from processing.models import DerivedContent
from storage.models import Asset
from storage.reconcile import _mark_derived_stale

from .deep_assets import model_files
from .index_jobs import DEEP_INDEX_KIND


class DeepIndexQueueTests(TransactionTestCase):
    def setUp(self):
        self.owner = get_user_model().objects.create_user(username="deep-index-owner")
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        models = self.root / "model"
        models.mkdir()
        self.model_files = model_files(models, None, None)
        for path in self.model_files:
            path.touch()
        self.enterContext(override_settings(
            SEARCH_DEEP_INDEX_ENABLED=True,
            SEARCH_BGE_MODEL_DIR=str(models),
            SEARCH_DEEP_MODEL_DIR=str(models),
            SEARCH_DEEP_CACHE_DIR=str(self.root / "cache"),
        ))
        self.prepare_item = self.enterContext(patch("search.deep_parts.prepare_item_index", return_value=True))
        self.jobs = Job.objects.filter(kind=DEEP_INDEX_KIND)
        self.worker = Worker(DEEP_SEARCH_HANDLERS)

    def make_item(self, **fields):
        return Item.objects.create(owner=self.owner, kind=Item.Kind.TEXT, **fields)

    def test_capture_commits_without_inference_and_default_worker_skips_index(self):
        self.client.force_login(self.owner)
        body = json.dumps({"kind": "text", "text": "Một ghi chú tiếng Việt"})
        first = self.client.post(
            "/api/v1/captures", body, content_type="application/json", headers={"Idempotency-Key": "capture"},
        )
        retry = self.client.post(
            "/api/v1/captures", body, content_type="application/json", headers={"Idempotency-Key": "capture"},
        )
        self.assertEqual(first.status_code, 201)
        self.assertEqual(retry.status_code, 200)
        self.assertEqual(retry.json(), first.json())
        job = self.jobs.get()
        self.assertEqual(str(job.item_id), first.json()["item_id"])
        self.assertNotIn(DEEP_INDEX_KIND, HANDLERS)
        with patch.dict(HANDLERS, {"organize": Mock()}):
            self.assertTrue(Worker(HANDLERS).run_once())
            self.assertFalse(Worker(HANDLERS).run_once())
        self.prepare_item.assert_not_called()
        self.assertTrue(self.worker.run_once())
        self.prepare_item.assert_called_once_with(job.item_id, require_disk=True)
        job.refresh_from_db()
        self.assertEqual(job.state, Job.State.DONE)

    def test_disabled_lane_waits_for_shutdown_without_claiming_existing_jobs(self):
        self.make_item(note="Chờ chạy")
        for switch in ({"SEARCH_DEEP_INDEX_ENABLED": False}, {"SEARCH_BGE_MODEL_DIR": ""},
                       {"SEARCH_DEEP_MODEL_DIR": ""}, {"SEARCH_DEEP_CACHE_DIR": ""}):
            with (
                self.subTest(switch=switch),
                override_settings(**switch),
                patch("jobs.management.commands.run_worker.Event") as event,
                patch.object(Worker, "run_once") as run_once,
            ):
                self.make_item(note="Vẫn lưu được")
                call_command("run_worker", queue="deep-search")
                event.return_value.wait.assert_called_once_with()
                run_once.assert_not_called()
        self.assertEqual(self.jobs.get().state, Job.State.QUEUED)

    def test_schedule_uses_committed_latest_inputs_and_discards_rollback(self):
        with transaction.atomic():
            self.make_item(note="Bản bị rollback")
            self.assertFalse(self.jobs.exists())
            transaction.set_rollback(True)
        self.assertFalse(self.jobs.exists())
        with transaction.atomic():
            item = self.make_item(note="Bản trước")
            item.note = "Bản mới"
            item.save(update_fields=["note"])
            part = DerivedContent.objects.create(
                item=item, kind="web_text", processor="fixture", processor_version="1",
                input_hash="a", text="Chứng cứ ban đầu",
            )
            part.text = "Chứng cứ cập nhật"
            part.save(update_fields=["text"])
            self.assertFalse(self.jobs.exists())
        self.assertEqual(self.jobs.count(), 1)

        def prepare(item_id, *, require_disk):
            self.assertEqual(Item.objects.get(pk=item_id).note, "Bản mới")
            self.assertEqual(DerivedContent.objects.get(item_id=item_id).text, "Chứng cứ cập nhật")
            return require_disk

        self.prepare_item.side_effect = prepare
        self.assertTrue(self.worker.run_once())
        self.prepare_item.assert_called_once_with(item.pk, require_disk=True)
        self.assertEqual(self.jobs.get().state, Job.State.DONE)
        self.assertFalse(self.worker.run_once())
        item.favorite = True
        item.save(update_fields=["favorite"])
        self.assertFalse(self.worker.run_once())

    def test_edits_during_indexing_keep_one_job_with_a_followup(self):
        item = self.make_item(note="Bản trước")
        job = self.jobs.get()

        def change_during_prepare(item_id, *, require_disk):
            self.assertEqual(item_id, item.pk)
            item.note = "Bản mới"
            item.save(update_fields=["note"])
            self.assertIsNone(JobRepository.claim(DEEP_SEARCH_HANDLERS.keys()))
            return require_disk

        self.prepare_item.side_effect = change_during_prepare
        self.assertTrue(self.worker.run_once())
        job.refresh_from_db()
        self.assertEqual(job.state, Job.State.QUEUED)
        self.assertEqual(job.attempt, 0)
        self.prepare_item.side_effect = None
        self.assertTrue(self.worker.run_once())
        self.assertFalse(self.worker.run_once())
        job.refresh_from_db()
        self.assertEqual(job.state, Job.State.DONE)
        self.assertEqual(job.item.note, "Bản mới")
        self.assertEqual(self.jobs.count(), 1)
        self.assertEqual(self.prepare_item.call_count, 2)

    def test_expired_final_attempt_does_not_discard_a_new_edit(self):
        item = self.make_item(note="Bản trước")
        self.jobs.update(attempt=MAX_ATTEMPTS - 1)
        old_claim = JobRepository.claim(DEEP_SEARCH_HANDLERS.keys())
        self.assertEqual(old_claim.attempt, MAX_ATTEMPTS)
        item.note = "Bản cần chạy lại"
        item.save(update_fields=["note"])
        self.jobs.update(lease_until=timezone.now())
        self.assertFalse(JobRepository.complete(old_claim))
        self.assertTrue(self.worker.run_once())
        job = self.jobs.get()
        self.assertEqual(job.state, Job.State.DONE)
        self.assertEqual(job.attempt, 1)

    def test_heartbeat_renews_large_item_job_in_background(self):
        self.make_item(note="Tài liệu dài")
        renewed = Event()
        renew = JobRepository.renew

        def renew_and_signal(job):
            extended = renew(job)
            if extended:
                renewed.set()
            return extended

        def await_renewal(item_id, *, require_disk):
            return renewed.wait(timeout=5) and require_disk

        self.prepare_item.side_effect = await_renewal
        with (
            patch("search.index_jobs._LEASE_RENEW_SECONDS", 0.01),
            patch.object(JobRepository, "renew", side_effect=renew_and_signal),
        ):
            self.assertTrue(self.worker.run_once())
        self.assertTrue(renewed.is_set())
        self.assertEqual(self.jobs.get().state, Job.State.DONE)

    def test_missing_model_skips_new_jobs_and_existing_jobs_stop_retrying(self):
        item = self.make_item(note="Đã xếp lịch")
        job = self.jobs.get()
        self.model_files[0].unlink()
        self.make_item(note="Vẫn có thể lưu khi thiếu mô hình")
        self.assertEqual(self.jobs.count(), 1)
        self.prepare_item.return_value = False
        for _ in range(MAX_ATTEMPTS):
            self.assertTrue(self.worker.run_once())
            self.jobs.update(retry_at=timezone.now())
        self.assertFalse(self.worker.run_once())
        job.refresh_from_db()
        self.assertEqual(job.state, Job.State.FAILED)
        self.assertEqual(job.error_code, "deep_index_unavailable")
        self.model_files[0].touch()
        item.note = "Đã có lại mô hình"
        item.save(update_fields=["note"])
        self.prepare_item.return_value = True
        self.assertTrue(self.worker.run_once())
        job.refresh_from_db()
        self.assertEqual(job.state, Job.State.DONE)
        self.assertEqual(job.attempt, 1)

    def test_bulk_file_extract_and_stale_rows_schedule_latest_versions(self):
        item = self.make_item()
        self.assertTrue(self.worker.run_once())
        job = self.jobs.get()
        asset = Asset.objects.create(item=item, mime="text/plain", original_filename="note.txt")
        source = self.root / asset.original_filename
        source.write_text("Nội dung tài liệu thử", encoding="utf-8")
        extract_from_staging(asset, source)
        job.refresh_from_db()
        self.assertEqual(job.state, Job.State.QUEUED)
        self.assertTrue(DerivedContent.objects.filter(item=item, status="active").exists())
        self.assertTrue(self.worker.run_once())
        # A downloaded original with new bytes invalidates the earlier extraction.
        with transaction.atomic():
            _mark_derived_stale(asset)
            self.assertEqual(self.jobs.get().state, Job.State.DONE)
        self.assertFalse(DerivedContent.objects.filter(item=item, status="active").exists())
        self.assertEqual(self.jobs.get().state, Job.State.QUEUED)
        self.assertTrue(self.worker.run_once())
        self.assertFalse(self.worker.run_once())

    def test_part_delete_soft_delete_restore_and_hard_delete(self):
        item = self.make_item()
        part = DerivedContent.objects.create(
            item=item, kind="web_text", processor="fixture", processor_version="1",
            input_hash="a", text="Xóa nội dung",
        )
        self.assertTrue(self.worker.run_once())
        part.delete()
        self.assertTrue(self.worker.run_once())
        item.deleted_at = timezone.now()
        item.save(update_fields=["deleted_at"])
        self.assertTrue(self.worker.run_once())
        item.deleted_at = None
        item.save(update_fields=["deleted_at"])
        self.assertTrue(self.worker.run_once())
        DerivedContent.objects.create(
            item=item, kind="web_text", processor="fixture", processor_version="1",
            input_hash="a", text="Xóa cùng mục",
        )
        item.delete()
        self.assertFalse(self.jobs.exists())
        self.assertFalse(self.worker.run_once())
