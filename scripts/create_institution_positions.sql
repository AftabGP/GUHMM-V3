-- GUHMM V3 — Institution Positions Schema
-- Sprint 49: Live ontology time-varying position data
-- Sits alongside V2 evidence tables (create_evidence_tables.sql) and macro tables (create_macro_tables.sql)

-- Requires TimescaleDB extension (already created by V2 schema)

BEGIN;

-- ============================================================
-- institution_positions: time-varying balance sheet / regulatory data
-- One row per institution per field per reporting period per vintage
-- ============================================================
CREATE TABLE IF NOT EXISTS institution_positions (
    time            TIMESTAMPTZ NOT NULL,       -- Reporting period end date
    institution_id  UUID NOT NULL,              -- FK to institutions(id) from V2 ontology
    source          TEXT NOT NULL,              -- 'edgar', 'ffiec', 'eba', 'dfast', 'bis', 'imf', 'dtcc', 'manual'
    filing_id       TEXT,                       -- Reference to filing_metadata.filing_id
    field_name      TEXT NOT NULL,              -- 'cet1_ratio', 'total_assets', 'rwa', 'npl_ratio', etc.
    field_value     DOUBLE PRECISION NOT NULL,
    unit            TEXT,                       -- 'pct', 'usd_mn', 'eur_mn', 'ratio', 'count'
    vintage         TIMESTAMPTZ NOT NULL,       -- When data was fetched (revisions matter)
    sha256          TEXT,                       -- Integrity hash of source document
    PRIMARY KEY (time, institution_id, field_name, vintage)
);

-- Convert to hypertable for time-series performance
SELECT create_hypertable('institution_positions', by_range('time'), if_not_exists => TRUE);

-- Index for common query patterns
CREATE INDEX IF NOT EXISTS idx_ip_institution_time
    ON institution_positions (institution_id, time DESC);

CREATE INDEX IF NOT EXISTS idx_ip_source
    ON institution_positions (source, time DESC);

CREATE INDEX IF NOT EXISTS idx_ip_field_name
    ON institution_positions (field_name, time DESC);

-- ============================================================
-- filing_metadata: provenance for every regulatory filing ingested
-- ============================================================
CREATE TABLE IF NOT EXISTS filing_metadata (
    filing_id       TEXT PRIMARY KEY,           -- Source-specific ID (EDGAR accession, FFIEC RSSD+period, EBA LEI+date)
    institution_id  UUID NOT NULL,              -- FK to institutions(id)
    source          TEXT NOT NULL,              -- 'edgar', 'ffiec', 'eba', 'dfast', 'bis', 'isda', 'uk_ch'
    filing_type     TEXT NOT NULL,              -- '10-K', '10-Q', 'Y-9C', 'COREP', 'Pillar3', 'DFAST', 'Transparency'
    period_end      DATE NOT NULL,              -- Reporting period end
    filed_date      DATE,                       -- Date filed with regulator
    url             TEXT,                       -- Source URL for retrieval
    raw_path        TEXT,                       -- Local path to raw filing (gitignored)
    parsed_at       TIMESTAMPTZ,               -- When parsing completed
    sha256          TEXT NOT NULL,              -- SHA-256 of source document content
    parser_version  TEXT,                       -- Version of parser used (for reproducibility)
    field_count     INTEGER,                    -- Number of fields extracted
    UNIQUE (institution_id, source, filing_type, period_end)
);

CREATE INDEX IF NOT EXISTS idx_fm_institution
    ON filing_metadata (institution_id, period_end DESC);

CREATE INDEX IF NOT EXISTS idx_fm_source_type
    ON filing_metadata (source, filing_type, period_end DESC);

