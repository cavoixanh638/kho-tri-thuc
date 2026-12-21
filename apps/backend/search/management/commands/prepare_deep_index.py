from itertools import batched

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from catalog.models import Item
from search.deep_parts import prepare_parts
from search.deep_encoder import EncoderDocument, prepare_documents


class Command(BaseCommand):
    help = "Prepare the local deep-search cache from current library notes without sending a query."

    def handle(self, **options):
        if not settings.SEARCH_DEEP_MODEL_DIR or not settings.SEARCH_DEEP_CACHE_DIR:
            raise CommandError("Configure both SEARCH_DEEP_MODEL_DIR and SEARCH_DEEP_CACHE_DIR to precompute the index.")
        items = Item.objects.filter(deleted_at__isnull=True).order_by("pk").values_list("pk", "title", "note", "description")
        count = 0
        for rows in batched(items.iterator(chunk_size=96), 24):
            docs = [EncoderDocument(str(pk), title, note, description) for pk, title, note, description in rows]
            if not prepare_documents(docs, model_dir=settings.SEARCH_DEEP_MODEL_DIR,
                                     cache_dir=settings.SEARCH_DEEP_CACHE_DIR, require_disk=True):
                raise CommandError("Could not prepare the local index. Check the model files and cache directory.")
            if not prepare_parts(docs, require_disk=True):
                raise CommandError("Could not prepare the local passage index.")
            count += len(docs)
        self.stdout.write(f"Prepared {count} active notes.")
