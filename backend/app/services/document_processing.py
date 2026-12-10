import hashlib
import logging
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from pypdf import PdfReader
from sqlalchemy import case, func, or_, select, update, Update
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import SessionLocal
from app.models import Resource, utc_now
from ml.preprocessing.ocr_processor import run_pdf_ocr_pages
from app.services.storage import storage
from app.core.metrics import metrics


logger = logging.getLogger(__name__)


def queue_document_processing(resource: Resource, db: Session) -> bool:
    """Queue extraction without resetting an existing queue position or active worker lease."""
    queued = db.execute(
        update(Resource)
        .where(Resource.id == resource.id, Resource.processing_status.not_in(("queued", "processing")))
        .values(
            processing_status="queued",
            processing_attempts=0,
            processing_error=None,
            processing_started_at=None,
            processing_next_attempt_at=None,
            processed_at=None,
        )
    )
    db.commit()
    db.refresh(resource)
    return queued.rowcount == 1


def document_processing_snapshot(db: Session) -> tuple[dict[str, int], datetime | None]:
    """Read persistent processing state shared by the API and all standalone workers."""
    counts: dict[str, int] = {}
    oldest = None
    for status, count, started_at in db.execute(
        select(Resource.processing_status, func.count(Resource.id), func.min(Resource.processing_started_at))
        .group_by(Resource.processing_status)
    ):
        counts[status] = count
        if status == "processing":
            oldest = started_at
    return counts, oldest


def _processing_failure(error: str, now: datetime) -> Update:
    """Transition a qualifying lease according to its persisted attempt count."""
    terminal = Resource.processing_attempts >= settings.max_processing_attempts
    return update(Resource).values(
        processing_status=case((terminal, "failed"), else_="retryable"),
        processing_error=error[:1000],
        processing_next_attempt_at=case(
            (terminal, None), else_=now + timedelta(seconds=settings.document_retry_delay_seconds),
        ),
    )


def recover_stale_resources() -> int:
    """Release only leases that are still expired when the database updates them."""
    with SessionLocal() as db:
        now = utc_now()
        cutoff = now - timedelta(seconds=settings.worker_timeout_seconds)
        recovered = db.execute(
            _processing_failure("Worker lease expired before processing completed", now).where(
                Resource.processing_status == "processing",
                Resource.processing_started_at < cutoff,
            )
        ).rowcount
        db.commit()
        if recovered:
            metrics.observe_worker("lease_expired")
            logger.warning("Recovered %s stale document-processing lease(s)", recovered)
        return recovered


def process_pdf(upload_path: Path, processed_path: Path) -> int:
    """Extract digital and scanned PDF pages with bounded output."""

    if not upload_path.is_file() or upload_path.suffix.lower() != ".pdf":
        raise ValueError("Uploaded document is not available")

    if upload_path.stat().st_size > settings.max_upload_bytes:
        raise ValueError("Uploaded document exceeds the size limit")

    with upload_path.open("rb") as handle:
        if handle.read(5) != b"%PDF-":
            raise ValueError("Uploaded document is not a valid PDF")

    reader = PdfReader(str(upload_path), strict=False)

    if reader.is_encrypted:
        raise ValueError("Encrypted PDFs are not supported")

    if len(reader.pages) > settings.max_pdf_pages:
        raise ValueError("PDF exceeds the configured page limit")

    page_texts: dict[int, str] = {}
    ocr_candidates: list[int] = []

    for page_number, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""
        page_texts[page_number] = text

        if settings.ocr_enabled and len(text.strip()) < 20:
            ocr_candidates.append(page_number)

    # OCR only pages whose digital extraction was insufficient.
    if ocr_candidates:
        ocr_results = run_pdf_ocr_pages(
            str(upload_path),
            ocr_candidates,
            settings.max_extracted_text_chars,
        )

        for page_number, ocr_text in ocr_results.items():
            if ocr_text.strip():
                page_texts[page_number] = ocr_text

    chunks: list[str] = []
    total = 0
    max_chars = settings.max_extracted_text_chars

    for page_number in sorted(page_texts):
        marker = f"[[PAGE {page_number}]]\n"

        separator_length = 1 if chunks else 0

        text = page_texts[page_number]
        required = len(marker) + len(text) + separator_length
        if total + required > max_chars:
            raise ValueError("Extracted PDF text exceeds the configured character limit")

        chunks.append(f"{marker}{text}")

        total += required

    extracted = "\n".join(chunks)

    processed_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    processed_path.write_text(
        extracted,
        encoding="utf-8",
    )

    return len(extracted)


def process_resource_by_id(resource_id: str) -> bool:
    """Publish extracted text or record failure only while this worker owns the lease."""
    db = SessionLocal()
    claimed_at = utc_now()
    lease = (
        Resource.id == resource_id,
        Resource.processing_status == "processing",
        Resource.processing_started_at == claimed_at,
    )
    try:
        claimed = db.execute(
            update(Resource)
            .where(
                Resource.id == resource_id,
                Resource.processing_status.in_(["queued", "retryable"]),
                or_(Resource.processing_next_attempt_at.is_(None), Resource.processing_next_attempt_at <= claimed_at),
            )
            .values(
                processing_status="processing",
                processing_attempts=Resource.processing_attempts + 1,
                processing_started_at=claimed_at,
                processing_next_attempt_at=None,
                processing_error=None,
            )
            .returning(Resource.storage_key, Resource.checksum)
        ).one_or_none()
        if claimed is None:
            return False
        db.commit()
        storage_key, checksum = claimed
        if not storage_key:
            raise ValueError("Queued resource has no storage key")
        with storage.materialize(storage_key) as upload_path, TemporaryDirectory() as directory:
            if checksum:
                digest = hashlib.sha256()
                with upload_path.open("rb") as handle:
                    for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                        digest.update(chunk)
                if digest.hexdigest() != checksum:
                    raise ValueError("Uploaded document checksum does not match metadata")
            output_path = Path(directory) / "extracted.txt"
            process_pdf(upload_path, output_path)
            output = output_path.read_bytes()

        # Hold the row lock across publication so recovery or account deletion
        # cannot release the lease between the ownership check and the object write.
        output_key = f"processed/{resource_id}.txt"
        completed = db.execute(update(Resource).where(*lease).values(
            processing_status="processed", processed_key=output_key, processed_at=utc_now(),
        ))
        if completed.rowcount != 1:
            return False
        storage.put_bytes(output_key, output, content_type="text/plain; charset=utf-8")
        db.commit()
        metrics.observe_worker("processed")
        return True
    except Exception as exc:
        db.rollback()
        status = db.scalar(_processing_failure(str(exc), utc_now()).where(*lease).returning(Resource.processing_status))
        db.commit()
        if status:
            metrics.observe_worker(status)
            logger.exception("Document processing failed resource_id=%s status=%s", resource_id, status)
        return False
    finally:
        db.close()
