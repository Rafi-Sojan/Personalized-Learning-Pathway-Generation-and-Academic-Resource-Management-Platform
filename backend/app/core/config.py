import os
import re
from dataclasses import dataclass
from urllib.parse import urlsplit


_DEVELOPMENT_SECRET = "development-only-change-me-use-32-or-more-bytes"
_INSECURE_PRODUCTION_SECRETS = frozenset(
    {
        "",
        _DEVELOPMENT_SECRET,
        "generate-a-long-random-secret-before-deployment",
        "change-me",
    }
)
_MINIMUM_PRODUCTION_SECRET_LENGTH = 32
_POSTGRESQL_DATABASE_URL = re.compile(r"^postgresql(?:\+psycopg)?://", re.IGNORECASE)


def _is_secure_production_secret(value: str) -> bool:
    """Return whether a production secret is distinct, long enough, and free of accidental whitespace."""
    return (
        value not in _INSECURE_PRODUCTION_SECRETS
        and len(value) >= _MINIMUM_PRODUCTION_SECRET_LENGTH
        and value == value.strip()
    )


def _is_secure_browser_origin(origin: str) -> bool:
    """Return whether a configured CORS entry is one explicit HTTPS browser origin."""
    try:
        parsed = urlsplit(origin)
        _ = parsed.port
    except ValueError:
        return False
    return (
        parsed.scheme == "https"
        and parsed.hostname is not None
        and parsed.username is None
        and parsed.password is None
        and not parsed.path
        and not parsed.query
        and not parsed.fragment
    )


def _is_supported_postgresql_database_url(value: str) -> bool:
    """Return whether a production database URL targets a named PostgreSQL database without whitespace."""
    if value != value.strip() or _POSTGRESQL_DATABASE_URL.match(value) is None:
        return False
    try:
        parsed = urlsplit(value)
        _ = parsed.port
    except ValueError:
        return False
    return parsed.hostname is not None and bool(parsed.path.strip("/"))


@dataclass(frozen=True)
class Settings:
    app_name: str = os.getenv("APP_NAME", "Intelligent Learning Roadmap")
    environment: str = os.getenv("ENVIRONMENT", "development")
    api_prefix: str = os.getenv("API_PREFIX", "/api/v1")
    frontend_origin: str = os.getenv("FRONTEND_ORIGIN", "http://localhost:5173,http://127.0.0.1:5173")
    secret_key: str = os.getenv("SECRET_KEY", _DEVELOPMENT_SECRET)
    database_url: str = os.getenv("DATABASE_URL", "sqlite:///./learning.db")
    redis_url: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    access_token_expire_minutes: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60"))
    upload_dir: str = os.getenv("UPLOAD_DIR", "storage/uploads")
    processed_dir: str = os.getenv("PROCESSED_DIR", "storage/processed")
    max_upload_size_mb: int = int(os.getenv("MAX_UPLOAD_SIZE_MB", "10"))
    max_pdf_pages: int = int(os.getenv("MAX_PDF_PAGES", "200"))
    max_extracted_text_chars: int = int(os.getenv("MAX_EXTRACTED_TEXT_CHARS", "500000"))
    document_processing_mode: str = os.getenv("DOCUMENT_PROCESSING_MODE", "background").strip().lower()
    worker_timeout_seconds: int = int(os.getenv("DOCUMENT_WORKER_TIMEOUT_SECONDS", "120"))
    max_processing_attempts: int = int(os.getenv("DOCUMENT_MAX_PROCESSING_ATTEMPTS", "3"))
    document_retry_delay_seconds: int = int(os.getenv("DOCUMENT_RETRY_DELAY_SECONDS", "60"))
    ocr_enabled: bool = os.getenv("OCR_ENABLED", "false").lower() in {"1", "true", "yes"}
    scoring_engine_path: str = os.getenv("SCORING_ENGINE_PATH", "")
    storage_backend: str = os.getenv("STORAGE_BACKEND", "local").lower()
    storage_bucket: str = os.getenv("STORAGE_BUCKET", "")
    storage_prefix: str = os.getenv("STORAGE_PREFIX", "learning-roadmap")
    storage_endpoint_url: str = os.getenv("STORAGE_ENDPOINT_URL", "")
    audit_retention_days: int = int(os.getenv("AUDIT_RETENTION_DAYS", "3650"))
    initial_admin_email: str = os.getenv("INITIAL_ADMIN_EMAIL", "")
    initial_admin_password: str = os.getenv("INITIAL_ADMIN_PASSWORD", "")
    metrics_auth_token: str = os.getenv("METRICS_AUTH_TOKEN", "")

    def __post_init__(self) -> None:
        """Reject unsafe production secrets, invalid limits, and incomplete storage settings."""
        production = self.environment.strip().lower() == "production"
        if production and not _is_secure_production_secret(self.secret_key):
            raise ValueError("SECRET_KEY must be a non-placeholder value of at least 32 characters in production")
        if production and not _is_supported_postgresql_database_url(self.database_url):
            raise ValueError("DATABASE_URL must use the installed PostgreSQL psycopg driver in production")
        if production and (
            not _is_secure_production_secret(self.metrics_auth_token)
            or self.metrics_auth_token == self.secret_key
        ):
            raise ValueError(
                "METRICS_AUTH_TOKEN must be a separate non-placeholder value of at least 32 characters in production"
            )
        if production and (
            not self.cors_origins
            or any(not _is_secure_browser_origin(origin) for origin in self.cors_origins)
        ):
            raise ValueError("FRONTEND_ORIGIN must contain explicit HTTPS origins in production")
        if production and (self.initial_admin_email or self.initial_admin_password):
            raise ValueError("INITIAL_ADMIN_EMAIL and INITIAL_ADMIN_PASSWORD must be unset in production")
        if self.access_token_expire_minutes < 1:
            raise ValueError("ACCESS_TOKEN_EXPIRE_MINUTES must be positive")
        if self.max_upload_size_mb < 1 or self.max_pdf_pages < 1 or self.max_extracted_text_chars < 1:
            raise ValueError("PDF processing limits must be positive")
        if self.document_processing_mode not in {"background", "worker"}:
            raise ValueError("DOCUMENT_PROCESSING_MODE must be background or worker")
        if self.worker_timeout_seconds < 1 or self.max_processing_attempts < 1 or self.document_retry_delay_seconds < 0:
            raise ValueError("Document retry settings are invalid")
        if self.storage_backend not in {"local", "s3"}:
            raise ValueError("STORAGE_BACKEND must be local or s3")
        if self.storage_backend == "s3" and not self.storage_bucket:
            raise ValueError("STORAGE_BUCKET is required when STORAGE_BACKEND=s3")
        if self.audit_retention_days < 1:
            raise ValueError("AUDIT_RETENTION_DAYS must be positive")

    @property
    def cors_origins(self) -> list[str]:
        """Split the configured comma-separated browser origins into trimmed values."""
        return [origin.strip() for origin in self.frontend_origin.split(",") if origin.strip()]

    @property
    def max_upload_bytes(self) -> int:
        """Convert the configured upload limit from mebibytes to bytes."""
        return self.max_upload_size_mb * 1024 * 1024


settings = Settings()
