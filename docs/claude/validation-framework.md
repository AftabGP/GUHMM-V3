# GUHMM V2 — Simulation Evidence System

## Operating Standard: Laboratory Grade

This system operates to the standards of an experimental science laboratory. Every simulation run is a controlled experiment. Every output is a permanent, tamper-evident record. Every calibration decision is traceable to its theoretical justification. Nothing is reconstructed from memory — everything is generated from artifacts.

The simulation record is not a byproduct of running the model. **The simulation record IS one of GUHMM's primary deliverables.** For academics it is the replication package. For commercial clients it is the risk report. For governments it is the policy evidence base.

## Purpose — Three Audiences, One Evidence Base

Every simulation run must produce records that simultaneously satisfy:

1. **Academic reviewers** — Methodology, reproducibility, uncertainty quantification, benchmark comparison. No source code. Publishable as paper appendix.
2. **Commercial clients** — Scenario outcomes, risk metrics, historical accuracy, industry-standard formats. IP-protected. Trustworthy without understanding the engine.
3. **Government / regulators** — Policy variable mapping, regulatory format compliance (EBA, DFAST/CCAR), standardised systemic risk indicators (SRISK, CoVaR, MES), tamper-evident audit trail. Compatible with open data mandates.

One evidence base, three views. The database stores the complete record. The API serves filtered views depending on who is asking.

## Academic Standards Referenced

| Standard | Origin | How GUHMM Applies |
|----------|--------|-------------------|
| AER Replication Package | American Economic Review | Data provenance, computational reproducibility |
| ODD Protocol | Grimm et al. (2006, 2010, 2020) | Agent-based model description standard |
| TRACE | Schmolke et al. (2010) | Transparent and Comprehensive model Evaluation for ABMs |
| Pre-registration | AEA RCT Registry (adapted) | Hypotheses and acceptance criteria defined before execution |
| FAIR Data Principles | Wilkinson et al. (2016) | Findable, Accessible, Interoperable, Reusable data documentation |
| GLP (Good Laboratory Practice) | OECD (1998) | Tamper-evident records, chain of custody, SOPs |

---

## The Four-Layer Evidence System

### Architecture Overview

```
Julia Engine runs simulation
        │
        ▼
   Layer 1: Engine Record (CONFIDENTIAL)
   Complete internal state → TimescaleDB, encrypted at rest
        │
        ▼
   Layer 2: Analysis Record (INTERNAL)
   Derived metrics, benchmarks, provenance → PostgreSQL
        │
        ├─────────────────────────┬─────────────────────────┐
        ▼                         ▼                         ▼
   Layer 3a:                 Layer 3b:                 Layer 3c:
   Academic View             Commercial View           Government View
   (PUBLISHABLE)             (CLIENT-RESTRICTED)       (OFFICIAL)
   paper appendix              API + dashboard           Regulatory formats
        │                         │                         │
        └─────────────────────────┼─────────────────────────┘
                                  ▼
                    Layer 4: Chronological Registry (INTERNAL)
                    Every run, in order, linked, queryable
                    Tamper-evident (RFC 3161 timestamps)
                                  │
                                  ▼
                    Front-End (Sprints 30-36)
                    Reads from Layers 2-4 via FastAPI
```

### Layer 1: Engine Record — CONFIDENTIAL

**What it contains:** The complete, unfiltered record of everything the simulation produced. Full agent internal state at every quarterly step, intermediate computations, random number sequences, SFC verification at every step, event log (stress triggers, swap line activations, forced sales, regime changes).

**Purpose:**
- Reproduce any run exactly on the same platform
- Continue a run from any checkpoint
- Debug unexpected behaviour
- Compare two runs at the most granular level

**Who sees this:** PI + development team only. Never exported. Never leaves the local infrastructure.

**Storage:** TimescaleDB hypertables, encrypted at rest. Full retention for first 3-5 iterations of each validation exercise (scientifically important). Routine sensitivity runs: 90-day full retention, then compressed to Parquet archive on disk.

**Estimated volume:** ~1-5 GB per Monte Carlo exercise (5 scenarios × 100 replications × 7 countries). ~50-250 GB lifetime across all validations. Well within TimescaleDB capacity on local hardware.

### Layer 2: Analysis Record — INTERNAL

**What it contains:** Derived from Layer 1 by automated analysis pipeline:
- Summary time series (31+ metrics per quarter, aggregated sensibly)
- Statistical test results with full methodology documentation
- Benchmark model comparisons (GUHMM vs. DSGE vs. VAR vs. observed)
- Parameter sensitivity analysis (which inputs had the biggest effect)
- Confidence intervals and full Monte Carlo distributions (not just means)
- Calibration provenance chain (parameter → estimation method → data source → raw data reference)
- SFC verification summary
- Known limitation flags per output dimension
- Uncertainty quantification per metric (confidence level: high/medium/low)
- Determinism verification (cross-platform reproducibility status)

