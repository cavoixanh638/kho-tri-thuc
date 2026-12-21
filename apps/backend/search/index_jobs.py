"""Schedule durable deep-search preparation after content is committed."""

import logging
from threading import Event, Thread

from django.conf import settings
from django.db import (
    DEFAULT_DB_ALIAS, DatabaseError, close_old_connections, connections, transaction,
)

from .deep_assets import model_files

DEEP_INDEX_KIND = "prepare_deep_index"
_LEASE_RENEW_SECONDS = 60
logger = logging.getLogger(__name__)


def indexing_enabled():
    return bool(
        settings.SEARCH_DEEP_INDEX_ENABLED
        and settings.SEARCH_BGE_MODEL_DIR
        and settings.SEARCH_DEEP_MODEL_DIR
        and settings.SEARCH_DEEP_CACHE_DIR
    )


def schedule_item_index(item_id, *, using=DEFAULT_DB_ALIAS):
    if using != DEFAULT_DB_ALIAS or not indexing_enabled():
        return

    def enqueue():
        from jobs.repository import JobRepository

        try:
            # Cheap readiness probe. The worker performs full verification and
            # inference. Normal deployments can start before model provisioning.
            files = model_files(settings.SEARCH_DEEP_MODEL_DIR, None, None)
            if all(path.is_file() for path in files):
                JobRepository.enqueue_latest(kind=DEEP_INDEX_KIND, item_id=item_id)
        except Exception:
            # The content has been committed, so its receipt stays successful.
            logger.warning("Deep-search index queue unavailable")

    transaction.on_commit(enqueue, using=using)


def index_deep_search(job):
    from jobs.handlers import JobFailure
    from jobs.repository import JobRepository

    from .deep_parts import prepare_item_index

    if job.item_id is None:
        return
    done = Event()

    def keep_lease():
        try:
            while not done.wait(_LEASE_RENEW_SECONDS):
                try:
                    close_old_connections()
                    if not JobRepository.renew(job):
                        return
                except DatabaseError:
                    logger.warning("Deep-search index lease renewal unavailable for job %s", job.pk)
        finally:
            connections.close_all()

    heartbeat = Thread(target=keep_lease, name="deep-search-lease", daemon=True)
    heartbeat.start()
    try:
        if not prepare_item_index(job.item_id, require_disk=True):
            raise JobFailure("deep_index_unavailable")
    finally:
        done.set()
        heartbeat.join(timeout=3)
