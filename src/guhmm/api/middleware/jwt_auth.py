"""JWT authentication middleware — Sprint 50 security hardening.

Minimal admin-only JWT auth for sensitive endpoints.
- Protects: POST endpoints, commercial routes, calibration routes
- Bypasses: GET /api/v1/health, localhost in dev mode
- Env var: GUHMM_JWT_SECRET (required in production)
- Algorithm: HS256

Usage:
    from guhmm.api.middleware.jwt_auth import require_admin

    @router.post("/protected")
    async def protected_endpoint(admin: str = Depends(require_admin)):
        ...
"""

from __future__ import annotations

import logging
import os
from typing import Optional

import jwt
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

logger = logging.getLogger(__name__)

_bearer_scheme = HTTPBearer(auto_error=False)

# Env var for JWT secret — fail-closed if missing in production
_JWT_ALGORITHM = "HS256"


def _get_jwt_secret() -> str:
    """Load JWT secret from environment.

    Returns:
        The JWT secret string.

    Raises:
        HTTPException: 503 if GUHMM_JWT_SECRET is not set and not in dev mode.
    """
    secret = os.environ.get("GUHMM_JWT_SECRET")
    if not secret:
        raise HTTPException(
            status_code=503,
            detail="JWT secret not configured. Set GUHMM_JWT_SECRET env var.",
        )
    return secret


def _is_dev_localhost(request: Request) -> bool:
    """Check if request is from localhost in development mode."""
    if os.environ.get("GUHMM_ENV", "development") != "development":
        return False
    client_host = request.client.host if request.client else None
    return client_host in ("127.0.0.1", "::1", "localhost", "testclient")


def create_admin_token(secret: str, subject: str = "admin") -> str:
    """Create a JWT token with admin role.

    Args:
        secret: The JWT signing secret.
        subject: Token subject (default: "admin").

    Returns:
        Encoded JWT string.
    """
    payload = {
        "sub": subject,
        "role": "admin",
    }
    return jwt.encode(payload, secret, algorithm=_JWT_ALGORITHM)


def verify_token(token: str, secret: str) -> dict:
    """Verify and decode a JWT token.

    Args:
        token: The encoded JWT string.
        secret: The JWT signing secret.

    Returns:
        Decoded payload dict.

    Raises:
        HTTPException: 401 if token is invalid or expired.
    """
    try:
        payload = jwt.decode(token, secret, algorithms=[_JWT_ALGORITHM])
        return payload
    except jwt.InvalidTokenError as exc:
        raise HTTPException(
            status_code=401,
            detail=f"Invalid token: {exc}",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc


async def require_admin(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_bearer_scheme),
) -> str:
    """FastAPI dependency that requires admin JWT for sensitive endpoints.

    Localhost bypass: In development mode (GUHMM_ENV != "production"),
    requests from 127.0.0.1/::1 are allowed without a token.

    Args:
        request: The incoming request.
        credentials: Bearer token from Authorization header.

    Returns:
        The subject (sub) from the JWT payload.

    Raises:
        HTTPException: 401 if not authenticated, 403 if not admin.
    """
    # Dev localhost bypass
    if _is_dev_localhost(request):
        return "localhost-dev"

    if credentials is None:
        raise HTTPException(
            status_code=401,
            detail="Authorization header required",
            headers={"WWW-Authenticate": "Bearer"},
        )

    secret = _get_jwt_secret()
    payload = verify_token(credentials.credentials, secret)

    # Check admin role
    role = payload.get("role")
    if role != "admin":
        raise HTTPException(
            status_code=403,
            detail=f"Admin role required, got '{role}'",
        )

    return payload.get("sub", "unknown")
