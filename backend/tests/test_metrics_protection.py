"""Regression coverage for optional metrics bearer-token protection."""

import pytest
from fastapi.testclient import TestClient

import app.main as main_module
from app.core.config import Settings


def test_metrics_endpoint_requires_exact_configured_bearer_token(monkeypatch: pytest.MonkeyPatch) -> None:
    """Reject absent or wrong metrics credentials while accepting the configured bearer token."""
    token = "metrics-token-for-regression-testing-only"
    monkeypatch.setattr(main_module, "settings", Settings(metrics_auth_token=token))
    client = TestClient(main_module.app)
    assert client.get("/metrics").status_code == 401
    assert client.get("/metrics", headers={"Authorization": "Bearer wrong-token"}).status_code == 401
    response = client.get("/metrics", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    assert "roadmap_http_requests_total" in response.text


def test_api_security_headers_do_not_whitelist_development_connect_origins() -> None:
    """Keep API-document CSP self-contained instead of carrying localhost development allowances."""
    client = TestClient(main_module.app)
    response = client.get("/health")
    policy = response.headers["Content-Security-Policy"]
    assert "connect-src 'self'" in policy
    assert "localhost" not in policy