**Purpose:**
- Feeds all Layer 3 views
- Supports cross-run comparison and parameter evolution tracking
- Provides the data contract for the front-end API
- Enables historical accuracy aggregation ("model's batting average")

**Who sees this:** PI + authorised analysts. Feeds Layer 3 views via FastAPI.

**Storage:** PostgreSQL structured tables. ~50-100 MB per Monte Carlo exercise. Permanent retention.

### Layer 3: Evidence Views — Audience-Specific

Each view is constructed by FILTERING Layer 2. Views REMOVE information for the audience — they never add context that reveals engine internals.

#### Layer 3a: Academic View — PUBLISHABLE

| Field | Included | Excluded |
|-------|----------|----------|
| Methodology (ODD Protocol) | Full | Source code |
| Calibration provenance | Full chain: parameter → method → data → source | Proprietary estimation algorithms |
| Results | Complete with uncertainty bands | Agent internal state |
| Benchmark comparison | GUHMM vs. DSGE/VAR/observed | Proprietary benchmark implementation |
| Falsifiability evidence | What would disprove the hypothesis | — |
| Reproducibility metadata | Platform, versions, seeds, determinism guarantees | — |
| Iteration journey | Full narrative of calibration-validation loop | Code diffs between iterations |

**Export formats:** Structured document (PDF/LaTeX), data supplement (Parquet/CSV for replication), statistical outputs (R-compatible format).

#### Layer 3b: Commercial View — CLIENT-RESTRICTED

| Field | Included | Excluded |
|-------|----------|----------|
| Scenario outcomes | Risk metrics, time series | Model architecture, agent behavioural rules |
| Systemic risk indicators | VaR, CVA, SRISK, CoVaR, MES | How they are computed internally |
| Historical accuracy | Track record per scenario type | Calibration methodology |
| Custom scenario results | Input-output mapping | Internal transmission channels |
| Industry-standard export | FpML (derivatives), CSV (time series) | Proprietary data formats |

**IP protection measures:**
- Output perturbation: calibrated noise on non-critical outputs (differential privacy). Signal-to-noise ratio sufficient for decision-making, too low for reverse-engineering.
- Rate limiting: no client can run unlimited scenario variations (prevents differential analysis / boundary probing).
- Watermarking: invisible numerical markers in low-significance digits that identify the client if outputs are leaked.
- Audit logging: every query, every export, every API call logged. Unusual patterns trigger alerts.
- Contractual: NDAs prohibiting output sharing between clients.

#### Layer 3c: Government View — OFFICIAL

| Field | Included | Excluded |
|-------|----------|----------|
| Policy variable mapping | Clear input-output: "change CET1 by X, get Y" | Model internals |
| Regulatory format outputs | EBA stress test templates, Fed DFAST/CCAR | Proprietary methodology |
| Systemic risk indicators | SRISK, CoVaR, MES in standard definitions | Internal computation details |
| Cross-jurisdiction comparison | Standardised country-level metrics | Agent-level data |
| Tamper-evidence | RFC 3161 trusted timestamps, integrity hashes | — |
| Open data compliance | CSV, Parquet, Arrow, OWL (Sprint 21) | Proprietary binary formats |
| Comparison to CB models | GUHMM vs. FRB/US, COMPASS, NAWM (where available) | — |

**Government-specific considerations:**
- Outputs may need to be classified by the receiving agency, not by GUHMM
- Some runs may need to be air-gapped (isolated hardware, no cloud, no API)
- If a CB uses GUHMM to inform policy, model predictions become partially self-fulfilling/self-defeating (Lucas Critique) — document this limitation explicitly
- Sanctions-related simulations are intelligence-adjacent — deliberate PI decisions required about which governments to engage

### Layer 4: Chronological Registry — INTERNAL

**What it contains:** One record per simulation run, in strict chronological order:
- Unique run ID (UUID)
- Precise timestamp (UTC)
- Run type (single / monte_carlo / multi_country / custom_scenario)
- Validation exercise link (VAL-XXX)
- Iteration number within that validation
- What triggered this run (initial / recalibration / sensitivity / custom)
- Link to previous run (if iteration > 1)
- Result status (pass / fail / partial / inconclusive / novel_finding)
- Parameter delta from previous iteration (what changed)
- Git commit hash
- SHA-256 integrity hash
- RFC 3161 trusted timestamp reference (from Sprint 30)

