"""Structured audit logging — SOC 2 TSC compliance.

Append-only request logging with PostgreSQL persistence (fallback to Python logging).
Suspicious pattern detection: flags clients exceeding thresholds on sensitive endpoints.

References:
    OWASP "Logging Cheat Sheet" — structured logging best practices
    AICPA SOC 2 TSC (2017) — Trust Services Criteria for audit logging
"""

import hashlib
import json
import logging
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response


logger = logging.getLogger("guhmm.audit")

# Suspicious pattern thresholds
SUSPICIOUS_COUNTERFACTUAL_PER_DAY: int = 50
SUSPICIOUS_ENDPOINTS: set[str] = {
    "/api/v1/simulation/counterfactual",
    "/api/v1/commercial/scenario",
    "/api/v1/commercial/view",
}

# Module-level reference for test cleanup
_active_counters: list[dict] = []


def reset_audit_logger() -> None:
    """Clear all audit logger state. Used by test fixtures."""
    for c in _active_counters:
        c.clear()


@dataclass
class AuditRecord:
    """Structured audit log entry."""

    timestamp_utc: str
    client_id: str
    endpoint: str
    method: str
    params_hash: str
    response_size: int
    latency_ms: float
    status_code: int
    rate_limit_remaining: int | None = None
    watermark_id: str | None = None
    suspicious: bool = False
    suspicious_reason: str | None = None


class AuditLoggerMiddleware(BaseHTTPMiddleware):
    """Append-only audit logging middleware.

    Logs every API request with structured metadata. PostgreSQL persistence
    when available, Python logging fallback otherwise.
    """

    def __init__(self, app, db_connection=None):
        super().__init__(app)
        self._db = db_connection
        # In-memory counters for suspicious pattern detection
        # client_id -> {endpoint -> {date_str -> count}}
        self._daily_counts: dict[str, dict[str, dict[str, int]]] = {}
        _active_counters.append(self._daily_counts)

    def _get_client_id(self, request: Request) -> str:
        """Extract client identifier from header or IP."""
        client_id = request.headers.get("x-client-id")
        if client_id:
            return client_id
        if request.client:
            return request.client.host
        return "unknown"

    def _hash_params(self, request: Request) -> str:
        """SHA-256 hash of query parameters (privacy-preserving audit)."""
        params = str(sorted(request.query_params.items()))
        return hashlib.sha256(params.encode()).hexdigest()[:16]

    def _check_suspicious(self, client_id: str, endpoint: str) -> tuple[bool, str | None]:
        """Check if request pattern is suspicious."""
        # Only monitor sensitive endpoints
        is_sensitive = any(endpoint.startswith(ep) for ep in SUSPICIOUS_ENDPOINTS)
        if not is_sensitive:
            return False, None

        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")

        if client_id not in self._daily_counts:
            self._daily_counts[client_id] = {}
        if endpoint not in self._daily_counts[client_id]:
            self._daily_counts[client_id][endpoint] = {}

        counts = self._daily_counts[client_id][endpoint]
        count = counts.get(today, 0) + 1
        counts[today] = count

        # Prune old dates (keep last 2 days only)
        old_dates = [d for d in counts if d < today and d != today]
        for d in old_dates[:-1]:  # keep yesterday for context
            del counts[d]

        if count > SUSPICIOUS_COUNTERFACTUAL_PER_DAY:
            reason = (
                f"Client {client_id} made {count} requests to {endpoint} today "
                f"(threshold: {SUSPICIOUS_COUNTERFACTUAL_PER_DAY})"
            )
            return True, reason

        return False, None

    def _log_record(self, record: AuditRecord) -> None:
        """Persist audit record to PostgreSQL or fallback to logging."""
        record_dict = asdict(record)

        if self._db is not None:
            try:
                self._write_to_db(record_dict)
                return
            except Exception:
                logger.warning("PostgreSQL audit write failed, falling back to logging")

        # Structured logging fallback
        log_level = logging.WARNING if record.suspicious else logging.INFO
        logger.log(log_level, json.dumps(record_dict, default=str))

    def _write_to_db(self, record: dict[str, Any]) -> None:
        """Write audit record to PostgreSQL audit_log table."""
        if self._db is None:
            return

        cursor = self._db.cursor()
        cursor.execute(
            """INSERT INTO audit_log (
                timestamp_utc, client_id, endpoint, method, params_hash,
                response_size, latency_ms, status_code, rate_limit_remaining,
                watermark_id, suspicious, suspicious_reason
            ) VALUES (
                %(timestamp_utc)s, %(client_id)s, %(endpoint)s, %(method)s,
                %(params_hash)s, %(response_size)s, %(latency_ms)s,
                %(status_code)s, %(rate_limit_remaining)s, %(watermark_id)s,
                %(suspicious)s, %(suspicious_reason)s
            )""",
            record,
        )
        self._db.commit()

    async def dispatch(self, request: Request, call_next) -> Response:
        """Log request and response metadata."""
        path = request.url.path

        # Skip logging for health checks (too noisy)
        if path == "/api/v1/health":
            return await call_next(request)

        client_id = self._get_client_id(request)
        start_time = time.time()

        # Check for suspicious patterns before processing
        suspicious, suspicious_reason = self._check_suspicious(client_id, path)

        response = await call_next(request)

        latency_ms = (time.time() - start_time) * 1000

        # Extract rate limit info from response headers
        rate_limit_remaining = response.headers.get("x-ratelimit-remaining")

        # Extract watermark_id if present
        watermark_id = response.headers.get("x-watermark-id")

        # Estimate response size from content-length header
        response_size = int(response.headers.get("content-length", 0))

        record = AuditRecord(
            timestamp_utc=datetime.now(timezone.utc).isoformat(),
            client_id=client_id,
            endpoint=path,
            method=request.method,
            params_hash=self._hash_params(request),
            response_size=response_size,
            latency_ms=round(latency_ms, 2),
            status_code=response.status_code,
            rate_limit_remaining=int(rate_limit_remaining) if rate_limit_remaining else None,
            watermark_id=watermark_id,
            suspicious=suspicious,
            suspicious_reason=suspicious_reason,
        )

        self._log_record(record)

        if suspicious:
            logger.warning(f"SUSPICIOUS PATTERN: {suspicious_reason}")

        return response
