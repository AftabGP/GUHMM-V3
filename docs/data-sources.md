# GUHMM V3 — Data Source Inventory

Complete inventory of institution-level data sources for V3 Live Intelligence System.
Estimated total: ~3.2M structured bank-level observations for 29 G-SIBs + regional banks.

## Priority Tiers

### Tier 1 — Sprint 50-51 (Critical Path)

| Source | Coverage | Format | Frequency | Est. Volume | License |
|--------|----------|--------|-----------|-------------|---------|
| SEC EDGAR XBRL API | US G-SIBs (8 banks), 2009-present | Pre-parsed JSON via edgartools | Quarterly (10-K/10-Q) | 360K-720K obs | Public domain |
| FFIEC CDR | All US banks (~5,000), 1986-present | Bulk CSV download | Quarterly (Call Reports) | ~2M obs | Public domain |
| EBA Transparency Exercise | EU G-SIBs (~40 banks), 2011-present | XBRL + Excel | Annual/Semi-annual | ~100K+ obs | Public |

### Tier 2 — Sprint 51-52 (High Value)

| Source | Coverage | Format | Frequency | Est. Volume | License |
|--------|----------|--------|-----------|-------------|---------|
| Fed DFAST Results | US G-SIBs (31 banks), 2013-present | CSV/Excel | Annual (stress test) | ~145K obs | Public domain |
| BIS Consolidated Banking Statistics | Cross-border bank claims, 30+ countries | CSV/SDMX | Quarterly | ~500K+ obs | Public |
| IMF Financial Soundness Indicators | 140+ countries, ~40 indicators | JSON API | Quarterly/Annual | ~80K obs | Public |

### Tier 3 — Sprint 52+ (Supplementary)

| Source | Coverage | Format | Frequency | Est. Volume | License |
|--------|----------|--------|-----------|-------------|---------|
| DTCC Swap Data Repository | OTC derivatives (anonymized) | CSV download | Weekly | 50-100M anonymized | Public (post-2013) |
| Pillar 3 Disclosure Hub | EU bank disclosures | XBRL | Annual | TBD | Public |
| EU ESEF | EU-listed company filings | Inline XBRL | Annual | ~5K filings/yr | Public |
| UK Companies House | UK company accounts | XBRL/iXBRL | Annual | Varies | Open Government |
| ISDA Margin Survey | IM/VM industry aggregates | PDF tables | Annual | ~100 data points | Public report |

### Existing V2 Sources (Carry Forward)

| Source | Coverage | Format | Frequency | V2 Module |
|--------|----------|--------|-----------|-----------|
| FRED | US macro (GDP, rates, CPI, housing) | JSON API | Daily-Monthly | macro/fred_fetcher.py |
| BIS Statistics | Credit gaps, property prices, DSR | SDMX/CSV | Quarterly | macro/bis_fetcher.py |
| ECB SDW | Eurozone macro + monetary | SDMX | Monthly | macro/ecb_fetcher.py |
| IMF IFS | Global macro (140+ countries) | JSON API | Quarterly | macro/imf_fetcher.py |
| Yahoo Finance | VIX, S&P500, FX, commodities | REST API | Real-time | macro/yahoo_fetcher.py |

## Source Details

### SEC EDGAR (Sprint 50 — First Fetcher)

**API**: EDGAR XBRL Companion API via `edgartools` (Apache-2.0)
**Endpoint**: Pre-parsed JSON — no raw XBRL parsing needed for US filings
**Rate limit**: 10 requests/second with User-Agent header required
**User-Agent**: `GUHMM/3.0 aftab@example.com` (SEC requirement)

**Target institutions (8 US G-SIBs)**:
| Bank | CIK | Ticker | FSB Bucket |
|------|-----|--------|-----------|
| JPMorgan Chase | 0000019617 | JPM | 4 |
| Bank of America | 0000070858 | BAC | 3 |
| Citigroup | 0000831001 | C | 3 |
| Goldman Sachs | 0000886982 | GS | 2 |
| Morgan Stanley | 0000895421 | MS | 2 |
| Wells Fargo | 0000072971 | WFC | 2 |
| BNY Mellon | 0001390777 | BK | 1 |
| State Street | 0000093751 | STT | 1 |

**Key XBRL concepts**:
- `us-gaap:Assets` → total_assets
- `us-gaap:Liabilities` → total_liabilities
- `us-gaap:StockholdersEquity` → stockholders_equity
- `us-gaap:LoansAndLeasesReceivableNetReportedAmount` → loans_total
- `us-gaap:Deposits` → deposits_total
- `us-gaap:NetIncomeLoss` → net_income

**Regulatory capital** (not in standard XBRL — extracted from Pillar 3 reports):
- CET1 ratio, Tier 1 ratio, Total capital ratio
- Risk-weighted assets, Leverage ratio
- Supplementary Leverage Ratio (SLR)

### FFIEC CDR (Sprint 51)

**Endpoint**: Bulk download CSV from FFIEC CDR website
**Key reports**: Call Reports (FFIEC 031/041/051), FR Y-9C (BHC)
**Coverage**: All FDIC-insured institutions, 1986-present