**Purpose:**
- The chronological spine of the entire evidence system
- Answers: "Show me the full history of how we validated the 2008 crisis"
- Tracks parameter evolution across iterations
- Tracks model evolution across sprints (which git commits between runs, what changed structurally)
- Aggregates cumulative accuracy metrics (model batting average by scenario type)
- Feeds front-end navigation (browse all runs, filter, compare)

**Storage:** PostgreSQL table `simulation_runs` + JSONL backup file. Lightweight (one row per run). Permanent retention. Tamper-evident via RFC 3161.

---

## Database Schema (Conceptual)

Lives in PostgreSQL 17 + TimescaleDB alongside existing GUHMM schema:

```
-- Layer 1: Engine Record
simulation_engine_state    -- hypertable: full agent state per quarter per run
simulation_events          -- event log: stress triggers, regime changes, swap line activations

-- Layer 2: Analysis Record
simulation_analysis        -- one row per run: summary metrics, benchmark comparisons
simulation_distributions   -- Monte Carlo distribution data per metric per run
simulation_provenance      -- calibration chain: parameter → method → data source
simulation_benchmarks      -- GUHMM vs DSGE/VAR/observed per metric per run

-- Layer 3: Views (materialised or computed on demand)
-- Not stored as tables — generated by FastAPI from Layer 2 with audience-specific filtering

-- Layer 4: Chronological Registry
simulation_runs            -- one row per run: ID, timestamp, VAL link, iteration, result, hashes
```

**Relationship to existing schema:** Links to `institutions`, `parameters`, `parameter_institutions` via foreign keys on configuration. Links to `simulation_results` hypertable (existing from Sprint 14) which becomes part of Layer 1.

---

## Simulation Run Manifest (SRM) — The Export Format

While the database is the source of truth, a JSON export format exists for sharing records with reviewers/clients who don't have database access. The SRM is a read-only snapshot of Layers 2 + 4 for a specific run.

**Naming:** `GUHMM-SRM-{timestamp}-{run_type}-{val_id}-iter{N}.json`
**Example:** `GUHMM-SRM-20260415T143207-monte_carlo-VAL006-iter3.json`

**Structure:**
```
{
  "srm_version": "1.0",
  "classification": "INTERNAL | PUBLISHABLE | CLIENT-RESTRICTED | OFFICIAL",
  "run_id": "uuid",
  "timestamp_utc": "ISO-8601",
  "validation_id": "VAL-XXX",
  "iteration": N,
  "previous_run_id": "uuid | null",
  "run_type": "single | monte_carlo | multi_country | custom",

  "environment": {
    "julia_version": "1.12.5",
    "guhmm_commit": "abc123f",
    "package_versions": {},
    "platform": "...",
    "determinism_verified": true | false
  },

  "configuration": {
    "quarters": 80,
    "countries": [],
    "scenarios": [],
    "seeds": [],
    "enabled_systems": {},
    "agent_parameters": {},
    "calibration_delta": {}
  },

  "results": {
    "time_series": {},
    "agent_final_state": {},
    "statistical_tests": {},
    "monte_carlo_distributions": {},
    "hierarchy_tax": {},
    "systemic_risk_indicators": {}
  },

  "benchmarks": {
    "dsge_comparison": {},
    "var_comparison": {},
    "observed_data": {}
  },

  "sfc_verification": {
    "all_steps_passed": true,
    "max_imbalance": 0.0,
    "step_count": 80
  },

  "uncertainty": {
    "confidence_intervals": {},
    "limitation_flags": {}
  },

  "provenance": {
    "data_sources": [],
    "calibration_chain": []
  },

  "integrity": {
    "sha256": "...",
    "rfc3161_timestamp": "... | null",
    "watermark_id": "... | null"
  },

  "wall_clock_seconds": 12.7
}
```

**The SRM is generated from the database, not the other way around.** The engine writes to the database; the SRM is exported on demand for specific audiences.

---

## Tamper-Evidence & Integrity

### Implementation Timeline

| Level | What | When | Effort | Strength |
|-------|------|------|--------|----------|
| 1 | SHA-256 self-signed hash per run | Sprint 29 | 2 hours | Proves internal consistency |
| 2 | RFC 3161 trusted timestamp (FreeTSA.org) | Sprint 30 | 1 day | Cryptographic proof from third party. Sufficient for academic + most government use |
| 3 | Blockchain anchoring (OpenTimestamps) | Pre-commercial launch | 2-3 days | Strongest possible proof. Public, permanent, independently verifiable |
| 4 | Qualified eIDAS timestamp | Only if EU regulatory requires | 1 week + vendor | Legally admissible in EU courts |

