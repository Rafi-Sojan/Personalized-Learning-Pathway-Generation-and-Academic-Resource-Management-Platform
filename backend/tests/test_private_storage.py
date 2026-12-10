"""Failure handling for private source uploads and object downloads."""

from io import BytesIO
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.config import settings
from app.db.session import SessionLocal
from app.main import app
from app.models import Resource
from app.schemas.learning import Resource as ResourceResponse
from app.services.storage import StorageService
from scripts.smoke_stack import fixture_pdf, register_learner


@pytest.mark.parametrize("route", ["syllabus/sources/upload", "resources/upload"])
def test_upload_response_failure_rolls_back_file_and_row(monkeypatch, route):
    """A failed upload response must leave the caller able to retry without a duplicate."""
    client = TestClient(app, raise_server_exceptions=False)
    headers = register_learner(client)
    course = client.post("/api/v1/courses", headers=headers, json={"code": "SRC1", "title": "Source storage"})
    assert course.status_code == 201
    course_id = course.json()["id"]
    uploads = Path(settings.upload_dir)
    before = set(uploads.iterdir())

    def fail_response(*_args, **_kwargs):
        """Simulate an error while reading the upload result from the database model."""
        raise RuntimeError("Cannot construct upload result")

    monkeypatch.setattr(ResourceResponse, "model_validate", fail_response)
    result = client.post(f"/api/v1/{route}", headers=headers, params={"course_id": course_id},
                         files={"file": ("source.pdf", fixture_pdf("Synthetic source"), "application/pdf")})
    assert result.status_code == 500
    with SessionLocal() as db:
        assert db.scalar(select(Resource.id).where(Resource.course_id == course_id)) is None
    assert set(uploads.iterdir()) == before


@pytest.mark.parametrize("read_fails", [False, True])
def test_object_download_releases_the_response_stream(monkeypatch, read_fails):
    """Close the object-store response on successful and interrupted reads."""
    class ResponseBody(BytesIO):
        def read(self, *args):
            """Simulate a streaming transport error before end of body."""
            if read_fails:
                raise OSError("interrupted download")
            return super().read(*args)

    body = ResponseBody(b"private text")
    service = StorageService()
    monkeypatch.setattr(service, "_s3", SimpleNamespace(get_object=lambda **_: {"Body": body}))
    if read_fails:
        with pytest.raises(OSError, match="interrupted download"):
            service.read_bytes("source.pdf")
    else:
        assert service.read_bytes("source.pdf") == b"private text"
    assert body.closed
