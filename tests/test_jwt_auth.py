"""Tests for JWT authentication middleware — Sprint 50.

Tests cover:
  - Token creation and verification
  - Admin role enforcement
  - Localhost dev bypass
  - Missing secret fail-closed (503)
  - Invalid/expired tokens rejected
  - Non-admin role rejected
"""

from __future__ import annotations

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from guhmm.api.middleware.jwt_auth import (
    create_admin_token,
    require_admin,
    verify_token,
)


# ── Token Unit Tests ─────────────────────────────────────────────


class TestTokenCreation:
    """Tests for JWT token creation."""

    def test_create_admin_token(self):
        token = create_admin_token("test-secret")
        assert isinstance(token, str)
        assert len(token) > 0

    def test_create_admin_token_custom_subject(self):
        token = create_admin_token("test-secret", subject="aftab")
        payload = verify_token(token, "test-secret")
        assert payload["sub"] == "aftab"
        assert payload["role"] == "admin"

    def test_verify_valid_token(self):
        token = create_admin_token("my-secret")
        payload = verify_token(token, "my-secret")
        assert payload["sub"] == "admin"
        assert payload["role"] == "admin"

    def test_verify_wrong_secret_rejected(self):
        token = create_admin_token("correct-secret")
        from fastapi import HTTPException
        with pytest.raises(HTTPException) as exc_info:
            verify_token(token, "wrong-secret")
        assert exc_info.value.status_code == 401

    def test_verify_garbage_token_rejected(self):
        from fastapi import HTTPException
        with pytest.raises(HTTPException) as exc_info:
            verify_token("not.a.valid.jwt", "any-secret")
        assert exc_info.value.status_code == 401

    def test_verify_empty_token_rejected(self):
        from fastapi import HTTPException
        with pytest.raises(HTTPException) as exc_info:
            verify_token("", "any-secret")
        assert exc_info.value.status_code == 401


# ── Endpoint Integration Tests ───────────────────────────────────


def _make_test_app() -> FastAPI:
    """Create a minimal FastAPI app with a protected endpoint."""
    test_app = FastAPI()

    @test_app.get("/protected")
    async def protected(admin: str = Depends(require_admin)):
        return {"user": admin}

    @test_app.get("/public")
    async def public():
        return {"status": "ok"}

    return test_app


class TestJWTEndpointIntegration:
    """Integration tests for JWT auth on endpoints."""

    def test_protected_endpoint_requires_auth(self, monkeypatch):
        """Protected endpoint returns 401 without token."""
        monkeypatch.setenv("GUHMM_JWT_SECRET", "test-secret")
        monkeypatch.setenv("GUHMM_ENV", "production")
        client = TestClient(_make_test_app())
        r = client.get("/protected")
        assert r.status_code == 401

    def test_protected_endpoint_with_valid_admin_token(self, monkeypatch):
        """Protected endpoint accepts valid admin JWT."""
        monkeypatch.setenv("GUHMM_JWT_SECRET", "test-secret")
        monkeypatch.setenv("GUHMM_ENV", "production")
        token = create_admin_token("test-secret", subject="aftab")
        client = TestClient(_make_test_app())
        r = client.get("/protected", headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 200
        assert r.json()["user"] == "aftab"

    def test_protected_endpoint_wrong_secret_rejected(self, monkeypatch):
        """Token signed with different secret is rejected."""
        monkeypatch.setenv("GUHMM_JWT_SECRET", "server-secret")
        monkeypatch.setenv("GUHMM_ENV", "production")
        token = create_admin_token("different-secret")
        client = TestClient(_make_test_app())
        r = client.get("/protected", headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 401

    def test_protected_endpoint_non_admin_rejected(self, monkeypatch):
        """Token without admin role is rejected with 403."""
        import jwt as pyjwt
        monkeypatch.setenv("GUHMM_JWT_SECRET", "test-secret")
        monkeypatch.setenv("GUHMM_ENV", "production")
        token = pyjwt.encode(
            {"sub": "reader", "role": "viewer"},
            "test-secret",
            algorithm="HS256",
        )
        client = TestClient(_make_test_app())
        r = client.get("/protected", headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 403
        assert "Admin role required" in r.json()["detail"]

    def test_localhost_dev_bypass(self, monkeypatch):
        """Localhost in dev mode bypasses JWT requirement."""
        monkeypatch.setenv("GUHMM_ENV", "development")
        monkeypatch.delenv("GUHMM_JWT_SECRET", raising=False)
        client = TestClient(_make_test_app())
        r = client.get("/protected")
        assert r.status_code == 200
        assert r.json()["user"] == "localhost-dev"

    def test_localhost_production_requires_auth(self, monkeypatch):
        """Localhost in production mode still requires JWT."""
        monkeypatch.setenv("GUHMM_JWT_SECRET", "prod-secret")
        monkeypatch.setenv("GUHMM_ENV", "production")
        client = TestClient(_make_test_app())
        r = client.get("/protected")
        assert r.status_code == 401

    def test_missing_secret_503(self, monkeypatch):
        """Missing GUHMM_JWT_SECRET returns 503 (fail-closed)."""
        monkeypatch.delenv("GUHMM_JWT_SECRET", raising=False)
        monkeypatch.setenv("GUHMM_ENV", "production")
        token = create_admin_token("any-secret")
        client = TestClient(_make_test_app())
        r = client.get("/protected", headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 503
        assert "JWT secret not configured" in r.json()["detail"]

    def test_public_endpoint_unaffected(self, monkeypatch):
        """Endpoints without require_admin work without auth."""
        monkeypatch.setenv("GUHMM_ENV", "production")
        client = TestClient(_make_test_app())
        r = client.get("/public")
        assert r.status_code == 200
