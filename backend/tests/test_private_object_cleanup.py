"""Account deletion and worker recovery checks using disposable storage and SQLite."""

from datetime import timedelta, timezone
import os
from pathlib import Path
import subprocess
import sys
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import event, select, update
from sqlalchemy.exc import OperationalError

from app.core.config import settings
from app.db.session import engine, SessionLocal
from app.main import app
from app.models import Course, PrivateObjectCleanup, Resource, User, utc_now
from app.services import private_object_cleanup as cleanup
from app.services.storage import storage


client = TestClient(app, raise_server_exceptions=False)
ROOT = Path(__file__).resolve().parents[2]


def account_with_source():
    """Create a removable account with a stored upload and a legacy processed-file key."""
    email = f"cleanup-{uuid4().hex}@example.com"
    signup = client.post("/api/v1/auth/register", json={"email": email, "name": "Cleanup learner", "password": "fixture-password"})
    assert signup.status_code == 201
    user_id = signup.json()["user"]["id"]
    headers = {"Authorization": f"Bearer {signup.json()['access_token']}"}
    with SessionLocal() as db:
        course = Course(owner_id=user_id, code="CL101", title="Synthetic course")
        db.add(course)
        db.flush()
        resource = Resource(course_id=course.id, kind="pdf", title="Test source", storage_key=f"private-{uuid4()}.pdf")
        db.add(resource)
        db.commit()
        keys = (resource.storage_key, f"processed/{resource.id}.txt")
    for key in keys:
        storage.put_bytes(key, b"private fixture")
    return email, headers, user_id, keys


def test_storage_outage_survives_account_deletion_and_worker_restart(monkeypatch, caplog):
    """Commit account erasure and retain only failed work until a fresh worker acknowledges it."""
    email, headers, user_id, (upload, extracted) = account_with_source()
    delete_object = storage.delete

    def partial_outage(key):
        """Fail one object with a path-bearing diagnostic to exercise log redaction."""
        if key == upload:
            raise OSError(f"storage unavailable for {key}")
        delete_object(key)

    monkeypatch.setattr(storage, "delete", partial_outage)
    result = client.post("/api/v1/auth/delete", headers=headers, json={"confirm_email": email})
    assert result.status_code == 204
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401
    assert upload not in caplog.text
    assert storage.read_bytes(upload) == b"private fixture"
    assert not (Path(settings.processed_dir) / Path(extracted).name).exists()
    with SessionLocal() as db:
        assert db.get(User, user_id) is None
        job = db.scalars(select(PrivateObjectCleanup).where(PrivateObjectCleanup.storage_key == upload)).one()
        job_id = job.id
        assert job.failure_count == 1 and job.next_attempt_at
        assert not db.scalar(select(PrivateObjectCleanup.id).where(PrivateObjectCleanup.storage_key == extracted))
        job.next_attempt_at = utc_now() - timedelta(minutes=1)
        db.commit()

    env = {**os.environ, "DATABASE_URL": settings.database_url, "UPLOAD_DIR": settings.upload_dir,
           "PROCESSED_DIR": settings.processed_dir, "REDIS_URL": "disabled://", "STORAGE_BACKEND": "local"}
    command = [sys.executable, str(ROOT / "scripts/process_documents.py"), "--once"]
    for _ in range(2):
        worker = subprocess.run(command, env=env, capture_output=True, text=True, timeout=45)
        assert worker.returncode == 0, worker.stderr
        assert upload not in worker.stderr
    with SessionLocal() as db:
        assert db.get(PrivateObjectCleanup, job_id) is None
    assert not (Path(settings.upload_dir) / upload).exists()


def test_queue_insert_failure_rolls_back_account_deletion():
    """Keep the account, resource and original bytes if durable cleanup cannot be enqueued."""
    email, headers, user_id, keys = account_with_source()

    def reject_queue_insert(_conn, _cursor, statement, _params, _context, _many):
        """Interrupt the database transaction at its cleanup insert."""
        if statement.lower().startswith("insert into private_object_cleanup"):
            raise RuntimeError("synthetic queue failure")

    event.listen(engine, "before_cursor_execute", reject_queue_insert)
    try:
        result = client.post("/api/v1/auth/delete", headers=headers, json={"confirm_email": email})
    finally:
        event.remove(engine, "before_cursor_execute", reject_queue_insert)
    assert result.status_code >= 500
    with SessionLocal() as db:
        assert db.get(User, user_id) and db.scalar(select(Resource.id).where(Resource.storage_key == keys[0]))
    assert all(storage.read_bytes(key) == b"private fixture" for key in keys)


