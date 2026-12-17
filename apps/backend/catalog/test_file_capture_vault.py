"""G01: portable Vault history for synthetic uploads."""

import io
import json
import zipfile
from tempfile import TemporaryDirectory

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TransactionTestCase, override_settings

from ingestion.models import CaptureEvent
from storage.models import Asset
from storage.uploads import accept_upload

from .models import Item
from .vault import MANIFEST, VaultError, apply_import, export_vault, parse_vault, preview_import


class FileCaptureVaultTests(TransactionTestCase):
    filename = "Tài liệu mẫu.txt"
    caption = "Chú thích mẫu\nDòng thứ hai"

    def setUp(self):
        self.owner = get_user_model().objects.create_user(username="vault-upload-owner")

    def upload_sample(self):
        with TemporaryDirectory() as staging, override_settings(UPLOAD_STAGING_ROOT=staging):
            job, created = accept_upload(
                self.owner,
                SimpleUploadedFile(self.filename, b"sample contents", content_type="text/plain"),
                request_key="vault-upload-sample",
                note=self.caption,
            )
        self.assertTrue(created)
        return CaptureEvent.objects.get(owner=self.owner, item_id=job.item_id)

    def read_manifest(self, archive):
        with zipfile.ZipFile(io.BytesIO(archive)) as reader:
            return json.loads(reader.read(MANIFEST))

    def replace_manifest(self, archive, manifest):
        output = io.BytesIO()
        with zipfile.ZipFile(io.BytesIO(archive)) as reader, zipfile.ZipFile(output, "w") as writer:
            for entry in reader.infolist():
                if entry.filename == MANIFEST:
                    content = json.dumps(manifest).encode("utf-8")
                else:
                    content = reader.read(entry)
                writer.writestr(entry.filename, content)
        return output.getvalue()

    def test_upload_history_survives_vault_roundtrip_and_repeated_import(self):
        original = self.upload_sample()
        capture_id = original.pk
        asset = Asset.objects.get(item_id=original.item_id)
        archive = export_vault(self.owner)
        manifest = self.read_manifest(archive)
        self.assertEqual(len(manifest["events"]), 1)
        self.assertNotIn("idempotency_key", manifest["events"][0])

        original.delete()
        Item.objects.filter(pk=asset.item_id).delete()

        preview = preview_import(self.owner, archive)
        self.assertEqual(preview["counts"]["new"], 1)
        result = apply_import(self.owner, archive, preview["receipt"], ["*"])
        self.assertEqual(
            (result["created"], result["events_created"], result["assets_created"]), (1, 1, 1)
        )
        self.assertEqual(result["media_verified"], 0)
        for _ in range(2):
            replay = apply_import(self.owner, archive, preview["receipt"], ["*"])
            self.assertEqual((replay["state"], replay["events_created"]), ("unchanged", 0))

        restored = CaptureEvent.objects.get(owner=self.owner)
        self.assertEqual(restored.item_id, asset.item_id)
        self.assertEqual(restored.server_received_at, original.server_received_at)
        self.assertEqual(restored.server_received_at, restored.item.saved_at)
        self.assertEqual(restored.source_channel, "upload")
        self.assertEqual(restored.raw_kind, "file")
        self.assertEqual(restored.raw_text, self.filename)
        self.assertEqual(restored.original_url, "")
        self.assertIsNone(restored.idempotency_key)
        self.assertEqual(restored.pk, capture_id)
        self.assertEqual(restored.item.note, self.caption)
        self.assertEqual(Asset.objects.get(item=restored.item).pk, asset.pk)

    def test_existing_item_conflicts_with_missing_or_inconsistent_file_history(self):
        event = self.upload_sample()
        archive = export_vault(self.owner)

        for field, value in (("raw_text", "other.txt"), ("raw_kind", "text")):
            with self.subTest(field=field):
                # Change the untrusted archive, not the immutable database row.
                manifest = self.read_manifest(archive)
                manifest["events"][0][field] = value
                altered = self.replace_manifest(archive, manifest)
                preview = preview_import(self.owner, altered)
                self.assertEqual(preview["counts"]["conflict"], 1)
                with self.assertRaisesRegex(VaultError, "^vault_import_conflict$"):
                    apply_import(self.owner, altered, preview["receipt"], ["*"])
                stored = CaptureEvent.objects.get(pk=event.pk)
                self.assertEqual(getattr(stored, field), getattr(event, field))

        event.delete()
        preview = preview_import(self.owner, archive)
        self.assertEqual(preview["counts"]["conflict"], 1)
        with self.assertRaisesRegex(VaultError, "^vault_import_conflict$"):
            apply_import(self.owner, archive, preview["receipt"], ["*"])
        self.assertFalse(CaptureEvent.objects.filter(item_id=event.item_id).exists())

    def test_new_item_cannot_reuse_another_files_receipt_id(self):
        original = self.upload_sample()
        archive = export_vault(self.owner)
        receipt_id = original.pk
        original.delete()
        Item.objects.filter(pk=original.item_id).delete()
        other = Item.objects.create(owner=self.owner, kind="file", title="other.txt")
        CaptureEvent.objects.create(
            pk=receipt_id, owner=self.owner, item=other, raw_kind="file",
            source_channel="upload", raw_text=other.title,
        )
        preview = preview_import(self.owner, archive)
        self.assertEqual(preview["rows"][0]["reason"], "vault_capture_identity_conflict")
        with self.assertRaisesRegex(VaultError, "^vault_import_conflict$"):
            apply_import(self.owner, archive, preview["receipt"], ["*"])
        self.assertEqual(Item.objects.get().pk, other.pk)
        self.assertEqual(CaptureEvent.objects.get().item_id, other.pk)

    def test_vault_rejects_paths_and_urls_in_file_history(self):
        self.upload_sample()
        archive = export_vault(self.owner)
        for field, invalid in (
            ("raw_text", "../sample.txt"),
            ("raw_text", r"C:\temp\sample.txt"),
            ("raw_text", "C:sample.txt"),
            ("raw_text", "https://example.test/sample.txt"),
            ("original_url", "https://example.test/sample.txt"),
        ):
            with self.subTest(field=field, invalid=invalid):
                manifest = self.read_manifest(archive)
                manifest["events"][0][field] = invalid
                with self.assertRaisesRegex(VaultError, "^invalid_capture_history$"):
                    parse_vault(self.replace_manifest(archive, manifest))

    def test_legacy_vault_keeps_text_and_link_events_without_inventing_file_history(self):
        legacy_file = Item.objects.create(owner=self.owner, kind="file", title="old.txt")
        asset = Asset.objects.create(item=legacy_file, original_filename="old.txt", mime="text/plain")
        text_item = Item.objects.create(owner=self.owner, kind="text", title="Ghi chú cũ")
        link_item = Item.objects.create(owner=self.owner, kind="link", title="Liên kết cũ")
        CaptureEvent.objects.create(
            owner=self.owner, item=text_item, raw_kind="text", raw_text="Ghi chú cũ"
        )
        CaptureEvent.objects.create(
            owner=self.owner, item=link_item, raw_kind="link", original_url="https://example.test/archive"
        )
        archive = export_vault(self.owner)
        manifest = self.read_manifest(archive)
        manifest["schema_version"] = 1
        del manifest["excluded_topics"]
        archive = self.replace_manifest(archive, manifest)

        CaptureEvent.objects.filter(owner=self.owner).delete()
        Item.objects.filter(owner=self.owner).delete()
        preview = preview_import(self.owner, archive)
        result = apply_import(self.owner, archive, preview["receipt"], ["*"])
        self.assertEqual(result["events_created"], 2)
        self.assertEqual(
            set(CaptureEvent.objects.filter(owner=self.owner).values_list("item_id", "raw_kind")),
            {(text_item.pk, "text"), (link_item.pk, "link")},
        )
        self.assertTrue(Asset.objects.filter(pk=asset.pk, item_id=legacy_file.pk).exists())