Each level wraps the previous — clean upgrade path, no rework.

### Chain of Custody

Every record tracks:
- Who created it (PI / automated pipeline)
- When (UTC timestamp, externally verified from Level 2+)
- What code version (git commit hash)
- What data went in (provenance chain)
- What came out (integrity hash)
- Who accessed it (audit log)
- Who exported it and in what view (watermark + audit log)

---

## Security Classification & Access Control

```
┌──────────────────────────────────────────────────────────┐
│  Layer 1: Engine Record — CONFIDENTIAL                    │
│  Encrypted at rest (AES-256)                              │
│  Local PostgreSQL only — no cloud sync, no remote access  │
│  Access: PI + development team, all access logged         │
│  Retention: permanent (compressed after 90 days)          │
├──────────────────────────────────────────────────────────┤
│  Layer 2: Analysis Record — INTERNAL                      │
│  Encrypted at rest                                        │
│  Local PostgreSQL, backed up encrypted to offline storage │
│  Access: PI + authorised analysts, all access logged      │
│  Feeds Layer 3 views via FastAPI with auth                │
├──────────────────────────────────────────────────────────┤
│  Layer 3: Evidence Views — per-audience classification     │
│  3a Academic: PUBLISHABLE (after PI review + approval)    │
│  3b Commercial: CLIENT-RESTRICTED (NDA, watermarked)      │
│  3c Government: OFFICIAL (per-agency MOU, may be air-gap) │
│  Generated on demand — never cached externally            │
│  Output perturbation for commercial tier                  │
│  Rate-limited for custom scenarios                        │
│  Audit logged — every query, every export                 │
├──────────────────────────────────────────────────────────┤
│  Layer 4: Registry — INTERNAL (metadata only)             │
│  Run IDs, timestamps, VAL links, pass/fail                │
│  No result data — safe for front-end navigation           │
│  Tamper-evident (RFC 3161 from Sprint 30)                 │
└──────────────────────────────────────────────────────────┘
```

### IP Protection Against Reverse-Engineering

**Threat model:** A sophisticated actor collects many Layer 3 outputs and attempts to infer model architecture through:
- Differential analysis (run many scenarios, observe how outputs change)
- Boundary probing (find exact thresholds where behaviour changes regime)
- Cross-client aggregation (multiple clients share results, combining information)

**Countermeasures:**
1. **Output perturbation** — Calibrated noise on non-critical outputs (differential privacy). Signal-to-noise sufficient for decisions, too low for inference.
2. **Rate limiting** — Maximum custom scenarios per client per period. Prevents systematic parameter sweeps.
3. **Watermarking** — Invisible numerical markers in low-significance digits identify source if leaked. Standard practice in satellite imagery and film distribution.
4. **Audit logging** — Every query logged. Unusual patterns (systematic sweeps, boundary probes) trigger alerts.
5. **Contractual** — NDAs prohibiting output sharing between clients. Legal deterrent.
6. **Architectural opacity** — Layer 3 views show WHAT the model predicts, not HOW (no agent names, no mechanism labels, no internal variable names in commercial view).

### Government-Specific Security Considerations

- Sanctions-related simulations model how financial warfare propagates through the G-SIB network — operationally useful to both the sanctioning AND sanctioned party
- If a central bank acts on GUHMM predictions, those predictions become self-fulfilling/self-defeating (Lucas Critique) — must be documented as a known limitation
- Some government engagements may require air-gapped execution (isolated hardware, no network, physical media transfer)
- PI must make deliberate, documented decisions about which governments to engage and under what terms
- Government classification of outputs is the agency's responsibility — GUHMM provides the evidence, the agency classifies it

---

## Regulatory Format Exporters

### EBA Stress Test Format (EU)

- Standardised CSV/Excel templates with specific field names, units, granularity
- ~40 output fields mapping directly to GUHMM metrics (GDP, credit growth, CET1, sovereign spreads, house prices)
- GUHMM already produces most of these — this is a MAPPING exercise
- **Effort:** 2-3 days | **Sprint:** 30-31

### Fed DFAST/CCAR Format (US)

- Bank-specific capital projections, more granular than EBA
- GUHMM's heterogeneous G-SIBs (Sprint 23) map well to this
- ~60 output fields
- Shares ~70% of underlying data with EBA exporter
- **Effort:** 3-5 days | **Sprint:** 30-31

### FSB Systemic Risk Indicators