-- ============================================================
-- data_lineage: extraction audit trail (which parser, what confidence)
-- ============================================================
CREATE TABLE IF NOT EXISTS data_lineage (
    lineage_id          BIGSERIAL PRIMARY KEY,
    institution_id      UUID NOT NULL,
    field_name          TEXT NOT NULL,
    time                TIMESTAMPTZ NOT NULL,
    source_filing       TEXT REFERENCES filing_metadata(filing_id),
    extraction_method   TEXT NOT NULL,           -- 'xbrl_api', 'edgartools', 'arelle', 'pdfplumber', 'claude_api', 'manual'
    confidence          FLOAT,                   -- 0.0-1.0 extraction confidence
    xbrl_concept        TEXT,                    -- Original XBRL concept name (e.g., 'us-gaap:Assets')
    ffiec_mdrm          TEXT,                    -- FFIEC MDRM code (e.g., 'RCFD2170')
    notes               TEXT,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_dl_institution_field
    ON data_lineage (institution_id, field_name, time DESC);

-- ============================================================
-- field_dictionary: canonical field definitions and source mappings
-- ============================================================
CREATE TABLE IF NOT EXISTS field_dictionary (
    field_name      TEXT PRIMARY KEY,           -- Canonical name used in institution_positions
    display_name    TEXT NOT NULL,              -- Human-readable label
    category        TEXT NOT NULL,              -- 'capital', 'assets', 'liabilities', 'income', 'risk', 'liquidity'
    unit            TEXT NOT NULL,              -- Default unit
    description     TEXT,
    edgar_concept   TEXT,                       -- us-gaap XBRL concept mapping
    ffiec_mdrm      TEXT,                       -- FFIEC MDRM code mapping
    eba_template    TEXT,                       -- EBA template/row/column mapping
    dfast_field     TEXT,                       -- DFAST CSV field name
    julia_field     TEXT                        -- Corresponding Julia SimulationConfig or agent field
);

-- Seed with critical fields for G-SIB initialization
INSERT INTO field_dictionary (field_name, display_name, category, unit, description, edgar_concept, ffiec_mdrm, julia_field)
VALUES
    ('total_assets', 'Total Assets', 'assets', 'usd_mn', 'Total consolidated assets', 'us-gaap:Assets', 'RCFD2170', NULL),
    ('total_liabilities', 'Total Liabilities', 'liabilities', 'usd_mn', 'Total consolidated liabilities', 'us-gaap:Liabilities', 'RCFD2948', NULL),
    ('stockholders_equity', 'Stockholders Equity', 'capital', 'usd_mn', 'Total stockholders equity', 'us-gaap:StockholdersEquity', 'RCFD3210', 'equity'),
    ('cet1_ratio', 'CET1 Ratio', 'capital', 'pct', 'Common Equity Tier 1 capital ratio', NULL, 'RCFAP793', 'cet1_ratio'),
    ('tier1_ratio', 'Tier 1 Capital Ratio', 'capital', 'pct', 'Tier 1 capital ratio', NULL, 'RCFAP794', NULL),
    ('total_capital_ratio', 'Total Capital Ratio', 'capital', 'pct', 'Total risk-based capital ratio', NULL, 'RCFAP795', NULL),
    ('rwa', 'Risk-Weighted Assets', 'risk', 'usd_mn', 'Total risk-weighted assets', NULL, 'RCFAA223', 'risk_weighted_assets'),
    ('leverage_ratio', 'Leverage Ratio', 'capital', 'pct', 'Tier 1 leverage ratio', NULL, 'RCFD7204', NULL),
    ('npl_ratio', 'NPL Ratio', 'risk', 'pct', 'Non-performing loans / total loans', NULL, NULL, NULL),
    ('loans_total', 'Total Loans', 'assets', 'usd_mn', 'Total loans and leases', 'us-gaap:LoansAndLeasesReceivableNetReportedAmount', 'RCFD2122', 'loans'),
    ('deposits_total', 'Total Deposits', 'liabilities', 'usd_mn', 'Total deposits', 'us-gaap:Deposits', 'RCFD2200', 'deposits'),
    ('net_income', 'Net Income', 'income', 'usd_mn', 'Net income attributable to parent', 'us-gaap:NetIncomeLoss', 'RIAD4340', NULL),
    ('interest_income', 'Interest Income', 'income', 'usd_mn', 'Total interest income', 'us-gaap:InterestAndDividendIncomeOperating', 'RIAD4107', NULL),
    ('interest_expense', 'Interest Expense', 'income', 'usd_mn', 'Total interest expense', 'us-gaap:InterestExpense', 'RIAD4073', NULL),
    ('trading_assets', 'Trading Assets', 'assets', 'usd_mn', 'Trading account assets', 'us-gaap:TradingSecurities', 'RCFD3545', NULL),
    ('derivative_notional', 'Derivative Notional', 'risk', 'usd_mn', 'Total notional of derivative contracts', NULL, 'RCFDA126', NULL),
    ('sovereign_holdings', 'Sovereign Bond Holdings', 'assets', 'usd_mn', 'Holdings of sovereign/government debt', NULL, NULL, 'sovereign_bonds'),
    ('repo_assets', 'Repo Assets', 'assets', 'usd_mn', 'Securities purchased under agreements to resell', NULL, 'RCFDB989', NULL),
    ('repo_liabilities', 'Repo Liabilities', 'liabilities', 'usd_mn', 'Securities sold under agreements to repurchase', NULL, 'RCFDB995', NULL),
    ('lcr', 'Liquidity Coverage Ratio', 'liquidity', 'pct', 'LCR ratio', NULL, NULL, 'lcr')
ON CONFLICT (field_name) DO NOTHING;

COMMIT;
