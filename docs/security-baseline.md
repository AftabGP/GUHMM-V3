# GUHMM V3 — Security Baseline

## Threat Model

V3 introduces live data fetching from external APIs, institution-level position data aggregation, and potential non-localhost API access. This expands the attack surface beyond V2's local-only research tool.

### Assets to Protect

| Asset | Classification | Threat |
|-------|---------------|--------|
| Julia engine source code | Crown jewel IP | Reverse engineering, code theft |
| Aggregated institution positions | Competitive intelligence | Unauthorized access, data exfiltration |
| Simulation parameters/calibration | Trade secret | Model extraction via API probing |
| Commercial client outputs | Client-restricted | Watermark reversal, cross-client leakage |
| API keys (FRED, UK CH) | Credentials | Credential theft, API abuse |
| Database contents | Internal | SQL injection, unauthorized queries |

### Threat Actors

1. **Opportunistic:** Automated scanners probing exposed ports/endpoints
2. **Competitive:** Rival quant firms attempting model extraction via differential analysis
3. **Academic:** Unauthorized access to pre-publication results
4. **Insider:** Unauthorized data export by future team members

## Security Requirements

### Authentication (CRITICAL — Sprint 50)

**Current state:** No authentication on 89 FastAPI endpoints. CORS restricts to localhost.

**Required:**
- JWT authentication with `python-jose` or `PyJWT`
- Role-based access: `admin` (PI), `analyst` (read Layer 2), `client` (read Layer 3b only)
- `X-Client-Id` header replaced by JWT `sub` claim for audit logging
- Rate limiting keyed to authenticated identity, not spoofable header
- Session timeout: 1 hour for analyst, 8 hours for admin

**Gate:** No non-localhost deployment until JWT is operational.

### Julia Bridge Input Sanitization (HIGH — Sprint 50)

**Current state:** `julia_bridge.py:252` constructs Julia code via f-string with `jl.seval()`. Parameters validated by type but not by whitelist.

**Required:**
- Parameter names validated against frozen allowlist (BOOLEAN_PARAMS + numeric fields)
- Parameter values bounded: `assert bounds[key][0] <= value <= bounds[key][1]`
- String parameters (shock_profile_name) validated against frozen enum
- Input length limits: no parameter string > 50 characters
- No user-supplied strings ever reach `jl.seval()` — only validated numerics and enum lookups

### Watermark Key Management (HIGH — Sprint 50)

**Current state:** `api/routes/commercial.py:42` hardcodes placeholder watermark key.

**Required:**
- Load from `GUHMM_WATERMARK_KEY` environment variable
- Minimum 256-bit key (32 bytes)
- Fail-closed: if env var not set, commercial endpoints return 503
- Key rotation mechanism: timestamp-based key versioning

### Docker Security (MEDIUM — Sprint 50)

**Current state:** `Dockerfile.engine` copies full Julia source into image.

**Required:**
- Multi-stage build: compile stage → runtime stage (only precompiled sysimage)
- Base images pinned to SHA256 digest (not just version tag)
- No `engine/src/` in final image — only compiled artifacts
- Non-root user in all containers
- Network isolation: only frontend → API → DB (no direct DB port exposure)
- Health check endpoints for orchestrator

### Database TLS (MEDIUM — Sprint 50)

**Current state:** PostgreSQL and Neo4j connections are plaintext.

**Required:**
- `sslmode=require` on all PostgreSQL connections
- Encrypted bolt (`bolt+s://`) for Neo4j connections
- Database credentials via Docker secrets (not environment variables in compose)
- Connection pooling with `asyncpg` for production (psycopg2 for development)

### Data Fetcher Security (MEDIUM — Sprint 50-52)

**Current state:** V3 fetchers not yet implemented.

**Required for all institution fetchers:**
- HTTPS-only connections to all external APIs
- Response validation: check Content-Type, response size limits (max 50MB per response)
- Rate limiting per source (respect SEC 10/sec, FRED 120/min, IMF 10/5sec)
- User-Agent header per SEC requirement: `GUHMM/3.0 aftab@example.com`
- No raw filing content in logs (may contain PII in officer/director sections)
- SHA-256 hash of every downloaded document stored in filing_metadata
- Retry with exponential backoff (max 3 retries, 429 handling)

### External API Key Management (LOW — Already Solid)

- FRED API key: via `FRED_API_KEY` env var, loaded by `op run`
- UK Companies House: via `UK_CH_API_KEY` env var, loaded by `op run`
- No keys in source code, no `.env` files committed
- Exception tracebacks sanitized to prevent key leakage in logs

## Audit Findings from V2 (Sprint 49 Assessment)

| Severity | Finding | File | Status |
|----------|---------|------|--------|
| CRITICAL | Julia bridge f-string code construction | calibration/julia_bridge.py:252 | Fix in Sprint 50 |
| HIGH | Hardcoded watermark key placeholder | api/routes/commercial.py:42 | Fix in Sprint 50 |
| HIGH | No authentication on 89 API endpoints | api/main.py:39-99 | Fix in Sprint 50 |
| HIGH | No TLS on database connections | api/deps.py:24-28 | Fix in Sprint 50 |
| MEDIUM | FRED API key potential traceback exposure | macro/fred_fetcher.py:42-46 | Fix in Sprint 50 |
| MEDIUM | Docker images not pinned to digest | Dockerfile.* | Fix in Sprint 50 |
| MEDIUM | Julia source bundled in Docker image | Dockerfile.engine:10-11 | Fix in Sprint 50 |
| MEDIUM | CORS POST without CSRF protection | api/main.py:46-52 | Fix in Sprint 50 |
| LOW | In-memory rate limiter lost on restart | middleware/rate_limiter.py | Fix pre-production |

## Confirmed Secure Practices (Carry Forward from V2)

- Parameterized SQL queries throughout (psycopg2 `%s` placeholders)
- Comprehensive .gitignore (.env, secrets/, *.local.*)
- Input validation regex on graph/network API filters
- Structured audit logging with suspicious pattern detection
- Differential privacy Laplace mechanism on commercial outputs
- SHA-256 + RFC 3161 tamper-evident evidence chain
- 1Password `op run` for all credential management

## Implementation Timeline

| Sprint | Security Deliverable |
|--------|---------------------|
| 49 | This document (threat model + requirements) |
| 50 | JWT auth, Julia bridge sanitization, watermark key env var, Docker multi-stage, TLS |
| 51 | Fetcher input validation, rate limiting per source |
| 52 | Redis rate limiter, CSRF tokens on POST endpoints |
| Pre-production | Full penetration test, dependency audit (pip-audit, npm audit) |
