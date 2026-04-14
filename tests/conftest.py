"""Shared test fixtures — Sprint 35.

Resets middleware state between test functions to prevent cross-test interference.
The rate limiter and audit logger use in-memory state that persists across
TestClient instances sharing the same app.
"""

import pytest

from guhmm.api.middleware.rate_limiter import reset_rate_limiter
from guhmm.api.middleware.audit_logger import reset_audit_logger


@pytest.fixture(autouse=True)
def _reset_middleware_state():
    """Reset rate limiter and audit logger state before each test."""
    reset_rate_limiter()
    reset_audit_logger()
    yield
    reset_rate_limiter()
    reset_audit_logger()
