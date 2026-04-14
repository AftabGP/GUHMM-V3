-- Sprint 41: Calibration tracking tables
-- Tracks every calibration attempt and accuracy evaluation result

-- Calibration runs — every Black-it / manual calibration attempt
CREATE TABLE IF NOT EXISTS calibration_runs (
    calibration_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    run_id UUID REFERENCES simulation_runs(run_id) ON DELETE SET NULL,
    crisis_episode TEXT NOT NULL,
    method TEXT NOT NULL CHECK (method IN ('blackit', 'random_search', 'manual', 'grid')),
    n_evaluations INT,
    best_loss DOUBLE PRECISION,
    best_params JSONB,
    target_series JSONB,
    training_window TEXT,
    wall_clock_seconds DOUBLE PRECISION,
    notes TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_calibration_runs_episode
    ON calibration_runs (crisis_episode);
CREATE INDEX IF NOT EXISTS idx_calibration_runs_created
    ON calibration_runs (created_at DESC);

-- Accuracy evaluations — stores computed AUROC results
CREATE TABLE IF NOT EXISTS accuracy_evaluations (
    evaluation_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    evaluation_type TEXT NOT NULL CHECK (evaluation_type IN (
        'expanding_window', 'full_sample', 'ablation', 'benchmark_only'
    )),
    model TEXT NOT NULL,
    auroc DOUBLE PRECISION,
    ci_lower DOUBLE PRECISION,
    ci_upper DOUBLE PRECISION,
    n_episodes INT,
    delong_z DOUBLE PRECISION,
    delong_p DOUBLE PRECISION,
    data_source TEXT NOT NULL DEFAULT 'real' CHECK (data_source IN ('real', 'synthetic', 'partial')),
    metadata JSONB,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_accuracy_evaluations_model
    ON accuracy_evaluations (model);
CREATE INDEX IF NOT EXISTS idx_accuracy_evaluations_type
    ON accuracy_evaluations (evaluation_type);

-- Sprint 42: Crisis-specific calibration runs
-- Each row stores one Black-it calibration for a specific crisis episode
-- with explicit observed vs simulated GDP decline for honest comparison
CREATE TABLE IF NOT EXISTS crisis_calibration_runs (
    id SERIAL PRIMARY KEY,
    crisis_id VARCHAR(50) NOT NULL,
    calibration_date TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    best_params JSONB NOT NULL,
    best_loss FLOAT8 NOT NULL,
    n_evaluations INT NOT NULL,
    observed_gdp_decline FLOAT8,
    simulated_gdp_decline FLOAT8,
    training_window_start DATE,
    training_window_end DATE,
    validation_window_start DATE,
    validation_window_end DATE,
    method VARCHAR(50) DEFAULT 'blackit',
    git_commit VARCHAR(40),
    notes TEXT
);

CREATE INDEX IF NOT EXISTS idx_crisis_calibration_crisis_id
    ON crisis_calibration_runs (crisis_id);
CREATE INDEX IF NOT EXISTS idx_crisis_calibration_date
    ON crisis_calibration_runs (calibration_date DESC);