**Key MDRM codes**:
| MDRM | Field | V3 field_name |
|------|-------|--------------|
| RCFD2170 | Total Assets | total_assets |
| RCFD2948 | Total Liabilities | total_liabilities |
| RCFD3210 | Total Equity Capital | stockholders_equity |
| RCFAP793 | CET1 Capital Ratio | cet1_ratio |
| RCFAP794 | Tier 1 Capital Ratio | tier1_ratio |
| RCFAP795 | Total Capital Ratio | total_capital_ratio |
| RCFAA223 | Risk-Weighted Assets | rwa |
| RCFD7204 | Tier 1 Leverage Ratio | leverage_ratio |
| RCFD2122 | Total Loans and Leases | loans_total |
| RCFD2200 | Total Deposits | deposits_total |
| RIAD4340 | Net Income | net_income |
| RCFD3545 | Trading Account Assets | trading_assets |
| RCFDA126 | Notional Amount Derivatives | derivative_notional |

### EBA Transparency Exercise (Sprint 51)

**Format**: XBRL (Pillar 3) via `arelle-release` (Apache-2.0)
**Coverage**: ~130 EU/EEA banks, biannual since 2011
**Templates**: COREP (capital), FINREP (financial), LCR, Leverage

**Target institutions (EU G-SIBs)**:
- HSBC, Barclays, BNP Paribas, Deutsche Bank, Credit Agricole
- Societe Generale, ING, Santander, UBS, Credit Suisse (now UBS)
- Unicredit, BPCE, Nordea, Standard Chartered

### Fed DFAST (Sprint 51)

**Format**: CSV/Excel published results from annual stress tests
**Coverage**: 31 US banks with >$250B total consolidated assets
**Key outputs**: Pre-provision net revenue, loan losses, CET1 projection over 9 quarters under Severely Adverse scenario
**Use in V3**: Validate GUHMM stress projections against Fed's own model outputs

### BIS Consolidated Banking Statistics (Sprint 52)

**Format**: CSV/SDMX from BIS statistical warehouse
**Coverage**: Cross-border bank claims and liabilities by reporting country, counterparty country, sector
**Key tables**: B4 (immediate counterparty), C1 (ultimate risk), L2 (locational)
**Use in V3**: Populate ExposureMatrix for contagion engine with real bilateral positions

### IMF Financial Soundness Indicators (Sprint 52)

**Endpoint**: IMF Data API (JSON)
**Coverage**: 140+ countries, ~40 indicators
**Key indicators**: Capital adequacy, asset quality, earnings, liquidity
**Use in V3**: Cross-validate institution-level data against country aggregates

### DTCC Swap Data Repository (Sprint 52)

**Format**: Weekly CSV downloads
**Coverage**: Post-Dodd-Frank OTC derivative transactions (anonymized)
**Key fields**: Notional, maturity, asset class, cleared vs uncleared
**Use in V3**: Aggregate derivative exposure by asset class for G-SIB positions

## Critical Gap: Japanese G-SIBs

Three Japanese G-SIBs (MUFG, SMFG, Mizuho) file with FSA Japan, not SEC or EBA.
- No standardized XBRL API
- Data primarily in PDF investor presentations and annual reports (Japanese + English)
- **Approach**: pdfplumber for table extraction, Claude API as fallback for complex layouts
- **Estimated effort**: Sprint 52-53, ~2 weeks per bank for full historical extraction

## Field Mapping Matrix

Maps canonical V3 field names to source-specific identifiers:

| V3 Field | EDGAR XBRL | FFIEC MDRM | EBA Template | DFAST | Julia Field |
|----------|-----------|-----------|-------------|-------|------------|
| total_assets | us-gaap:Assets | RCFD2170 | C 01.00 r010 | — | — |
| total_liabilities | us-gaap:Liabilities | RCFD2948 | C 01.00 r300 | — | — |
| stockholders_equity | us-gaap:StockholdersEquity | RCFD3210 | C 01.00 r310 | — | equity |
| cet1_ratio | — | RCFAP793 | C 03.00 r010 | CET1 | cet1_ratio |
| rwa | — | RCFAA223 | C 02.00 r010 | RWA | risk_weighted_assets |
| loans_total | us-gaap:LoansAndLeases... | RCFD2122 | F 04.01 r070 | — | loans |
| deposits_total | us-gaap:Deposits | RCFD2200 | F 08.01 r010 | — | deposits |
| sovereign_holdings | — | — | — | — | sovereign_bonds |
| lcr | — | — | C 76.00 | LCR | lcr |

## Rate Limits & Access Requirements

| Source | Rate Limit | Authentication | User-Agent Required |
|--------|-----------|---------------|-------------------|
| SEC EDGAR | 10 req/sec | None | Yes (name + email) |
| FFIEC CDR | None (bulk download) | None | No |
| EBA | None stated | None | No |
| FRED | 120 req/min | API key (env var) | No |
| IMF | 10 req/5sec | None | No |
| BIS | None stated | None | No |
| UK CH | 600 req/5min | API key (env var) | No |
| DTCC | None (weekly file) | None | No |

## Data Quality Controls

All fetchers must implement:
1. **SHA-256 hashing** of every downloaded document (stored in `filing_metadata.sha256`)
2. **Vintage tracking** — when was this data point fetched? (revisions matter)
3. **Cross-source validation** — where two sources report the same field, compare values
4. **Confidence scoring** — XBRL API = 1.0, PDF extraction = 0.5-0.9, manual = 0.3-0.5
5. **Lineage recording** — every extracted value tracked in `data_lineage` table
6. **Response validation** — Content-Type check, size limits (50MB max), retry with backoff
