-- Audit log DDL — Sprint 35.
-- Append-only audit logging for GUHMM commercial API.
-- SOC 2 TSC compliance: structured logging, tamper-evident records.

-- Main audit log table (append-only)
CREATE TABLE IF NOT EXISTS audit_log (
    id              BIGSERIAL PRIMARY KEY,
    timestamp_utc   TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    client_id       TEXT NOT NULL,
    endpoint        TEXT NOT NULL,
    method          TEXT NOT NULL DEFAULT 'GET',
    params_hash     TEXT,
    response_size   INTEGER DEFAULT 0,
    latency_ms      DOUBLE PRECISION DEFAULT 0.0,
    status_code     INTEGER NOT NULL,
    rate_limit_remaining INTEGER,
    watermark_id    TEXT,
    suspicious      BOOLEAN DEFAULT FALSE,
    suspicious_reason TEXT
);

-- Indexes for query patterns
CREATE INDEX IF NOT EXISTS idx_audit_log_client_id
    ON audit_log (client_id);

CREATE INDEX IF NOT EXISTS idx_audit_log_timestamp
    ON audit_log (timestamp_utc DESC);

CREATE INDEX IF NOT EXISTS idx_audit_log_endpoint
    ON audit_log (endpoint);

CREATE INDEX IF NOT EXISTS idx_audit_log_suspicious
    ON audit_log (suspicious) WHERE suspicious = TRUE;

-- Suspicious pattern detection view
-- Flags clients with >20 requests in 5 minutes to the same endpoint
CREATE OR REPLACE VIEW audit_suspicious_patterns AS
SELECT
    client_id,
    endpoint,
    COUNT(*) AS request_count,
    MIN(timestamp_utc) AS window_start,
    MAX(timestamp_utc) AS window_end,
    EXTRACT(EPOCH FROM MAX(timestamp_utc) - MIN(timestamp_utc)) AS window_seconds
FROM audit_log
WHERE timestamp_utc > NOW() - INTERVAL '5 minutes'
GROUP BY client_id, endpoint
HAVING COUNT(*) > 20
ORDER BY request_count DESC;

-- Comment on table
COMMENT ON TABLE audit_log IS 'Append-only audit log for GUHMM API — Sprint 35, SOC 2 TSC compliance';
