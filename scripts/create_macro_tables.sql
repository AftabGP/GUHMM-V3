-- Macro data pipeline tables — Sprint 30
-- Stores time series from FRED, BIS, ECB, IMF, Yahoo Finance for calibration.
-- All data is free/public. No Bloomberg or paid terminal required.

CREATE TABLE IF NOT EXISTS macro_series (
    id BIGSERIAL PRIMARY KEY,
    series_id TEXT NOT NULL,           -- e.g., 'FRED:GDPC1', 'BIS:CREDIT_GAP_US'
    source TEXT NOT NULL,              -- 'fred', 'bis', 'ecb', 'imf', 'yahoo'
    country TEXT,                      -- ISO 3166-1 alpha-2 (US, GB, DE, JP, etc.)
    date DATE NOT NULL,
    value DOUBLE PRECISION NOT NULL,
    unit TEXT,                         -- 'pct', 'bps', 'usd_bn', 'index', etc.
    frequency TEXT DEFAULT 'quarterly',-- 'daily', 'monthly', 'quarterly', 'annual'
    vintage_date DATE,                 -- when data was downloaded (revisions matter)
    created_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE (series_id, date, vintage_date)
);

CREATE INDEX IF NOT EXISTS idx_macro_series_source ON macro_series (source);
CREATE INDEX IF NOT EXISTS idx_macro_series_country ON macro_series (country);
CREATE INDEX IF NOT EXISTS idx_macro_series_date ON macro_series (date);
CREATE INDEX IF NOT EXISTS idx_macro_series_id ON macro_series (series_id);

-- Regime classifications per country per quarter
CREATE TABLE IF NOT EXISTS regime_classifications (
    id BIGSERIAL PRIMARY KEY,
    country TEXT NOT NULL,
    date DATE NOT NULL,
    gdp_growth_regime TEXT NOT NULL,   -- 'contraction', 'low_growth', 'high_growth'
    inflation_regime TEXT NOT NULL,    -- 'deflation', 'low_inflation', 'high_inflation'
    credit_regime TEXT NOT NULL,       -- 'deleveraging', 'moderate_credit', 'credit_boom'
    composite_regime TEXT NOT NULL,    -- '000' through '222' (3^3 = 27 states)
    created_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE (country, date)
);

CREATE INDEX IF NOT EXISTS idx_regime_country ON regime_classifications (country);
CREATE INDEX IF NOT EXISTS idx_regime_date ON regime_classifications (date);