- SRISK (Brownlees & Engle 2017), CoVaR (Adrian & Brunnermeier 2016), MES (Acharya et al. 2017)
- Computed from Layer 2 data — standard formulas applied to GUHMM's agent-level outputs
- **Effort:** 2-3 days | **Sprint:** 30-31

### Open Data Formats

- CSV, Parquet, Apache Arrow for bulk data
- OWL/RDF for ontological data (already exists from Sprint 21)
- JSON-LD for linked data compliance
- **Effort:** 1-2 days | **Sprint:** 30-31

---

## Structure: GUHMM Validation Registry (Notion)

### Master Project
A top-level Notion project named **"GUHMM Validation Registry"** that indexes all validation exercises. This is NOT a sub-page of any sprint — it is a peer-level project.

### Individual Validation Projects
Each major validation exercise is a **separate Notion project** with naming convention:
`GUHMM-VAL-XXX: [Crisis/Scenario Name]`

### Planned Validations

| ID | Scenario | Source Sprint | Real-World Event | Status |
|----|----------|--------------|------------------|--------|
| VAL-001 | Sovereign-Bank Doom Loop | 29 | 2010 Euro Crisis | Planned |
| VAL-002 | Collateral Spiral / Dash-for-Cash | 25, 29 | March 2020 | Retroactive needed |
| VAL-003 | CRA Cliff Effect (Fallen Angel) | 29 | COVID downgrade wave | Planned |
| VAL-004 | LDI Spiral | 26, 29 | Sept 2022 UK Mini-Budget | Planned |
| VAL-005 | Swap Line Activation Cascade | 29 | Dec 2008 Fed Lines | Planned |
| VAL-006 | Minsky Cycle | 26, 29 | 2004-2008 US Credit Cycle | Retroactive needed |
| VAL-007 | COVID Supply Chain Disruption | 28, 29 | 2020-2021 | Retroactive needed |
| VAL-008 | Energy Crisis Transmission | 27, 29 | 2022 Gas/EUR | Retroactive needed |
| VAL-009 | Pillar 5 Price Discovery | 24, 29 | Swap-Bond Granger | Retroactive needed |
| VAL-010 | Full Model Historical Backtest | 29 | 2005-2008 Prediction | Planned |

---

## Validation Template: 3 Pre-Run Sections + Iteration Log + 2 Synthesis Sections

The template is NOT a single-pass document. It has:
- **Sections 1-3:** Written BEFORE the first run (fixed anchors)
- **Section 4: Iteration Log:** One entry per calibration-validation cycle, each linked to its SRM file and database run ID
- **Sections 5-6:** Written AFTER the final iteration (synthesis of the full journey)

A validation that takes 5 iterations to converge has 5 documented entries in Section 4, 5 SRM files in the database, and a complete chronological trail in Layer 4.

---

### Section 1: Data Provenance

**Purpose:** Complete audit trail for every data input. A reviewer must be able to independently source the same data.

**Required fields:**
- Data source name and institution (e.g., "FRED, Federal Reserve Bank of St. Louis")
- Specific series identifiers (e.g., "FEDFUNDS, DGS10, GDPC1")
- Date range of data used
- Download/access date (data vintage matters — revisions change history)
- License/terms of use
- Any transformations applied (seasonally adjusted, deflated, interpolated, aggregated)
- Known limitations or gaps in the data
- Alternative sources considered and why rejected

**Format:** Table with one row per data series. No raw data files — only references to reproducible retrieval paths.

**Living document:** Data provenance may expand across iterations as new data sources are needed for recalibration. Each addition must be timestamped and linked to the iteration that required it.

### Section 2: Theoretical Foundation

**Purpose:** Root each test in the academic literature. The model is testing a theory, not just fitting data.

**Required fields:**
- Which GUHMM pillar(s) are being tested (1-6)
- Central theoretical claim being evaluated
- Key academic references (minimum 3 seminal papers)
- Formal hypotheses (H1, H2, ...) stated in testable form
- What would constitute evidence AGAINST the theory (falsifiability)
- How this test relates to the broader research question
- Benchmark models to compare against (DSGE variant, VAR specification, other ABMs)

**Example:**
> H1: Under conditions of monetary tightening with high private debt/GDP, the Keen-Goodwin ODE produces debt ratio trajectories consistent with observed 2006-2008 US dynamics (M1 debt gap > 0, accelerating).
> H2: The sovereign privilege stack produces nonlinear amplification — removing all three privileges simultaneously yields impact > sum of individual removals (Pillar 2 compound effect).

