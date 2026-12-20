"""G05 instrumentation checks through the real PostgreSQL SearchService.

Use fake inference only; these are regression tests, not real model timing.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from catalog.models import Item

from . import deep_encoder, deep_start_profile as profile, reranking
from .services import SearchFilters, SearchService
from .test_deep_encoder import FakeEncoder


class DeepStartIntegrationTests(TestCase):
    def test_cold_persisted_index_owner_edit_delete_and_default_page(self):
        owner = get_user_model().objects.create(username="g05-fixture-owner")
        other = get_user_model().objects.create(username="g05-fixture-other")
        one = Item.objects.create(owner=owner, kind="text", title="Mountain garden", note="Mountain greenhouse")
        two = Item.objects.create(owner=owner, kind="text", title="Coastal garden", note="Garden coast")
        foreign = Item.objects.create(owner=other, kind="text", title="Mountain private", note="Mountain private")
        service = SearchService()
        scope = SearchFilters(owner.pk)
        query = "mountain"

        def deep(filters=scope):
            with profile.capture() as trace:
                page = service.search(filters, query, other_sources=True)
            self.assertEqual(page.ranking, "deep_context")
            return page, trace.report()

        with TemporaryDirectory() as directory:
            Path(directory, "model.onnx").touch()
            with self.settings(SEARCH_DEEP_MODEL_DIR=directory, SEARCH_DEEP_CACHE_DIR=directory,
                               SEARCH_BGE_MODEL_DIR=directory, SEARCH_QUOTE_EVIDENCE_ENABLED=False), \
                    patch.object(reranking, "score_passages", side_effect=lambda q, rows: [0.] * len(rows)), \
                    patch.object(reranking, "rerank_order", return_value=None):
                baseline = service.search(scope, query)
                with patch.object(deep_encoder, "_load", return_value=FakeEncoder()):
                    cold, trace = deep()
                    self.assertEqual(trace["counts"]["index_rebuilt_documents"], 2)
                    self.assertEqual(trace["counts"]["visible_documents"], 2)
                    self.assertEqual(set(hit.item_id for hit in cold.hits), {one.pk, two.pk})
                    self.assertIn("query_encode", trace["stages"])
                    self.assertIn("fusion_rank", trace["stages"])
                    self.assertIn("visibility_recheck", trace["stages"])
                    _, repeat = deep()
                    self.assertEqual(repeat["counts"]["dense_memory_hit"], 2)
                    self.assertEqual(repeat["counts"]["index_rebuilt_documents"], 0)

                with patch.object(deep_encoder, "_load", return_value=FakeEncoder()):
                    reopened, persisted = deep()
                    self.assertEqual(cold, reopened)
                    self.assertEqual(persisted["counts"]["dense_disk_hit"], 2)
                    self.assertEqual(persisted["counts"]["index_rebuilt_documents"], 0)
                    other_page, switched = deep(SearchFilters(other.pk))
                    self.assertEqual([hit.item_id for hit in other_page.hits], [foreign.pk])
                    self.assertEqual(switched["counts"]["visible_documents"], 1)
                    self.assertEqual(service.search(scope, query), baseline)
                    one.note = "Mountain changed in sector B"
                    one.save(update_fields=["note"])
                    edited, update = deep()
                    self.assertEqual(update["counts"]["index_rebuilt_documents"], 1)
                    self.assertNotIn("Mountain greenhouse", str(edited.hits))
                    one.deleted_at = timezone.now()
                    one.save(update_fields=["deleted_at"])
                    deleted, _ = deep()
                    self.assertEqual([hit.item_id for hit in deleted.hits], [two.pk])

    def test_absent_model_still_returns_lexical_results_without_deep_load(self):
        owner = get_user_model().objects.create(username="g05-fixture-missing")
        item = Item.objects.create(owner=owner, kind="text", title="Mountain garden", note="Mountain")
        scope = SearchFilters(owner.pk)
        service = SearchService()
        with TemporaryDirectory() as directory:
            with self.settings(SEARCH_DEEP_MODEL_DIR=str(Path(directory) / "missing"), SEARCH_BGE_MODEL_DIR="",
                               SEARCH_QUOTE_EVIDENCE_ENABLED=False), \
                    patch.object(deep_encoder, "_load") as load, profile.capture() as trace:
                page = service.search(scope, "mountain", other_sources=True)
            self.assertEqual(page.ranking, "local_lexical")
            self.assertIn(item.pk, [hit.item_id for hit in page.hits])
            load.assert_not_called()
            self.assertNotIn("encoder_load", trace.report()["stages"])
