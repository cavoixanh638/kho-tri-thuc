import hashlib

from django.db import transaction
from django.db.models import Q

from catalog.models import Item, RelatedItem
from jobs.repository import JobRepository
from search.index_jobs import schedule_item_index
from storage.models import Asset

from .document_extract import PROCESSOR_VERSION, extract_document
from .models import DerivedContent


def document_organize_key(asset, processor_version):
    """A bounded key for the asset, exact bytes and extraction version."""
    digest = hashlib.sha256(
        f"{asset.sha256}:{processor_version}".encode("utf-8")
    ).hexdigest()
    return f"doc-organize:{asset.pk}:{digest}"


def extract_from_staging(asset, path):
    """Preserve the original and persist only derived content from verified bytes."""
    active = DerivedContent.objects.filter(
        asset=asset, kind="document_text", status=DerivedContent.Status.ACTIVE
    )
    same_bytes = active.filter(input_hash=asset.sha256)
    existing = same_bytes.filter(processor_version=PROCESSOR_VERSION)
    if existing.exists():
        return

    result = extract_document(path, mime=asset.mime, filename=asset.original_filename)
    parts = result["parts"]
    with transaction.atomic():
        # Reconciliation locks the asset before the item. Recheck the verified
        # version after parsing and hold both locks through publication.
        if not Asset.objects.select_for_update(no_key=True).filter(
            pk=asset.pk,
            item_id=asset.item_id,
            sha256=asset.sha256,
            content_version=asset.content_version,
        ).exists():
            return
        item = Item.objects.select_for_update(no_key=True).get(pk=asset.item_id)
        if existing.exists():
            return

        # A same-byte parser failure leaves the last readable extraction current.
        if parts or not same_bytes.exists():
            state = result["state"]
            Item.objects.filter(pk=item.pk).update(
                content_extract="not_available" if state == "encrypted" else state
            )
        obsolete = active if parts else active.exclude(input_hash=asset.sha256)
        staled = obsolete.update(status=DerivedContent.Status.STALE)
        if staled or parts:
            schedule_item_index(item.pk)
            RelatedItem.objects.filter(
                Q(item_a=item) | Q(item_b=item),
                status=RelatedItem.Status.ACTIVE,
            ).update(status=RelatedItem.Status.STALE)
        if not parts:
            return

        DerivedContent.objects.bulk_create(
            [
                DerivedContent(
                    item=item,
                    asset=asset,
                    kind="document_text",
                    text=part["text"],
                    source_locator=part["locator"],
                    processor=result["processor"],
                    processor_version=PROCESSOR_VERSION,
                    input_hash=asset.sha256,
                )
                for part in parts
            ]
        )
        JobRepository.enqueue(
            kind="organize",
            idempotency_key=document_organize_key(asset, PROCESSOR_VERSION),
            item=item,
            input_ref={"item_id": str(item.pk)},
        )