**Living document:** Hypotheses may be ADDED across iterations (never removed or silently changed — that would be p-hacking). If Iteration 2 reveals a new mechanism, add H3 with a note: "Added after Iteration 1 divergence analysis identified missing channel."

### Section 3: Test Design

**Purpose:** Define the test BEFORE running it. This section must be written (or at minimum outlined) prior to the FIRST execution to prevent p-hacking or post-hoc rationalization.

**Required fields:**
- Model configuration (which agents active, country set, time horizon)
- Parameter values used and their sources (ontology, calibrated, assumed)
- Scenario specification (baseline vs. shock, what changes and when)
- Acceptance criteria — quantitative where possible:
  - "GDP decline within 1 standard deviation of observed"
  - "Granger F-stat significant at p < 0.05"
  - "Hierarchy tax within 200bps of EMBI+ spread"
- Statistical tests to be applied
- Monte Carlo specification (number of runs, seed strategy, confidence intervals)
- What constitutes a PASS vs FAIL vs INCONCLUSIVE
- Maximum iteration count (prevents infinite refinement — typically 5-8)
- Stopping criteria: when to declare "theoretically bounded divergence" and stop
- Benchmark model specifications (which DSGE/VAR to compare against, with same data)

**Critical:** Acceptance criteria are defined HERE, not retroactively adjusted after seeing results. If criteria prove unreasonable, document why in the iteration log and formally revise with justification.

---

### Section 4: Calibration-Validation Iteration Log

**Purpose:** Document every cycle of the calibration-validation loop. This is where the scientific process lives. Each iteration follows the same 6-subsection structure. Each iteration is linked to its database run ID and SRM file.

**The Loop:**
```
Iteration N
  → 4a. Execution Record — run the model, auto-generate SRM
  → 4b. Results — from SRM, not from memory
  → 4c. Divergence Analysis — where and how does it fail vs. real world?
  → 4d. Literature Search — why does the literature say this happens?
  → 4e. PI Input Checkpoint — Aftab narrows the research focus
  → 4f. Calibration Decision — what to change, with citation
  → Next iteration OR convergence
```

**Critical:** Section 4b results are ALWAYS sourced from the SRM/database, never reconstructed from notes or memory. The SRM file is the primary evidence. The Notion narrative REFERENCES the SRM — it does not replace it.

#### 4a. Execution Record (per iteration)

**Required fields:**
- Iteration number and date (UTC)
- **Run ID** (UUID from Layer 4 registry)
- **SRM file reference** (filename or database query)
- Julia version, key package versions
- Git commit hash of the code version used
- Random seed(s) used
- Wall clock time
- Any warnings or anomalies during execution
- What changed since previous iteration (first iteration: "Initial run")
- Determinism verification status (same results on re-run: yes/no/not tested)

**Critical:** This section does NOT include source code. It includes enough metadata to reproduce the run given access to the codebase at the specified commit. The SRM file contains the full machine-readable record.

#### 4b. Results (per iteration)

**Source:** Extracted from the SRM file / database query. Never manually transcribed.

**Required fields:**
- Key output metrics in tabular form
- Time series plots where applicable (generated FROM SRM data, not screenshots)
- Statistical test results with test statistic, degrees of freedom, p-value
- Confidence intervals for Monte Carlo results
- Delta from previous iteration (improvement/regression table)
- Benchmark model results for the same scenario (DSGE, VAR, observed)
- Uncertainty flags (which outputs are high/medium/low confidence)

**Rules:**
- NO source code
- NO interpretation — that comes in 4c
- All figures must have axis labels, units, and captions
- Raw numerical outputs preserved (available in SRM for independent verification)
- Results must be reproducible from the SRM + database record

#### 4c. Divergence Analysis (per iteration)

**Purpose:** Precisely identify WHERE and HOW the model output deviates from observed data. This is diagnostic, not interpretive.

**Required fields:**
- Side-by-side comparison: model vs. historical observation
- Goodness-of-fit metrics (RMSE, MAE, correlation, KS where appropriate)
- Specific dimensions of failure:
  - Magnitude wrong? (crisis depth too shallow/deep)
  - Timing wrong? (onset too early/late, recovery too fast/slow)
  - Mechanism wrong? (right outcome for wrong reasons)
  - Missing channel? (a transmission path not in the model)
- Comparison to benchmark models: does DSGE/VAR also fail on this dimension?
- Clear statement: "The model fails because [X]. This matters because [Y]."

#### 4d. Literature Search (per iteration)

**Purpose:** Before touching any parameter, search the academic literature to understand WHY the divergence exists. Calibration must be theory-driven, not curve-fitting.

