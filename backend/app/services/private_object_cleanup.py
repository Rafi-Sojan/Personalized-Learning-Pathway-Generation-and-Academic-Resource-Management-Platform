"""Durable deletion of private objects after their resource records are removed."""

from collections.abc import Iterable, Sequence
from datetime import timedelta
import logging

from sqlalchemy import delete, or_, select, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import SessionLocal
from app.models import PrivateObjectCleanup, Resource, new_id, utc_now
from app.services.storage import storage


logger = logging.getLogger(__name__)
CLEANUP_BATCH_SIZE = 10
MAX_CLEANUP_FAILURES = 5


def enqueue_private_objects(db: Session, keys: Iterable[str]) -> list[str]:
    """Insert all obligations in the caller's transaction and return one immediate batch."""
    now = utc_now()
    jobs = [PrivateObjectCleanup(id=new_id(), storage_key=key, next_attempt_at=now) for key in dict.fromkeys(keys) if key]
    db.add_all(jobs)
    return [job.id for job in jobs[:CLEANUP_BATCH_SIZE]]


def _delete_due_object(job_id: str) -> bool:
    """Lease one due job and acknowledge only this lease after an idempotent deletion."""
    now = utc_now()
    lease_until = now + timedelta(seconds=settings.worker_timeout_seconds)
    with SessionLocal() as db:
        claimed = db.execute(update(PrivateObjectCleanup).where(
            PrivateObjectCleanup.id == job_id, PrivateObjectCleanup.next_attempt_at <= now,
        ).values(next_attempt_at=lease_until).returning(
            PrivateObjectCleanup.storage_key, PrivateObjectCleanup.failure_count,
        )).one_or_none()
        if claimed is None:
            return False
        key, failures = claimed
        # Older resource rows may share a logical key. The last owner's removal
        # will enqueue it again. New uploads always receive a fresh key.
        still_referenced = db.scalar(select(Resource.id).where(or_(
            Resource.storage_key == key, Resource.processed_key == key,
        )).limit(1)) is not None
        db.commit()
        lease = (PrivateObjectCleanup.id == job_id, PrivateObjectCleanup.next_attempt_at == lease_until)
        try:
            if not still_referenced:
                storage.delete(key)
        except Exception:
            failures += 1
            retry_at = None if failures >= MAX_CLEANUP_FAILURES else utc_now() + timedelta(minutes=2 ** (failures - 1))
            recorded = db.execute(update(PrivateObjectCleanup).where(*lease).values(
                failure_count=failures, next_attempt_at=retry_at,
            ))
            db.commit()
            if recorded.rowcount:
                logger.warning("Private-object cleanup %s job=%s failures=%d",
                               "parked" if retry_at is None else "deferred", job_id, failures)
            return False
        removed = db.execute(delete(PrivateObjectCleanup).where(*lease))
        db.commit()
        return removed.rowcount == 1


def drain_private_object_cleanup(job_ids: Sequence[str] | None = None) -> int:
    """Try at most one batch. A fresh worker can reclaim unacknowledged work after expiry."""
    acknowledged = 0
    try:
        if job_ids is None:
            with SessionLocal() as db:
                job_ids = db.scalars(select(PrivateObjectCleanup.id).where(
                    PrivateObjectCleanup.next_attempt_at <= utc_now(),
                ).order_by(PrivateObjectCleanup.next_attempt_at, PrivateObjectCleanup.id).limit(CLEANUP_BATCH_SIZE)).all()
        for job_id in job_ids[:CLEANUP_BATCH_SIZE]:
            acknowledged += _delete_due_object(job_id)
    except SQLAlchemyError:
        # A lost acknowledgement is safe to replay. Database exceptions can carry
        # bound object keys, so emit a fixed message without exception details.
        logger.error("Private-object cleanup database unavailable. Committed jobs remain recoverable.")
    return acknowledged