def test_poll_batch_and_immediate_batch_are_bounded():
    """Preserve excess work over multiple polls, including absent legacy processed files."""
    email, headers, user_id, _ = account_with_source()
    with SessionLocal() as db:
        course = db.scalars(select(Course).where(Course.owner_id == user_id)).one()
        for _ in range(11):
            db.add(Resource(course_id=course.id, kind="pdf", title="Extra", storage_key=f"{uuid4()}.pdf"))
        db.commit()
    assert client.post("/api/v1/auth/delete", headers=headers, json={"confirm_email": email}).status_code == 204
    with SessionLocal() as db:
        remaining = db.scalars(select(PrivateObjectCleanup.id)).all()
        assert len(remaining) == 14
    assert cleanup.drain_private_object_cleanup() == 10
    assert cleanup.drain_private_object_cleanup() == 4
    assert cleanup.drain_private_object_cleanup(remaining) == 0


def test_unacknowledged_delete_and_competing_worker(monkeypatch):
    """A second worker honors the lease and can acknowledge an already removed object after expiry."""
    key = f"{uuid4()}.pdf"
    storage.put_bytes(key, b"private fixture")
    with SessionLocal() as db:
        job_ids = cleanup.enqueue_private_objects(db, [key, key])
        db.commit()
    assert len(job_ids) == 1
    original_delete = storage.delete

    def overlap(key):
        """Enter a second polling cycle while the first worker owns the job."""
        assert cleanup.drain_private_object_cleanup(job_ids) == 0
        original_delete(key)

    def lose_ack(_conn, _cursor, statement, _params, _context, _many):
        """Interrupt only the database acknowledgement after the object was deleted."""
        if statement.lower().startswith("delete from private_object_cleanup"):
            raise OperationalError("synthetic lost acknowledgement", None, Exception())

    with monkeypatch.context() as patch:
        patch.setattr(storage, "delete", overlap)
        event.listen(engine, "before_cursor_execute", lose_ack)
        try:
            assert cleanup.drain_private_object_cleanup(job_ids) == 0
        finally:
            event.remove(engine, "before_cursor_execute", lose_ack)
    assert not (Path(settings.upload_dir) / key).exists()
    assert cleanup.drain_private_object_cleanup(job_ids) == 0
    later = utc_now() + timedelta(seconds=settings.worker_timeout_seconds + 1)
    monkeypatch.setattr(cleanup, "utc_now", lambda: later)
    assert cleanup.drain_private_object_cleanup(job_ids) == 1


def test_repeated_failures_park_and_allow_operator_recovery(monkeypatch, caplog):
    """Respect retry delays and stop automatic attempts after five storage failures."""
    key = f"private-{uuid4()}.pdf"
    with SessionLocal() as db:
        job_ids = cleanup.enqueue_private_objects(db, [key])
        db.commit()
    now = utc_now()
    with monkeypatch.context() as patch:
        patch.setattr(cleanup, "utc_now", lambda: now)

        def unavailable(_key):
            """Exercise an outage whose exception message contains a private location."""
            raise OSError(f"offline /private/{key}")

        patch.setattr(storage, "delete", unavailable)
        for failures in range(1, 6):
            assert cleanup.drain_private_object_cleanup(job_ids) == 0
            with SessionLocal() as db:
                job = db.get(PrivateObjectCleanup, job_ids[0])
                assert job.failure_count == failures
                if failures < 5:
                    now += timedelta(minutes=2 ** (failures - 1))
                    assert job.next_attempt_at.replace(tzinfo=timezone.utc) == now
                else:
                    assert job.next_attempt_at is None
    assert key not in caplog.text
    assert "parked" in caplog.text
    assert cleanup.drain_private_object_cleanup(job_ids) == 0
    with SessionLocal() as db:
        db.execute(update(PrivateObjectCleanup).where(
            PrivateObjectCleanup.id == job_ids[0], PrivateObjectCleanup.next_attempt_at.is_(None),
        ).values(failure_count=0, next_attempt_at=utc_now()))
        db.commit()
    assert cleanup.drain_private_object_cleanup(job_ids) == 1