**Search hierarchy (MUST follow this order):**
1. **Primary:** Peer-reviewed journals (JPKE, JME, AER, QJE, Econometrica, JF, RFS, heterodox outlets)
2. **Primary:** Working papers (NBER, CEPR, INET, Levy Economics Institute)
3. **Secondary:** Central bank research (BIS, Fed, ECB, BoE working papers and reports)
4. **Secondary:** International organizations (IMF WP, World Bank, OECD)
5. **Tertiary:** Practitioner sources (only if academic literature has a genuine gap)

**Required fields:**
- Search terms used
- Papers reviewed (minimum 3 per iteration, with full citation)
- Key findings relevant to the divergence
- Which mechanism or parameter the literature suggests is responsible
- Confidence assessment: how strong is the literature's explanation?
- If the literature is silent on the divergence, document that explicitly — it may be a novel finding

**Anti-pattern:** NEVER adjust a parameter "because it makes the output match." Every calibration change must have a literature citation or a principled theoretical argument.

#### 4e. PI Input Checkpoint (per iteration)

**Purpose:** The Principal Investigator (Aftab) reviews the divergence analysis and literature search, and may provide guidance that narrows the research focus or identifies domain knowledge not captured in the literature.

**Required fields:**
- PI review date
- PI assessment of the divergence (agrees/disagrees with literature diagnosis)
- PI guidance on research focus (e.g., "look at the repo market freeze timing specifically, Gorton & Metrick 2012 may apply here")
- PI decision: continue iterating / accept current results / redirect approach
- Any domain knowledge contributed (with source if available)

**Note:** Not every iteration requires extensive PI input. For straightforward calibration adjustments with clear literature support, a brief "PI confirms approach" suffices. But for ambiguous divergences or potential novel findings, this checkpoint is critical.

#### 4f. Calibration Decision (per iteration)

**Purpose:** Document exactly what changes, why, and the expected effect.

**Required fields:**
- Parameter(s) changed (name, old value, new value)
- Theoretical justification (cite the paper from 4d)
- Expected effect on divergence (directional prediction: "expect crisis depth to increase by ~X%")
- Any structural changes (new mechanism added, agent behavior modified)
- If structural: which sprint/sub-sprint implements the change
- Risk assessment: could this fix break other validated scenarios?
- Cross-validation check: has the proposed change been tested against other VAL exercises?

**Format example:**
> **Iteration 2 → 3 calibration:**
> - Changed `repo_haircut_stress_multiplier` from 1.5 to 2.8
> - Justification: Gorton & Metrick (2012) document repo haircut increases of 2.5-3x during 2007-2008
> - Added: bilateral repo freeze trigger when counterparty CDS > 500bps
> - Justification: Copeland, Martin & Walker (2014) tri-party repo data
> - Expected: GDP decline should deepen by 1.5-2pp, matching observed 4.3% peak-to-trough
> - Risk: May overshoot in VAL-002 (March 2020) where repo stress was briefer
> - Cross-validation: verified no regression on VAL-009 (Granger causality still p < 0.05)

#### Iteration Convergence Criteria

An iteration sequence ends when ONE of:
1. **VALIDATED:** All acceptance criteria from Section 3 are met
2. **PARTIALLY VALIDATED:** Core mechanisms confirmed but secondary metrics outside bounds, with documented explanation of why
3. **THEORETICALLY BOUNDED DIVERGENCE:** Model cannot match a specific dimension AND the literature provides a principled explanation (e.g., "model does not include shadow banking channel X, which the literature identifies as contributing ~30% of the observed effect")
4. **MAXIMUM ITERATIONS REACHED:** Document why convergence was not achieved and what the remaining gap implies for the theory
5. **NOVEL FINDING:** Divergence reveals something the literature does not predict — document as a potential contribution

---

### Section 5: Validation Synthesis

**Purpose:** Synthesize the ENTIRE iteration journey into a publishable narrative. This is what appears in the paper.

**Required fields:**
- Total iterations required and why
- Complete run ID chain (linking every iteration to its database record)
- Final model-vs-observed comparison (the definitive goodness-of-fit)
- Iteration journey summary: "Initial run underestimated X by Y%. After incorporating mechanism Z (Author, Year), iteration 3 matched within acceptance criteria."
- Which calibration changes had the largest impact (sensitivity insight)
- Which hypotheses from Section 2 are supported, rejected, or inconclusive
- What this reveals about the pillar(s) under test
- Implications for the central research question
- Comparison to benchmark models (DSGE, VAR, naive forecast)
- Uncertainty quantification: confidence bands on all final claims

