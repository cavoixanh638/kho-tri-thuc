from pathlib import Path
from uuid import UUID

from catalog.models import Item
from django.conf import settings
from django.db import transaction
from jobs.handlers import JobFailure
from jobs.repository import JobRepository
from processing.models import DerivedContent
from processing.document_job import extract_from_staging
from processing.thumbnail_integration import thumbnail_from_staging

from .drive import DriveError
from .models import Asset, StorageLocation
from .service import DRIVE_PROVIDER, storage_for_owner, sync_item_storage, unchanged_location

UPLOAD_KIND = "upload_asset"


def staging_path(asset_id: UUID) -> Path:
    return Path(settings.UPLOAD_STAGING_ROOT) / asset_id.hex


def _upload_asset(job):
    try:
        asset_id = UUID(job.input_ref["asset_id"])
        return Asset.objects.select_related("item").get(
            pk=asset_id, item_id=job.item_id
        )
    except (Asset.DoesNotExist, AttributeError, KeyError, TypeError, ValueError) as exc:
        raise JobFailure("invalid_upload_job", retryable=False) from exc


def _verified(asset):
    return asset.locations.filter(
        provider=DRIVE_PROVIDER, status=StorageLocation.Status.VERIFIED
    ).exists()


def upload_asset(job):
    asset = _upload_asset(job)
    path = staging_path(asset.pk)
    location = asset.locations.filter(
        provider=DRIVE_PROVIDER, status=StorageLocation.Status.VERIFIED
    ).first()
    verified_staged = False

    def renew_claim():
        if job.lease_token is not None and not JobRepository.renew(job):
            raise JobFailure("upload_lease_lost")

    # A previous worker may have stopped between recording VERIFIED and cleanup.
    # Recheck any surviving local copy against the same reserved Drive file.
    if path.is_file() or location is None:
        try:
            file = path.open("rb")
        except FileNotFoundError as exc:
            if _verified(asset):
                return
            raise JobFailure("upload_stage_missing", retryable=False) from exc
        except OSError as exc:
            raise JobFailure("upload_stage_unavailable") from exc

        try:
            with file:
                location = storage_for_owner(asset.item.owner_id).save(
                    asset, file, on_progress=renew_claim
                )
        except DriveError as exc:
            renew_claim()
            if exc.code == "storage_verification_superseded":
                raise JobFailure(exc.code) from exc
            if exc.code == "drive_read_forbidden":
                # The storage adapter already updated both rows under lock.
                raise JobFailure(exc.code, retryable=exc.retryable) from exc
            items = Item.objects.filter(pk=asset.item_id)
            if exc.code == "storage_checksum_mismatch" and not _verified(asset):
                items.update(asset_storage="failed")
            else:
                items.exclude(asset_storage="verified").update(
                    asset_storage="pending" if exc.retryable else "failed"
                )
            raise JobFailure(exc.code, retryable=exc.retryable) from exc
        except OSError as exc:
            raise JobFailure("upload_stage_unavailable") from exc
        if location.status != StorageLocation.Status.VERIFIED:
            raise JobFailure("upload_not_verified")
        verified_staged = True

    if verified_staged and path.is_file():
        extract_from_staging(asset, path)
    from processing.transcript_job import enqueue_transcript

    enqueue_transcript(asset)
    thumbnail_from_staging(asset, path)
    # Only operator-approved, verified, bounded images create external OCR jobs.
    from processing.gemini_ocr_job import enqueue_image_ocr

    enqueue_image_ocr(asset)
    # Images and other formats without extractable text still need a first
    # conservative classification pass (filename and authored caption). When
    # document extraction produced text it has already queued this job.
    if not DerivedContent.objects.filter(
        asset=asset, kind="document_text", status=DerivedContent.Status.ACTIVE
    ).exists():
        JobRepository.enqueue(
            kind="organize",
            idempotency_key=f"asset:{asset.pk}:metadata:{asset.sha256}",
            item=asset.item,
            input_ref={"item_id": str(asset.item_id)},
        )

    # Do not hold database locks over network I/O or thumbnail generation.
    # Recheck the claim and mapping under lock before discarding the only copy.
    with transaction.atomic():
        renew_claim()
        if not unchanged_location(location).select_for_update().exists():
            raise JobFailure("storage_verification_superseded")
        sync_item_storage(asset.item_id)
        Item.objects.filter(pk=asset.item_id, kind=Item.Kind.FILE).update(
            source_fetch="not_applicable"
        )
        if verified_staged:
            try:
                path.unlink(missing_ok=True)
            except OSError as exc:
                raise JobFailure("upload_stage_cleanup_failed") from exc
