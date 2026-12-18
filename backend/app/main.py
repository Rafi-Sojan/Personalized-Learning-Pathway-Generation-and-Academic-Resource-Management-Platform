import logging
import secrets
import time
import uuid
from hmac import compare_digest
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.docs import get_redoc_html, get_swagger_ui_html, get_swagger_ui_oauth2_redirect_html
from fastapi.responses import HTMLResponse
from redis import Redis
from sqlalchemy import select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.v1 import router
from app.core.config import settings
from app.core.logging import configure_logging
from app.core.metrics import metrics, render_document_metrics
from app.db.base import Base
from app.db.session import engine, get_db, SessionLocal
from app.models import User
from app.services.document_processing import document_processing_snapshot


def init_database() -> None:
    """Prepare local storage and an optional initial administrator outside production."""
    Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)
    Path(settings.processed_dir).mkdir(parents=True, exist_ok=True)
    if settings.environment.strip().lower() == "production":
        return
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        if settings.initial_admin_email and settings.initial_admin_password:
            admin_email = settings.initial_admin_email.lower()
            admin = db.scalar(select(User).where(User.email == admin_email))
            if admin is None:
                from app.core.security import hash_password

                db.add(User(email=admin_email, name="Platform Administrator", password_hash=hash_password(settings.initial_admin_password), role="admin"))
            elif admin.role != "admin":
                admin.role = "admin"
        db.commit()
    finally:
        db.close()


init_database()

configure_logging()
audit_logger = logging.getLogger("audit")

app = FastAPI(title=settings.app_name, version="0.1.0", description="Learning roadmap API",
              docs_url=None, redoc_url=None)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)
app.include_router(router, prefix=settings.api_prefix)


def _docs_response(page: HTMLResponse) -> HTMLResponse:
    """Authorize the generated documentation scripts with a fresh nonce on this page only."""
    nonce = secrets.token_urlsafe(24)
    html = bytes(page.body).decode().replace("<script", f'<script nonce="{nonce}"')
    return HTMLResponse(html, headers={
        "Cache-Control": "no-store",
        "Content-Security-Policy": (
            f"default-src 'self'; script-src 'nonce-{nonce}'; connect-src 'self'; "
            "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/swagger-ui.css; "
            "img-src 'self' data:; worker-src 'self' blob:; object-src 'none'; base-uri 'none'"
        ),
    })


@app.get("/docs", include_in_schema=False)
def swagger_docs() -> HTMLResponse:
    """Render the interactive API explorer without relaxing the policy for other routes."""
    return _docs_response(get_swagger_ui_html(
        openapi_url="/openapi.json", title=f"{app.title} - Swagger UI",
        oauth2_redirect_url="/docs/oauth2-redirect", swagger_favicon_url="data:,",
        swagger_ui_parameters={"validatorUrl": None},
    ))


@app.get("/docs/oauth2-redirect", include_in_schema=False)
def swagger_redirect() -> HTMLResponse:
    """Allow FastAPI's generated OAuth callback script on its own document."""
    return _docs_response(get_swagger_ui_oauth2_redirect_html())


@app.get("/redoc", include_in_schema=False)
def redoc_docs() -> HTMLResponse:
    """Render the reference documentation without loading external font services."""
    return _docs_response(get_redoc_html(
        openapi_url="/openapi.json", title=f"{app.title} - ReDoc", with_google_fonts=False, redoc_favicon_url="data:,",
    ))


@app.middleware("http")
async def security_headers(request, call_next):
    """Attach browser security headers, request correlation, metrics, and access logging."""
    request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
    started = time.perf_counter()
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    response.headers.setdefault("Content-Security-Policy", "default-src 'self'; connect-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self'")
    response.headers["X-Request-ID"] = request_id
    route_path = getattr(request.scope.get("route"), "path", "/unmatched")
    metrics.observe_request(request.method, route_path, response.status_code)
    audit_logger.info("request_id=%s method=%s path=%s status=%s duration_ms=%.2f", request_id, request.method, request.url.path, response.status_code, (time.perf_counter() - started) * 1000)
    return response


@app.get("/health", tags=["system"])
def health() -> dict[str, str]:
    """Report process liveness without checking downstream services."""
    return {"status": "ok", "service": "learning-roadmap-api"}


@app.get("/health/ready", tags=["system"])
def readiness() -> dict[str, str]:
    """Check database connectivity and report Redis fallback availability."""
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
    status = "ready"
    try:
        Redis.from_url(settings.redis_url, socket_connect_timeout=0.5, socket_timeout=0.5).ping()
    except Exception:
        status = "ready-with-redis-fallback"
    return {"status": status, "service": "learning-roadmap-api"}


@app.get("/metrics", include_in_schema=False)
def metrics_endpoint(request: Request, db: Session = Depends(get_db)) -> Response:
    """Expose authorized HTTP counters and durable processing state shared by workers."""
    expected_authorization = f"Bearer {settings.metrics_auth_token}"
    supplied_authorization = request.headers.get("Authorization", "")
    if settings.metrics_auth_token and not compare_digest(supplied_authorization, expected_authorization):
        raise HTTPException(status_code=401, detail="Metrics authentication required")
    try:
        counts, oldest = document_processing_snapshot(db)
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail="Document processing metrics are unavailable") from exc
    document_metrics = render_document_metrics(counts, oldest, settings.worker_timeout_seconds)
    return Response(content=metrics.render_prometheus() + document_metrics, media_type="text/plain; version=0.0.4")