**Key principle:** The iteration journey STRENGTHENS the paper. Showing "we identified 3 missing channels through systematic literature-driven calibration" is more credible than "our model matches." Divergences that led to novel findings should be highlighted.

### Section 6: Analytical Review & Future Work

**Purpose:** What does the full validation exercise — including all iterations and calibration decisions — tell us about both the model and the theory?

**Required fields:**
- Lessons for other GUHMM-VAL exercises (which calibration insights transfer?)
- Model components that need architectural changes (not just parameter tweaks)
- Identified gaps in the literature (divergences no paper explains)
- Potential novel contributions discovered through the iteration process
- How this validation connects to other GUHMM-VAL exercises
- Recommendations for future sprints (sub-sprints if structural changes needed)
- Limitations of this specific validation exercise
- Open questions raised by the results
- Front-end implications: which visualisations would best communicate these results?
- Regulatory relevance: which government audiences would benefit from this validation?

---

## Sub-Sprint Protocol

When a validation iteration requires **structural model changes** (not just parameter recalibration), this triggers a sub-sprint:

| Trigger | Response | Documentation |
|---------|----------|---------------|
| Parameter adjustment only | Same sprint, next iteration | Documented in Section 4f |
| New behavioral rule needed | Sub-sprint (e.g., 29.1, 29.2) | New Linear tickets + iteration log entry |
| New agent mechanism needed | Sub-sprint with code review | New Linear tickets + test additions + iteration log |
| Missing agent type identified | Deferred to future sprint | Documented in Section 6 as architectural gap |

Sub-sprints follow the same conventions as regular sprints (conventional commits, tests must pass, SFC verification) but are scoped to the specific calibration need identified in the iteration log.

**Naming:** Sprint 29.1 (first sub-sprint of Sprint 29), Sprint 29.2, etc.
**Linear:** Sub-sprint tasks are children of the parent VAL project, tagged with the sub-sprint number.
**Git:** Sub-sprint branches: `feature/sprint-29.1-repo-freeze-mechanism`

---

## Linear Integration

Each GUHMM-VAL project has a corresponding Linear project for tracking code-level tasks:
- Data pipeline verification (are the feeds working, transformations correct?)
- Test harness implementation (Julia code for running the specific scenario)
- SRM generation and database write verification
- Output extraction and formatting
- Statistical test implementation
- Benchmark model comparison implementation
- Regulatory format exporter verification
- Figure generation

Linear tracks the engineering. Notion documents the science. They cross-reference but do not duplicate.

## Obsidian Cross-References

Each validation should have a summary note in the research vault at:
`research/validations/VAL-XXX-short-name.md`

This note contains:
- Wikilinks to relevant theoretical notes
- Key findings (1 paragraph)
- Link to the full Notion project
- Run ID chain (links to database records)
- Status (planned / in-progress / complete / published)

## Retroactive Documentation

Crisis Dynamics tests CD-1 through CD-7 from Sprints 24-28 currently exist as engineering test logs. These must be elevated to the full template format. Priority order:
1. CD-7 (COVID supply chain) — most recent, freshest data
2. CD-6 (Minsky cycle) — core theoretical contribution
3. CD-4 (Granger causality) — Pillar 5, strongest novel result
4. Remaining CDs in sprint order

Note: retroactive documentation will not have SRM files for original runs (engine did not produce them). Document this gap explicitly. Re-runs under the new system will generate proper SRM records.

## Implementation Timeline

| Sprint | Evidence System Deliverable |
|--------|---------------------------|
| 29 | Database schema created. `write_srm!()` in Julia engine. SHA-256 integrity hashes. Layer 4 registry operational. First SRM files generated during calibration. |
| 30 | RFC 3161 trusted timestamps. FastAPI foundation (Layer 2 endpoints). Academic view (Layer 3a) generation. Macro data pipeline feeds calibration provenance chain. |
| 31 | Full Layer 2 API via FastAPI. Macro pipeline integration endpoints. Benchmark comparison endpoints. |
| 32-33 | Front-end reads from Layers 2-4. Run browser, comparison views, iteration timeline visualisation. |
| 34 | Government view (Layer 3c) with open data exports. Systemic risk indicators (SRISK, CoVaR, MES). EBA + DFAST regulatory exporters. Risk analytics outputs (VaR, options) feed Layer 3b/3c views. |
| 35 | Commercial view (Layer 3b) with output perturbation + watermarking. Rate limiting. Audit logging. Historical accuracy dashboard. |
| 36 | Cumulative model accuracy. Cross-validation matrix. Early warning system. |
| 37 | Full evidence system review for journal submission. All retroactive VALs complete. Blockchain anchoring if required. |
