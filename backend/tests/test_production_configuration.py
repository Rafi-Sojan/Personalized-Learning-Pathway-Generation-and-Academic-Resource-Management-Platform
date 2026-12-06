"""Regression coverage for fail-closed production configuration validation."""

import pytest

from app.core.config import Settings


def production_settings(**overrides: object) -> Settings:
    """Build a valid production baseline so each test can isolate one rejected field."""
    values: dict[str, object] = {
        "environment": "production",
        "secret_key": "A-unique-production-signing-secret-with-more-than-32-characters",
        "database_url": "postgresql+psycopg://learning:password@db.example.test:5432/learning",
        "metrics_auth_token": "A-separate-production-metrics-token-with-more-than-32-characters",
        "frontend_origin": "https://learning.example.test",
    }
    values.update(overrides)
    return Settings(**values)


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"secret_key": "generate-a-long-random-secret-before-deployment"}, "SECRET_KEY"),
        ({"secret_key": "too-short"}, "SECRET_KEY"),
        ({"secret_key": " " * 32}, "SECRET_KEY"),
        ({"database_url": "sqlite:///./learning.db"}, "PostgreSQL"),
        ({"database_url": "postgresql-invalid://learning:password@db.example.test/learning"}, "PostgreSQL"),
        ({"database_url": "postgresql+psycopg://learning:password@/learning"}, "PostgreSQL"),
        ({"metrics_auth_token": ""}, "METRICS_AUTH_TOKEN"),
        ({"metrics_auth_token": " " * 32}, "METRICS_AUTH_TOKEN"),
        (
            {"metrics_auth_token": "A-unique-production-signing-secret-with-more-than-32-characters"},
            "METRICS_AUTH_TOKEN",
        ),
        ({"frontend_origin": "http://localhost:5173"}, "FRONTEND_ORIGIN"),
        ({"frontend_origin": "*"}, "FRONTEND_ORIGIN"),
        ({"frontend_origin": "https://learning.example.test/path"}, "FRONTEND_ORIGIN"),
        ({"frontend_origin": "https://user:password@learning.example.test"}, "FRONTEND_ORIGIN"),
        ({"frontend_origin": "https://learning.example.test?preview=true"}, "FRONTEND_ORIGIN"),
        ({"frontend_origin": "https://learning.example.test:invalid"}, "FRONTEND_ORIGIN"),
        ({"initial_admin_email": "admin@example.test"}, "INITIAL_ADMIN_EMAIL"),
    ],
)
def test_production_settings_reject_unsafe_deployment_defaults(
    overrides: dict[str, object],
    message: str,
) -> None:
    """Reject insecure production defaults before the application accepts traffic."""
    with pytest.raises(ValueError, match=message):
        production_settings(**overrides)


def test_production_settings_accept_explicit_secure_values() -> None:
    """Allow a complete production configuration with private metrics and HTTPS CORS."""
    settings = production_settings()
    assert settings.cors_origins == ["https://learning.example.test"]


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"access_token_expire_minutes": 0}, "ACCESS_TOKEN_EXPIRE_MINUTES"),
        ({"max_upload_size_mb": 0}, "PDF processing limits"),
        ({"document_processing_mode": "typo"}, "DOCUMENT_PROCESSING_MODE"),
        ({"max_pdf_pages": 0}, "PDF processing limits"),
        ({"max_extracted_text_chars": 0}, "PDF processing limits"),
    ],
)
def test_settings_reject_nonpositive_operational_limits(
    overrides: dict[str, object],
    message: str,
) -> None:
    """Reject numeric settings that would disable expiry or bounded document handling."""
    with pytest.raises(ValueError, match=message):
        Settings(**overrides)
