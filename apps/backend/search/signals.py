from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from catalog.models import Item
from processing.models import DerivedContent

from .index_jobs import schedule_item_index

ITEM_INPUT_FIELDS = {"title", "description", "note", "deleted_at"}
PART_INPUT_FIELDS = {
    "asset", "asset_id", "kind", "text", "source_locator", "processor",
    "processor_version", "input_hash", "status",
}


@receiver(post_save, sender=Item, dispatch_uid="deep-index-item-saved")
def item_saved(sender, instance, using, raw, update_fields, **kwargs):
    if not raw and (update_fields is None or ITEM_INPUT_FIELDS.intersection(update_fields)):
        schedule_item_index(instance.pk, using=using)


@receiver(post_save, sender=DerivedContent, dispatch_uid="deep-index-part-saved")
def part_saved(sender, instance, created, using, raw, update_fields, **kwargs):
    if raw or (created and instance.status != DerivedContent.Status.ACTIVE):
        return
    if update_fields is None or PART_INPUT_FIELDS.intersection(update_fields):
        schedule_item_index(instance.item_id, using=using)


@receiver(post_delete, sender=DerivedContent, dispatch_uid="deep-index-part-deleted")
def part_deleted(sender, instance, using, origin, **kwargs):
    # A hard-deleted Item cascades to its jobs. Avoid re-queuing its parts.
    if isinstance(origin, Item) or getattr(origin, "model", None) is Item:
        return
    if instance.status == DerivedContent.Status.ACTIVE:
        schedule_item_index(instance.item_id, using=using)
