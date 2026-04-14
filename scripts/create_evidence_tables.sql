-- GUHMM V2 — Simulation Evidence System Schema (Sprint 29)
-- Four-layer evidence architecture: Engine Record, Analysis, Views, Registry
-- Run with: psql -d guhmm_v2 -f scripts/create_evidence_tables.sql

BEGIN;

-- ══════════════════════════════════════════════════════════════
-- Layer 4: Chronological Registry — one row per simulation run
-- ══════════════════════════════════════════════════════════════

CREATE TABLE IF NOT EXISTS simulation_runs (
    run_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    timestamp_utc TIMESTAMPTZ NOT NULL DEFAULT now(),
    run_type VARCHAR(20) NOT NULL,
    validation_id VARCHAR(20),
    iteration_number INT,
    previous_run_id UUID REFERENCES simulation_runs(run_id),
    trigger_reason VARCHAR(50),
    result_status VARCHAR(20),
    git_commit VARCHAR(40),
    julia_version VARCHAR(20),
    seed INT,
    quarters INT,
    n_countries INT,
    n_scenarios INT,
    n_replications INT,
    wall_clock_seconds FLOAT,
    sha256_hash VARCHAR(64) NOT NULL,
    config_json JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_simulation_runs_timestamp
    ON simulation_runs(timestamp_utc);
CREATE INDEX IF NOT EXISTS idx_simulation_runs_validation
    ON simulation_runs(validation_id);
CREATE INDEX IF NOT EXISTS idx_simulation_runs_type
    ON simulation_runs(run_type);

-- ══════════════════════════════════════════════════════════════
-- Layer 1: Engine Record — full agent state per quarter
-- TimescaleDB hypertable for time-series queries
-- ══════════════════════════════════════════════════════════════

CREATE TABLE IF NOT EXISTS simulation_engine_state (
    run_id UUID NOT NULL REFERENCES simulation_runs(run_id),
    quarter INT NOT NULL,
    agent_type VARCHAR(30) NOT NULL,
    agent_id VARCHAR(20) NOT NULL DEFAULT 'aggregate',
    state_json JSONB NOT NULL,
    PRIMARY KEY (run_id, quarter, agent_type, agent_id)
);

-- TimescaleDB hypertable (requires extension; skip gracefully if not available)
DO $$
BEGIN
    PERFORM create_hypertable('simulation_engine_state', by_range('quarter', 20));
EXCEPTION WHEN OTHERS THEN
    RAISE NOTICE 'TimescaleDB hypertable creation skipped: %', SQLERRM;
END $$;

-- ══════════════════════════════════════════════════════════════
-- Layer 1: Event Log — stress triggers, forced sales, regime changes
-- ══════════════════════════════════════════════════════════════

CREATE TABLE IF NOT EXISTS simulation_events (
    event_id BIGSERIAL PRIMARY KEY,
    run_id UUID NOT NULL REFERENCES simulation_runs(run_id),
    quarter INT NOT NULL,
    event_type VARCHAR(50) NOT NULL,
    agent_type VARCHAR(30),
    agent_id VARCHAR(20),
    details JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_events_run
    ON simulation_events(run_id, quarter);

-- ══════════════════════════════════════════════════════════════
-- Layer 2: Analysis Summary — derived metrics per run
-- ══════════════════════════════════════════════════════════════

CREATE TABLE IF NOT EXISTS simulation_analysis (
    run_id UUID PRIMARY KEY REFERENCES simulation_runs(run_id),
    time_series_json JSONB NOT NULL,
    final_state_json JSONB NOT NULL,
    statistical_tests_json JSONB,
    sfc_all_passed BOOLEAN NOT NULL,
    sfc_max_imbalance FLOAT NOT NULL,
    ledger_entry_count INT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ══════════════════════════════════════════════════════════════
-- Layer 2: Monte Carlo Distributions — per scenario per metric
-- ══════════════════════════════════════════════════════════════

CREATE TABLE IF NOT EXISTS simulation_distributions (
    run_id UUID NOT NULL REFERENCES simulation_runs(run_id),
    scenario_name VARCHAR(50) NOT NULL,
    metric_name VARCHAR(50) NOT NULL,
    values_json JSONB NOT NULL,
    mean FLOAT,
    std FLOAT,
    ci_lower FLOAT,
    ci_upper FLOAT,
    PRIMARY KEY (run_id, scenario_name, metric_name)
);

-- ══════════════════════════════════════════════════════════════
-- Layer 2: Calibration Provenance — parameter source chain
-- ══════════════════════════════════════════════════════════════

CREATE TABLE IF NOT EXISTS simulation_provenance (
    provenance_id BIGSERIAL PRIMARY KEY,
    run_id UUID NOT NULL REFERENCES simulation_runs(run_id),
    parameter_name VARCHAR(100) NOT NULL,
    parameter_value FLOAT NOT NULL,
    source_type VARCHAR(30),
    source_reference TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_provenance_run
    ON simulation_provenance(run_id);

-- ══════════════════════════════════════════════════════════════
-- Layer 2: Benchmark Comparisons — GUHMM vs DSGE/VAR/observed
-- ══════════════════════════════════════════════════════════════

CREATE TABLE IF NOT EXISTS simulation_benchmarks (
    benchmark_id BIGSERIAL PRIMARY KEY,
    run_id UUID NOT NULL REFERENCES simulation_runs(run_id),
    benchmark_model VARCHAR(50) NOT NULL,
    metric_name VARCHAR(50) NOT NULL,
    guhmm_value FLOAT,
    benchmark_value FLOAT,
    difference FLOAT,
    source_reference TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_benchmarks_run
    ON simulation_benchmarks(run_id);

COMMIT;
