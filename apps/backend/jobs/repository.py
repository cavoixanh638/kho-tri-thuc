from datetime import timedelta
from uuid import uuid4

from django.db import transaction
from django.db.models import Q
from django.db.models.functions import Now

from .models import Job

LEASE_DURATION = timedelta(minutes=10)
MAX_ATTEMPTS = 5
RETRY_BASE_SECONDS = 5
RETRY_CAP_SECONDS = 60
_LATEST_REVISION = "latest_revision"


class JobRepository:
    @staticmethod
    def enqueue(*, kind, idempotency_key, item=None, input_ref=None) -> Job:
        """Preserve the first job for this kind/key, within the caller's transaction."""
        job, _created = Job.objects.get_or_create(
            kind=kind,
            idempotency_key=idempotency_key,
            defaults={
                "item": item,
                "input_ref": input_ref if input_ref is not None else {},
            },
        )
        return job

    @classmethod
    @transaction.atomic
    def enqueue_latest(cls, *, kind, item_id) -> None:
        """Coalesce work that reads current Item data, even during a running claim."""
        revision = {_LATEST_REVISION: str(uuid4())}
        job, created = Job.objects.select_for_update().get_or_create(
            kind=kind,
            idempotency_key=f"item:{item_id}",
            defaults={"item_id": item_id, "input_ref": revision},
        )
        if created or job.state == Job.State.QUEUED:
            return
        jobs = Job.objects.filter(pk=job.pk)
        if job.state == Job.State.RUNNING:
            # Leave the lease intact and mark the input dirty. Reset its crash
            # budget so a new revision survives an expired final attempt.
            jobs.update(input_ref=revision, attempt=0)
        else:
            jobs.update(input_ref=revision, **cls._queued_fields())

    @staticmethod
    def _queued_fields():
        return {
            "state": Job.State.QUEUED,
            "attempt": 0,
            "retry_at": Now(),
            "lease_token": None,
            "lease_until": None,
            "completed_at": None,
            "error_code": "",
        }

    @staticmethod
    @transaction.atomic
    def claim(kinds) -> Job | None:
        """Lock a single eligible job, releasing the lock before processing."""
        if not kinds:
            return None

        ready = Q(state__in=[Job.State.QUEUED, Job.State.RETRY], retry_at__lte=Now())
        expired = Q(state=Job.State.RUNNING) & (
            Q(lease_until__lte=Now()) | Q(lease_until__isnull=True)
        )
        job = (
            Job.objects.filter(ready | expired, kind__in=kinds)
            .select_for_update(skip_locked=True)
            .order_by("retry_at", "created_at", "pk")
            .first()
        )
        if job is None:
            return None

        if job.attempt >= MAX_ATTEMPTS:
            Job.objects.filter(pk=job.pk).update(
                state=Job.State.FAILED,
                lease_token=None,
                lease_until=None,
                completed_at=Now(),
                error_code="lease_expired",
            )
            return None

        job.state = Job.State.RUNNING
        job.attempt += 1
        job.lease_token = uuid4()
        job.lease_until = Now() + LEASE_DURATION
        job.save(update_fields=["state", "attempt", "lease_token", "lease_until"])
        job.refresh_from_db(fields=["lease_until"])
        return job

    @staticmethod
    def _active_lease(job):
        return Job.objects.filter(
            pk=job.pk,
            state=Job.State.RUNNING,
            lease_token=job.lease_token,
            lease_token__isnull=False,
            lease_until__gt=Now(),
        )

    @classmethod
    def renew(cls, job) -> bool:
        """Extend a live claim without reviving an expired or superseded one."""
        return bool(cls._active_lease(job).update(lease_until=Now() + LEASE_DURATION))

    @classmethod
    def _settle(cls, job, **changes) -> bool:
        leased = cls._active_lease(job)
        if not isinstance(job.input_ref, dict) or _LATEST_REVISION not in job.input_ref:
            return bool(leased.update(**changes))
        if leased.filter(input_ref=job.input_ref).update(**changes):
            return True
        return bool(leased.exclude(input_ref=job.input_ref).update(**cls._queued_fields()))

    @classmethod
    def complete(cls, job) -> bool:
        """A stale or expired claim cannot finish a job."""
        return cls._settle(
            job,
            state=Job.State.DONE,
            lease_token=None,
            lease_until=None,
            completed_at=Now(),
            error_code="",
        )

    @classmethod
    def fail(cls, job, *, code, retryable) -> bool:
        if retryable and job.attempt < MAX_ATTEMPTS:
            delay = min(
                RETRY_BASE_SECONDS * (2 ** (job.attempt - 1)), RETRY_CAP_SECONDS
            )
            return cls._settle(
                job,
                state=Job.State.RETRY,
                retry_at=Now() + timedelta(seconds=delay),
                lease_token=None,
                lease_until=None,
                error_code=code,
            )
        return cls._settle(
            job,
            state=Job.State.FAILED,
            lease_token=None,
            lease_until=None,
            error_code=code,
            completed_at=Now(),
        )
