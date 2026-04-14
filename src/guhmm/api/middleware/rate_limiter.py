"""Sliding window rate limiter — OWASP API4:2023 compliance.

Per-client request tracking with configurable limits per endpoint category.
Standard endpoints: 100/hr. Counterfactual/scenario endpoints: 10/hr.

References:
    OWASP (2023) "API4:2023 — Unrestricted Resource Consumption"
    Cloudflare (2021) "How rate limiting works" — sliding window counter algorithm
"""

import time
from collections import defaultdict
from dataclasses import dataclass, field
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response


# Endpoints with tighter rate limits (prevent differential analysis / boundary probing)
RESTRICTED_ENDPOINTS: set[str] = {
    "/api/v1/simulation/counterfactual",
    "/api/v1/commercial/scenario",
    "/api/v1/validation/campaign",
    "/api/v1/ml/surrogate/predict",
}

# Default limits
DEFAULT_LIMIT: int = 100       # requests per hour (standard)
RESTRICTED_LIMIT: int = 10    # requests per hour (counterfactual/scenario)
WINDOW_SECONDS: int = 3600    # 1 hour sliding window

# Module-level reference for test cleanup
_active_windows: list[dict] = []


def reset_rate_limiter() -> None:
    """Clear all rate limiter state. Used by test fixtures."""
    for w in _active_windows:
        w.clear()


@dataclass
class ClientWindow:
    """Sliding window request tracker for a single client+category."""

    timestamps: list[float] = field(default_factory=list)

    def count_in_window(self, now: float, window: int = WINDOW_SECONDS) -> int:
        """Count requests within the sliding window, pruning expired entries."""
        cutoff = now - window
        self.timestamps = [t for t in self.timestamps if t > cutoff]
        return len(self.timestamps)

    def record(self, now: float) -> None:
        """Record a new request timestamp."""
        self.timestamps.append(now)


class RateLimiterMiddleware(BaseHTTPMiddleware):
    """Per-client sliding window rate limiter.

    Client identification: X-Client-Id header, falling back to remote IP.
    Returns HTTP 429 with standard rate limit headers when exceeded.
    """

    def __init__(
        self,
        app,
        default_limit: int = DEFAULT_LIMIT,
        restricted_limit: int = RESTRICTED_LIMIT,
        window_seconds: int = WINDOW_SECONDS,
    ):
        super().__init__(app)
        self.default_limit = default_limit
        self.restricted_limit = restricted_limit
        self.window_seconds = window_seconds
        # client_id -> category -> ClientWindow
        self._windows: dict[str, dict[str, ClientWindow]] = defaultdict(
            lambda: defaultdict(ClientWindow)
        )
        _active_windows.append(self._windows)

    def _get_client_id(self, request: Request) -> str:
        """Extract client identifier from header or IP."""
        client_id = request.headers.get("x-client-id")
        if client_id:
            return client_id
        # Fallback to remote address
        if request.client:
            return request.client.host
        return "unknown"

    def _get_category(self, path: str) -> str:
        """Categorize endpoint for rate limit selection."""
        for restricted in RESTRICTED_ENDPOINTS:
            if path.startswith(restricted):
                return "restricted"
        return "standard"

    def _get_limit(self, category: str) -> int:
        """Get the rate limit for a category."""
        if category == "restricted":
            return self.restricted_limit
        return self.default_limit

    async def dispatch(self, request: Request, call_next) -> Response:
        """Check rate limit before forwarding request."""
        path = request.url.path

        # Skip rate limiting for health endpoint
        if path == "/api/v1/health":
            return await call_next(request)

        client_id = self._get_client_id(request)
        category = self._get_category(path)
        limit = self._get_limit(category)
        now = time.time()

        window = self._windows[client_id][category]
        current_count = window.count_in_window(now, self.window_seconds)

        if current_count >= limit:
            # Calculate retry-after from oldest request in window
            retry_after = int(
                self.window_seconds - (now - window.timestamps[0])
            ) if window.timestamps else self.window_seconds

            return JSONResponse(
                status_code=429,
                content={
                    "detail": "Rate limit exceeded",
                    "limit": limit,
                    "window_seconds": self.window_seconds,
                    "retry_after": max(1, retry_after),
                },
                headers={
                    "X-RateLimit-Limit": str(limit),
                    "X-RateLimit-Remaining": "0",
                    "Retry-After": str(max(1, retry_after)),
                },
            )

        # Record request and proceed
        window.record(now)
        remaining = limit - current_count - 1

        response = await call_next(request)

        # Add rate limit headers to successful responses
        response.headers["X-RateLimit-Limit"] = str(limit)
        response.headers["X-RateLimit-Remaining"] = str(max(0, remaining))

        return response
