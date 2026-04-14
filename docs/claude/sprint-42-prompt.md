# Sprint 42 Prompt — GUHMM V2 Final Sprint

## Instructions

Copy everything below the line into a fresh Claude Code conversation as your opening prompt. This is the final sprint before publication. Every step matters.

---

## Sprint 42 — GUHMM V2: Black-it Calibration + Timestamps + Paper + Docker

**Branch to create:** `feature/sprint-42-final`

**PI:** Muhammad Aftab Ali, BSc, MSc (Economics)

**This is the final sprint.** The objective is to close the three remaining gaps that stand between the current codebase and a publication-ready computational framework: (A) crisis-specific Black-it calibration so Julia simulations produce genuine crisis detection, not just macro-feature-based signals; (B) real RFC 3161 trusted timestamps exercised against FreeTSA.org; and (C) the paper, Docker deployment, and reproducibility archive.

**Non-negotiable rules:**
- Do NOT add `Co-Authored-By: Claude` or any AI attribution to any git commit. Every commit is authored by Muhammad Aftab Ali.
- Do NOT name a specific peer-reviewed journal in any code, documentation, or output. Write "target heterodox economics journal" or "peer-reviewed publication" throughout.
- Do NOT modify V1 files at `C:\ClaudeProjects\GUHMM\V1\`.
- Do NOT set stock variables directly — all changes via `transfer!()`, `create_loan!()`, `issue_bond!()`.
- Do NOT use string interpolation in SQL or Cypher queries — parameterized only.
- Do NOT read `.env` files. Secrets are managed via `op run`.
- NEVER force-push to `main`.

---

## Step 0: Merge Sprint 41 and Create Branch

Before writing a single line of Sprint 42 code, merge the completed Sprint 41 branch into `main` and create the new branch:

```bash
cd /c/ClaudeProjects/GUHMM/V2
git checkout main
git pull --rebase origin main
git merge --no-ff feature/sprint-41-make-it-real
git push origin main
git checkout -b feature/sprint-42-final
```

Verify the merge succeeded:
```bash
julia --project=engine engine/test/runtests.jl
pytest tests/ -q --tb=short
```

Both test suites must pass before proceeding. Expected: 222 Julia tests, 779+ Python tests.

---

## Step 1: Write the Sprint Plan to Obsidian Before Any Code

Before implementing anything, write the sprint plan to the Obsidian vault at:
`C:\ClaudeProjects\GUHMM\GUHMM-Research\sprints\sprint-42-plan.md`

The plan must include:
- Central question for each workstream (pre-registered, not post-hoc)
- Pre-registered hypotheses for Workstream A (see Section 4 below)
- Acceptance criteria for each workstream
- Risk register

This documents the research design before results are known. Absence of pre-registration is a methodological defect in a computational experiment.

---

## Background: Where Sprint 41 Left Off

Sprint 41 ("Make It Real") delivered:
- **180,126 real macro observations** from FRED + Yahoo Finance (11 countries)
- **juliacall bridge** with subprocess fallback connecting Python accuracy engine to Julia engine
- **Country calibrator** (`src/guhmm/calibration/country_calibrator.py`): reads real FRED data and maps to Julia `SimulationConfig` parameters
- **Keen ODE estimator** (`src/guhmm/calibration/keen_estimator.py`): fits KeenParameters from real labor share, unemployment, and credit data via L-BFGS-B
- **Expanding-window out-of-sample evaluation** on 23 historical episodes
- **Honest results**: AUROC 4Q = 0.792 [0.589, 0.939], beats BIS credit gap 0.346 at DeLong p=0.024
- **Two significant contagion channels**: portfolio (delta=0.138), FX (delta=0.100)
- **Critical honest limitation**: Julia simulations produce uniformly low crisis probabilities (~0.01) because the Keen-Goodwin equilibrium is stable without crisis-specific calibration. The strong AUROC comes from real macro features (credit-to-GDP gap, DSR, VIX, exchange rate), not from Julia simulation crisis detection. Sprint 42 must fix this.

The existing Black-it wrapper (`src/guhmm/calibration/blackit_wrapper.py`) is general-purpose. It has never been applied crisis-specifically — i.e., calibrating parameters to produce GDP trajectories matching the severity and timing of a specific historical crisis episode.

---

## Literature Review (Read Before Implementing)

The following papers define the theoretical and methodological standards for Sprint 42. Read the key claims from each before writing code.

### Workstream A: Crisis-Specific Calibration

**Calibration methodology:**
- Bianchi, G., Platt, D., Ventre, C., & Politi, M. (2022). Black-it: A Ready-to-Use and Seamless Calibration Kit for Agent-Based Models. *Journal of Open Source Software*, 7(75), 4622. — Architecture reference for the Black-it library actually installed in this codebase.
- Platt, D. (2020). A comparison of economic agent-based model calibration methods. *Journal of Economic Dynamics and Control*, 113, 103859. — Demonstrates that moment matching via Bayesian optimisation outperforms random search for ABM calibration.
- Recchioni, M. C., Tedeschi, G., & Gallegati, M. (2015). A calibration procedure for analyzing stock price dynamics in an agent-based framework. *Journal of Economic Dynamics and Control*, 60, 1-25. — Shows that calibrating to crisis-period moments rather than full-sample moments is necessary for crisis replication.
- Dosi, G., Fagiolo, G., Napoletano, M., Roventini, A., & Treibich, T. (2015). Fiscal and monetary policies in complex evolving economies. *Journal of Economic Dynamics and Control*, 52, 166-189. — Demonstrates crisis-specific ABM calibration yielding GDP decline trajectories consistent with historical data; the methodology this sprint replicates.

**Crisis severity benchmarks (what the calibrated simulations must match):**
- Reinhart, C. M., & Rogoff, K. S. (2009). *This Time Is Different: Eight Centuries of Financial Folly*. Princeton University Press. — Chapter 14, Appendix A.3: GDP decline data for all 23 crisis episodes in the GUHMM catalog.
- Laeven, L., & Valencia, F. (2018). Systemic Banking Crises Revisited. *IMF Working Paper* WP/18/206. — Specific GDP trough depths and crisis durations for GFC 2008, Euro 2010, and 2022 energy shock.
- International Monetary Fund. (2009). *World Economic Outlook: Crisis and Recovery*, April 2009. Chapter 3: "From Recession to Recovery: How Soon and How Strong?" — GDP decline magnitudes and recovery profiles for GFC episode.

**Keen-Goodwin dynamics under calibration:**
- Keen, S. (1995). Finance and Economic Breakdown: Modeling Minsky's Financial Instability Hypothesis. *Journal of Post Keynesian Economics*, 17(4), 607-635. — Baseline model. Parameter sensitivity: high `invest_coeff` values (> 8) can produce instability.
- Grasselli, M. R., & Costa Lima, B. (2012). An analysis of the Keen model for credit expansion, asset price bubbles, and financial fragility. *Mathematics and Financial Economics*, 6(3), 191-210. — Demonstrates that the Keen-Goodwin system has two equilibria: a stable "good" equilibrium and an unstable path to debt deflation. Crisis calibration should push parameters toward the separatrix between the two.
- Minsky, H. P. (1986). *Stabilizing an Unstable Economy*. Yale University Press. — Chapters 8-9: The Ponzi finance phase that precedes crisis onset. Calibration logic for `stress_growth_shock` parameters.

### Workstream B: RFC 3161 Timestamps

- Adams, C., Cain, P., Pinkas, D., & Zuccherato, R. (2001). Internet X.509 Public Key Infrastructure Time-Stamp Protocol (TSP). *RFC 3161*, Network Working Group. — The protocol specification. Section 2.4.1 defines the TSQ format that OpenSSL generates; Section 2.4.2 defines the TSR response that FreeTSA.org returns.
- FreeTSA.org. (n.d.). Free Timestamp Authority Service. https://freetsa.org/. — The TSA endpoint already hardcoded in `serialization.jl`. The service uses SHA-256 and issues tokens compliant with RFC 3161 and RFC 5816.
- Wilkinson, M. D., et al. (2016). The FAIR Guiding Principles for scientific data management and stewardship. *Scientific Data*, 3, 160018. — The "I" (Interoperable) and "R" (Reusable) principles require timestamped, tamper-evident records. Fulfilling Workstream B directly addresses these principles.

### Workstream C: Paper and Reproducibility

**ODD Protocol (mandatory for ABM methodology section):**
- Grimm, V., Railsback, S. F., Vincenot, C. E., Berger, U., Gallagher, C., DeAngelis, D. L., ... & Ayllón, D. (2020). The ODD Protocol for describing agent-based and other simulation models: A second update to improve clarity, replication, and structural realism. *Journal of Artificial Societies and Social Simulation*, 23(2), 7. — The current standard (2020 update). Paper methodology section must follow ODD exactly: Purpose, Entities, Scales, Process Overview, Design Concepts, Details.
- Schmolke, A., Thorbek, P., DeAngelis, D. L., & Grimm, V. (2010). Ecological models supporting environmental decision making: a strategy for the future. *Trends in Ecology & Evolution*, 25(8), 479-486. — TRACE documentation requirements referenced in the GUHMM evidence system.

**Heterodox framing for introduction and discussion:**
- Godley, W., & Lavoie, M. (2007). *Monetary Economics: An Integrated Approach to Credit, Money, Income, Production and Wealth*. Palgrave Macmillan. — The SFC methodological foundation. Chapter 1 for the accounting constraints enforced architecturally in GUHMM.
- Minsky, H. P. (1992). The Financial Instability Hypothesis. *Levy Economics Institute Working Paper*, No. 74. — The two-sentence definition of hedge, speculative, and Ponzi finance that the paper introduction must use.
- Keen, S. (2013). A monetary Minsky model of the Great Moderation and the Great Recession. *Journal of Economic Behavior & Organization*, 86, 221-235. — Direct predecessor to GUHMM's Keen-Goodwin engine. The paper must position GUHMM relative to this.
- McLeay, M., Radia, A., & Thomas, R. (2014). Money creation in the modern economy. *Bank of England Quarterly Bulletin*, Q1, 14-27. — Pillar 1 foundation. Required citation in the model description.
- Pozsar, Z. (2012). A Macro View of Shadow Banking. *IMF Working Paper*. — Tier structure and NBFI classification used in the ontology.

**Validation and accuracy reporting:**
- DeLong, E. R., DeLong, D. M., & Clarke-Pearson, D. L. (1988). Comparing the areas under two or more correlated receiver operating characteristic curves: A nonparametric approach. *Biometrics*, 44(3), 837-845. — The DeLong test already implemented. Results (p=0.024 vs BIS) go in the results section.
- Drehmann, M., & Juselius, M. (2014). Evaluating early warning indicators of banking crises: Satisfying policy requirements. *International Journal of Forecasting*, 30(3), 759-780. — The BIS benchmark that GUHMM beats. The paper's null hypothesis is that GUHMM AUROC = BIS AUROC.
- Forbes, K. J., & Rigobon, R. (2002). No contagion, only interdependence: Measuring stock market comovements. *Journal of Finance*, 57(5), 2223-2261. — The Forbes-Rigobon test already implemented and showing GFC + Euro crisis as contagion episodes.

**Docker and reproducibility:**
- Boettiger, C. (2015). An introduction to Docker for reproducible research. *ACM SIGOPS Operating Systems Review*, 49(1), 71-79. — The methodological case for Docker in computational research. One paragraph from this paper belongs in the paper's computational reproducibility section.
- Sandve, G. K., Nekrutenko, A., Taylor, J., & Hovig, E. (2013). Ten simple rules for reproducible computational research. *PLOS Computational Biology*, 9(10), e1003285. — Rules 4 (version control), 5 (record execution environment), 6 (store raw data) directly apply to the Docker + Zenodo deliverables.

---

## Workstream A: Black-it Crisis-Specific Calibration

### The Problem

The Keen-Goodwin system has a stable equilibrium at realistic parameter values. Without forcing parameters toward crisis-like dynamics, the Julia simulation runs for 80 quarters and produces stable GDP trajectories with no meaningful crisis probability signal. Sprint 41 revealed this clearly: crisis probabilities from Julia simulations are uniformly ~0.01 across all 23 episodes. The real macro features (credit-to-GDP gap, DSR, VIX, exchange rate movements from FRED/Yahoo) are doing all the predictive work.

This is scientifically important to understand, not just fix: the Keen ODE generates the structural dynamics, but the macro data pipeline identifies the regime. Both components matter, but their contributions must be separated in the paper. Sprint 42 must show that adding crisis-calibrated Julia simulations improves the AUROC beyond the feature-only baseline.

### Pre-Registered Hypotheses

These hypotheses are registered BEFORE implementation. They may not be changed post-hoc.

**H1 (Crisis Severity Matching):** For each of the 5 mandatory crisis episodes (GFC 2008, Euro 2010, Taper Tantrum 2013, COVID 2020, Energy 2022), Black-it calibration will find a `SimulationConfig` that produces a GDP decline trajectory within 1.5 standard deviations of the observed peak-to-trough decline as reported by Laeven & Valencia (2018) and IMF WEO (2009).

**H2 (Simulation Signal Contribution):** Replacing the uniformly-low Julia crisis probability (~0.01) with calibration-derived crisis probabilities will improve the AUROC 4Q above the Sprint 41 baseline of 0.792. The expected mechanism: calibrated simulations identify crisis-like parameter configurations that the feature-only model cannot, producing a higher true positive rate at the same false positive rate.

**H3 (Parameter Identifiability):** The five crisis episodes will require different calibrated parameter configurations. Specifically, the `stress_growth_shock` and `invest_coeff` parameters will differ across crisis types (financial vs. supply-side vs. energy shocks), demonstrating that the Keen ODE system can distinguish mechanistically distinct crisis pathways.

**H4 (Honest Limitation Confirmed):** If H2 is not confirmed (AUROC does not improve), document this as a genuine finding: the feature-based macro signals dominate the Julia simulation signals. This confirms that post-Keynesian dynamics are present in the macro data but the Keen ODE with current calibration does not add independent signal. Report honestly; do not tune further to force an improvement.

### Acceptance Criteria

| Criterion | Requirement | Test |
|-----------|-------------|------|
| AC-A1 | GFC 2008 calibration converges | Black-it best_loss < 5.0 for GFC episode |
| AC-A2 | GDP trajectory within bounds | Simulated peak-to-trough within 1.5 SD of observed (Laeven & Valencia 2018) |
| AC-A3 | All 5 episodes calibrated | Separate `SimulationConfig` stored in PostgreSQL `calibration_runs` table for each |
| AC-A4 | Accuracy evaluation re-run | `accuracy_evaluations` table updated with calibrated-simulation results |
| AC-A5 | AUROC reported honestly | Report new AUROC with 95% CI; report whether it improved vs 0.792 baseline |
| AC-A6 | H3 parameter diversity | Log calibrated param vectors; verify `stress_growth_shock` varies across episodes |
| AC-A7 | All 222 Julia tests pass | `julia --project=engine engine/test/runtests.jl` reports 222/222 |
| AC-A8 | All Python tests pass | `pytest tests/ -q` passes; new calibration tests added |

### Crisis Episode Specifications

The 5 mandatory calibration targets are:

**GFC 2008:**
- Training window: 2002-Q1 to 2007-Q2 (pre-crisis, expanding)
- Validation target: 2007-Q3 to 2009-Q2 (crisis + acute phase)
- Observed GDP decline: -4.3% peak-to-trough (IMF WEO April 2009)
- Key shock mechanism: `stress_growth_shock` + high `invest_coeff` (credit-driven)
- FRED series: GDPC1 for observed trajectory

**Euro Crisis 2010:**
- Training window: 2007-Q1 to 2009-Q4
- Validation target: 2010-Q1 to 2013-Q1 (sovereign spread + GDP deterioration)
- Observed GDP decline: -5.8% for periphery (Laeven & Valencia 2018, EU subsample)
- Key shock mechanism: sovereign risk weight shock (privilege stack removal partial)
- Proxy: Euro area GDP from ECB/IMF series

**Taper Tantrum 2013:**
- Training window: 2010-Q1 to 2013-Q1
- Validation target: 2013-Q2 to 2014-Q1 (EM capital outflow episode)
- Observed GDP decline: EM aggregate -1.8% YoY deceleration (IMF WEO 2014)
- Key shock mechanism: `xccy_basis` widening + `capital_flow` reversal
- This tests the hierarchy tax channel in a capital-flow crisis context

**COVID 2020:**
- Training window: 2017-Q1 to 2019-Q4
- Validation target: 2020-Q1 to 2020-Q4 (acute phase)
- Observed GDP decline: -10.1% Q2 2020 annualized (FRED GDPC1)
- Key shock mechanism: `pn_sector_shocks` (production network, supply-side)
- The production network agent (`enable_production_network = true`) must be active

**Energy Crisis 2022:**
- Training window: 2020-Q1 to 2021-Q4
- Validation target: 2022-Q1 to 2022-Q4 (energy price shock + EUR depreciation)
- Observed GDP decline: Euro area -0.4% (ECB projections, revised) + EUR/USD -14%
- Key shock mechanism: `energy_shock_magnitude` + FX transmission
- The FX + energy agent (`enable_fx = true`) must be active

### Implementation Plan

**File to create:** `src/guhmm/calibration/crisis_calibrator.py`

This module orchestrates crisis-specific calibration. It must:

1. **Load crisis metadata** from the existing scenario library (`src/guhmm/pipeline/scenario_runner.py`) to get crisis dates, severities, and relevant countries.

2. **Build expanding-window training targets** per episode:
   - Call `country_calibrator.get_us_config(conn, before=crisis_start)` for the pre-crisis macro state
   - Fetch FRED GDPC1 quarterly data for the crisis window
   - Compute the observed peak-to-trough GDP decline
   - Store as `target_series = {"gdp": observed_gdp_array}`

3. **Run Black-it calibration** per episode using the existing `GUHMMCalibrator`:
   - `model_func`: the juliacall bridge (`JuliaBridge.run_simulation`)
   - `bounds`: crisis-specific `CalibrationBounds` (tighter ranges for crisis params)
   - `target_series`: observed GDP trajectory from FRED
   - `n_rounds`: 20 (sufficient for 8-parameter crisis space)
   - `batch_size`: 8

4. **Store calibrated configs** in `calibration_runs` PostgreSQL table with:
   - `crisis_id` (e.g., "GFC_2008")
   - `best_params` (JSONB)
   - `best_loss`
   - `observed_gdp_decline`
   - `simulated_gdp_decline`
   - `calibration_date`

5. **Re-run accuracy evaluation** by calling the existing accuracy engine with the calibrated `SimulationConfig` for each episode, replacing the uniformly-low crisis probability with the calibration-derived signal.

6. **Update the accuracy API** (`src/guhmm/api/routes/accuracy.py`) to flag whether results use calibrated or default simulations, so the frontend honesty banners update accordingly.

**Key constraint:** The `GUHMMCalibrator` in `blackit_wrapper.py` already supports a fallback to random search if `black-it` is not installed. The crisis calibrator must work with both the real Black-it library and the fallback, since the CI environment may not have it installed.

**New PostgreSQL table** (add to `scripts/create_calibration_tables.sql`):
```sql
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
```

**New API endpoint** (`src/guhmm/api/routes/calibration.py`):
- `POST /api/v1/calibration/crisis/{crisis_id}` — run calibration for a specific episode
- `GET /api/v1/calibration/crisis` — list all crisis calibration runs
- `GET /api/v1/calibration/crisis/{crisis_id}/latest` — latest calibrated params + loss

**New tests** (`tests/test_crisis_calibration.py`):
- `test_crisis_calibrator_gfc_fallback` — verifies calibration runs with random search fallback
- `test_crisis_calibrator_stores_results` — verifies PostgreSQL write
- `test_crisis_calibrator_gdp_trajectory` — verifies simulated GDP trajectory is in the right direction (negative shock)
- `test_crisis_calibrator_parameter_diversity` — verifies `stress_growth_shock` differs across episodes

---

## Workstream B: RFC 3161 Real Timestamps

### The Problem

The function `request_rfc3161_timestamp()` exists in `engine/src/evidence/serialization.jl` and has been there since Sprint 30. It calls OpenSSL to generate a TSQ and submits it to FreeTSA.org. It has been in graceful-fallback mode (`return nothing`) in practice because OpenSSL availability on Windows/Git Bash was never confirmed and the function was never exercised in a real run.

Sprint 42 must actually exercise it and verify that real TSR responses are obtained and stored.

### Pre-Registered Hypotheses

**H5 (OpenSSL Availability):** OpenSSL is available on the Windows 11 system via Git Bash (installed as part of Git for Windows). The command `openssl version` succeeds in Git Bash. If not, it must be installed before proceeding.

**H6 (FreeTSA.org Reachability):** The endpoint `https://freetsa.org/tsr` is reachable from the development machine. A test request with a known SHA-256 hash returns a non-empty `.tsr` response within 10 seconds.

**H7 (SRM Integrity):** When a simulation run completes and `build_srm()` is called, the `integrity.rfc3161_timestamp` field is populated with a non-null base64-encoded string, not `nothing`. The Sprint 41 evaluation SRM (whichever run has the AUROC 0.792 result) receives a real timestamp.

### Acceptance Criteria

| Criterion | Requirement |
|-----------|-------------|
| AC-B1 | `openssl version` succeeds in Git Bash |
| AC-B2 | Test request to FreeTSA.org returns 200 with `.tsr` response |
| AC-B3 | `request_rfc3161_timestamp(sha256_hash)` returns non-null for a known hash |
| AC-B4 | A real simulation run's SRM has non-null `rfc3161_timestamp` |
| AC-B5 | TSR can be verified: `openssl ts -verify -in <tsr> -queryfile <tsq> -CAfile freetsa.crt` succeeds |
| AC-B6 | The TSR is stored in the `simulation_runs` PostgreSQL table |

### Implementation Plan

**Phase B1: Verify OpenSSL**

In a Git Bash terminal (not Claude Code):
```bash
openssl version
which openssl
openssl ts --help
```

If `openssl ts` is not supported (older Git for Windows ships a stripped OpenSSL), install the full OpenSSL via:
```bash
winget install ShiningLight.OpenSSL
```
And update the PATH in `.bashrc`.

**Phase B2: Test FreeTSA.org Manually**

```bash
# Create a test hash
echo -n "GUHMM Sprint 42 timestamp test" | openssl dgst -sha256 | awk '{print $2}' > test.sha256
HASH=$(cat test.sha256)

# Generate TSQ
openssl ts -query -digest $HASH -sha256 -no_nonce -out test.tsq

# Submit to FreeTSA.org
curl -s -S -H "Content-Type: application/timestamp-query" \
  --data-binary @test.tsq \
  -o test.tsr \
  https://freetsa.org/tsr

# Check response
ls -la test.tsr
openssl ts -reply -in test.tsr -text
```

Document the output in the Obsidian sprint log. If FreeTSA.org is unavailable, try the backup: `https://freetsa.org/tsr` (same endpoint — it has high uptime). If completely unavailable, document and note that the code is correct but the TSA was unreachable at sprint time.

**Phase B3: Julia Integration Test**

Add a Julia test to `engine/test/runtests.jl` (as a skippable integration test):

```julia
@testset "T_RFC3161: Real timestamp (integration, skippable)" begin
    test_hash = "a" ^ 64  # 64-char hex string
    result = SerializationMod.request_rfc3161_timestamp(test_hash)
    # Note: result may be nothing if network/OpenSSL unavailable
    @info "RFC 3161 result: $(result !== nothing ? "SUCCESS ($(length(result)) chars base64)" : "SKIPPED (network/OpenSSL unavailable)")"
    # We do not @test result !== nothing because CI may not have internet
    # The test documents that the function was exercised
    @test true  # always passes — documents the attempt
end
```

**Phase B4: Stamp the Sprint 41 SRM**

The Sprint 41 accuracy evaluation produced a real SRM with real results (AUROC 0.792). If this SRM was written to disk or the database, retroactively apply a timestamp:

```julia
# In a Julia REPL or script:
using GUHMM
srm_json = read("path/to/GUHMM-SRM-*.json", String)
hash = SerializationMod.compute_integrity_hash(srm_json)
ts = SerializationMod.request_rfc3161_timestamp(hash)
println("Timestamp: $ts")
# Store alongside the SRM
```

If the Sprint 41 SRM file exists on disk, document its path in the Obsidian sprint log alongside the TSR response.

**Phase B5: Download FreeTSA Root Certificate**

For long-term verifiability, download and store the FreeTSA root certificate:
```bash
curl -o docs/freetsa-root.pem https://freetsa.org/files/tsa.crt
```
Store it in `docs/freetsa-root.pem` (not gitignored — it is a public certificate). This allows future verification of any TSR files produced by this codebase.

---

## Workstream C: Paper, Docker, and Reproducibility Archive

### Paper (Quarto)

**File:** `paper/guhmm-paper.qmd`

The paper is a Quarto document that renders to PDF (LaTeX backend). Create the `paper/` directory with:
- `paper/guhmm-paper.qmd` — main document
- `paper/_quarto.yml` — project configuration
- `paper/references.bib` — BibTeX file (all citations in this prompt's literature review section go here)
- `paper/figures/` — generated figures (Mermaid diagrams, results charts)
- `paper/appendices/` — ODD Protocol document, SRM format specification

**Paper structure (sections, in order):**

1. **Abstract** (~250 words): Research question, methodology, key result (AUROC 0.792 [0.589, 0.939], beats BIS at p=0.024), honest limitations (Julia simulations need crisis-specific calibration; Sprint 42 addresses this), and implications.

2. **1. Introduction** (~1,000 words):
   - The gap: DSGE models failed to capture the 2008 crisis because they exclude the five institutional features that caused it
   - The contribution: GUHMM is the first AB-SFC model to integrate all six pillars simultaneously
   - Road map: Section 2 reviews the literature, Section 3 describes the model, Section 4 presents the validation, Section 5 discusses
   - Do NOT name a specific target journal

3. **2. Literature Review and Positioning** (~1,500 words):
   - Section 2.1: Post-Keynesian and SFC foundations (Godley & Lavoie 2007, Keen 1995, Minsky 1986)
   - Section 2.2: Existing AB-SFC models and their gaps (BeforeIT.jl, EURACE, DebtRank — what they model, what they omit)
   - Section 2.3: Institutional features GUHMM adds (sovereign privilege stack: Basel III, Solvency II, LDI; primary dealer oligopoly; C6 swap lines)
   - Section 2.4: Early warning system literature (Drehmann & Juselius 2014; BIS credit gap as benchmark; Holopainen & Sarlin 2017 on ML classifiers)
   - Explicitly state the five institutional dimensions and why no existing model integrates all five

4. **3. Model Description (ODD Protocol)** (~2,500 words):
   - Follow Grimm et al. (2020) ODD structure exactly: Overview (Purpose, Entities/State Variables/Scales, Process Overview and Scheduling), Design Concepts (Basic Principles, Emergence, Adaptation, Objectives, Learning, Prediction, Sensing, Interaction, Stochasticity, Collectives, Observation), Details (Initialisation, Input Data, Submodels)
   - State all 16 agent types with behavioral rules (reference CLAUDE.md agent-types.md)
   - State the SFC constraint and how it is architecturally enforced
   - Do NOT expose exact calibration parameter values — show ranges and cite sources

5. **4. Validation and Results** (~2,000 words):
   - Section 4.1: Data and evaluation design (180,126 observations, 23 episodes, expanding window, FRED + Yahoo sources)
   - Section 4.2: AUROC results (Table: GUHMM 4Q/8Q, BIS credit gap, ECB d-SRI, with DeLong p-values and 95% CI)
   - Section 4.3: Contagion channel evidence (Table: 4 channels, delta AUROC, significance; Forbes-Rigobon results)
   - Section 4.4: Global cycle and hierarchy tax (PC1 79.5% confirming Rey 2015; EMBI+ correlation r=0.778 p<0.0001)
   - Section 4.5: Honest limitations (batting average 0.48, PARTIAL verdict; Julia simulation crisis probabilities pre-Sprint-42; what Sprint 42 Black-it calibration addresses)

6. **5. Discussion** (~1,000 words):
   - What the results mean for the heterodox research programme
   - The compound interaction hypothesis: is the privilege stack larger than the sum of its parts?
   - Anticipated critiques (Shaikh: empirical regularities more fundamental than institutional architecture — response: institutions modulate value-theoretic dynamics, the two are complementary)
   - Lucas Critique acknowledgment: if a CB acts on GUHMM predictions, the predictions become partially self-defeating
   - Limitations and future work (full Black-it calibration per crisis, GPU Monte Carlo, Tier 17 climate/geopolitical agents)

7. **6. Conclusion** (~300 words): Summary of contribution, implications for policy, call for institutional heterodox modelling as complement to DSGE

8. **References** — APA 7th, all cited papers

9. **Appendix A: ODD Protocol Full Specification** — complete formal ODD document

10. **Appendix B: Simulation Run Manifest Format** — SRM JSON schema

11. **Appendix C: Data Provenance** — all 31 FRED/Yahoo/BIS/ECB/IMF series with download dates and vintage documentation

**Quarto build command:**
```bash
cd /c/ClaudeProjects/GUHMM/V2/paper
quarto render guhmm-paper.qmd --to pdf
```

If Quarto is not installed: `winget install Posit.Quarto`

### Docker Deployment

**File:** `docker-compose.yml` (project root)

The compose file must bring up all five services:

```yaml
version: "3.9"
services:
  db:
    image: timescale/timescaledb-ha:pg17-latest
    # ... volumes, env, healthcheck

  neo4j:
    image: neo4j:2026.02.2
    # ... volumes, env, healthcheck

  api:
    build:
      context: .
      dockerfile: Dockerfile.api
    # ... depends_on db + neo4j, port 8000

  frontend:
    build:
      context: frontend/
      dockerfile: Dockerfile.frontend
    # ... port 3000

  engine:
    build:
      context: engine/
      dockerfile: Dockerfile.engine
    # ... Julia 1.12.5
```

**Dockerfiles to create:**
- `Dockerfile.api` — Python 3.12 slim, installs `src/guhmm/` + dependencies
- `Dockerfile.frontend` — Node 20 + pnpm, builds React SPA, serves via nginx
- `Dockerfile.engine` — Julia 1.12.5 official image, precompiles GUHMM package

**Key Docker rules:**
- Pin all image versions explicitly (no `:latest` for anything except TimescaleDB HA which has a version-named tag)
- All secrets via environment variables (never in Dockerfiles or compose files)
- Healthchecks on db and neo4j before api starts
- `docker-compose up --build` must produce a working system in < 10 minutes on first run

### Zenodo Archive and DOI

Create a `.zenodo.json` file in the project root for automated deposit:

```json
{
  "title": "GUHMM V2: Global Unified Heterodox Macroeconomic Model",
  "description": "AB-SFC simulation engine for the post-1971 international monetary system. 767 institutions, 16 agent types, 20 countries, 23-crisis historical validation. Julia 1.12.5 + Python 3.12.10 + React 19.",
  "creators": [{"name": "Ali, Muhammad Aftab", "affiliation": "Independent Researcher"}],
  "keywords": ["agent-based model", "stock-flow consistent", "post-Keynesian", "heterodox macroeconomics", "financial crisis", "early warning system"],
  "license": "MIT",
  "upload_type": "software",
  "access_right": "open"
}
```

Actual Zenodo deposit requires a browser session (PI action, not Claude Code). Document the steps in the sprint log.

### OpenTimestamps (Optional, if time permits)

If OpenTimestamps (`ots` CLI tool) is available:
```bash
pip install opentimestamps-client
ots stamp GUHMM-SRM-*.json
ots upgrade GUHMM-SRM-*.json.ots
```
This provides blockchain anchoring of the primary SRM file. If `ots` is not available, mark as deferred — it is not blocking for publication.

---

## Risk Register

| # | Risk | Probability | Impact | Mitigation |
|---|------|-------------|--------|------------|
| R1 | Black-it calibration does not converge for one or more episodes | Medium | High — H1 not met | Use fallback random search; accept partial calibration (3 of 5 episodes); document explicitly |
| R2 | AUROC does not improve after calibration (H2 not confirmed) | Medium | Medium — honest negative result | Report as genuine finding per H4; do not tune further |
| R3 | FreeTSA.org is unreachable at sprint time | Low | Medium — B-tier deliverable | Document the attempt; record that the code is correct but TSA was unavailable; timestamps can be obtained post-sprint |
| R4 | OpenSSL on Windows/Git Bash does not support `ts` subcommand | Low | Medium | Install full OpenSSL via winget; document installation step |
| R5 | Quarto PDF rendering fails (LaTeX packages missing) | Medium | Low — paper content more important than PDF | Generate HTML render first; fix LaTeX dependencies as time permits |
| R6 | Docker build exceeds 10 minutes or fails | Medium | Low — not blocking for publication | Write docker-compose.yml + Dockerfiles; test build locally; note any remaining issues in documentation |
| R7 | juliacall bridge fails during calibration loop (subprocess fallback slow) | Low | High — calibration takes hours | Use subprocess fallback; run overnight; pre-calibrate GFC 2008 as first priority |
| R8 | Sprint scope exceeds a single session | High | Low — deliverables are clearly prioritised | Follow priority order: Workstream A > Workstream B > Workstream C (paper) > Docker > Zenodo |

**Priority order** (if time pressure forces choices):
1. Workstream A: at least GFC 2008 calibration must succeed (the most important result for publication)
2. Workstream B: RFC 3161 timestamp verification (AC-B1 through AC-B4 minimum)
3. Workstream C: Paper introduction + ODD methodology section (core publication deliverable)
4. Docker deployment (reproducibility)
5. Zenodo archive (post-sprint PI action)

---

## Acceptance Criteria Summary

### Must-Have (publication blockers if missing)

| ID | Criterion |
|----|-----------|
| AC-A1 | GFC 2008 Black-it calibration converges (loss < 5.0) |
| AC-A2 | GFC 2008 simulated GDP decline within 1.5 SD of observed |
| AC-A5 | Updated AUROC reported honestly with 95% CI and comparison to Sprint 41 baseline |
| AC-B1 | OpenSSL `ts` subcommand confirmed working in Git Bash |
| AC-B3 | `request_rfc3161_timestamp()` returns non-null for a real hash |
| AC-C1 | `paper/guhmm-paper.qmd` exists with all 6 sections populated |
| AC-C2 | ODD Protocol appendix complete per Grimm et al. (2020) |
| AC-C3 | All 222 Julia tests pass |
| AC-C4 | All Python tests pass (779+ baseline, new tests added) |

### Should-Have (important but not publication blockers)

| ID | Criterion |
|----|-----------|
| AC-A3 | All 5 crisis episodes calibrated |
| AC-A6 | Parameter diversity across episodes confirmed |
| AC-B4 | Sprint 41 SRM retroactively timestamped |
| AC-B5 | TSR verifiable with `openssl ts -verify` |
| AC-C4 | `docker-compose.yml` and all three Dockerfiles present and building |
| AC-C5 | `.zenodo.json` populated |

### Nice-to-Have

| ID | Criterion |
|----|-----------|
| AC-C6 | Quarto PDF renders without errors |
| AC-C7 | OpenTimestamps `.ots` file generated for primary SRM |
| AC-C8 | `freetsa-root.pem` stored in `docs/` |

---

## Sprint Close Protocol

This sprint requires the full two-phase close described in the project memory. Do not abbreviate it because this is the final sprint.

### Phase 1: Update All 8 Systems

1. **CLAUDE.md** — Add Sprint 42 to completed sprints table. Update test counts, file counts, API endpoint count (2 new endpoints expected), frontend route count (unchanged). Update the "Current Sprint" section to reflect completion.

2. **`docs/claude/sprint-roadmap.md`** — Add Sprint 42 row to the completed sprints table with: status COMPLETE, date, summary of results (actual AUROC after calibration, paper sections written, Docker status).

3. **`docs/claude/tech-stack.md`** — Add Sprint 42 API endpoints (`POST /api/v1/calibration/crisis/{crisis_id}`, `GET /api/v1/calibration/crisis`). Update Python dependencies if any added. Add `paper/` to the directory structure.

4. **Obsidian vault** — Write `C:\ClaudeProjects\GUHMM\GUHMM-Research\sprints\sprint-42-close.md` with:
   - Actual vs pre-registered hypothesis outcomes (H1-H7)
   - AUROC result after calibration (vs Sprint 41 baseline 0.792)
   - RFC 3161 timestamp status
   - Paper completion status
   - Honest assessment of what is and is not publication-ready

5. **Notion** — Update Sprint 42 row in the Project Hub from PLANNED to COMPLETE. Add AUROC result, paper status, Docker status.

6. **Linear** — Close all Sprint 42 tickets.

7. **Memory** — Save `project_sprint42_complete.md` in the memory store with the summary.

8. **Git** — Final commit on `feature/sprint-42-final`, then merge to `main`:
   ```bash
   git add -A
   git commit -m "feat(calibration): Sprint 42 — Black-it crisis calibration + RFC 3161 + paper + Docker"
   git checkout main
   git pull --rebase origin main
   git merge --no-ff feature/sprint-42-final
   git push origin main
   git tag -a v2.42.0 -m "Sprint 42 complete — final sprint before publication"
   git push origin v2.42.0
   ```

### Phase 2: Parallel Audit

After Phase 1, run the code-reviewer and security-auditor agents in parallel:
- Code reviewer: verify Julia tests pass, Python tests pass, no direct stock assignments, no SQL string interpolation
- Security auditor: verify no secrets in new files, no API keys in paper, no exact calibration values exposed in paper

Fix any gaps identified. Mark sprint "AUDITED AND CLOSED" in Notion.

---

## Commit Conventions

All commits on this branch must follow conventional commits:
- `feat(calibration): add crisis-specific Black-it calibration module`
- `feat(evidence): verify RFC 3161 timestamps against FreeTSA.org`
- `feat(paper): add ODD methodology section to Quarto document`
- `feat(docker): add docker-compose.yml with all five services`
- `fix(calibration): handle subprocess fallback in crisis calibrator`
- `test(calibration): add crisis calibration acceptance tests`
- `docs(sprint-42): update CLAUDE.md with sprint 42 completion`

Do NOT add `Co-Authored-By:` or any AI attribution. Every commit is authored by Muhammad Aftab Ali.

---

## What NOT to Do

- Do NOT modify V1 files (`C:\ClaudeProjects\GUHMM\V1\`)
- Do NOT force-push to `main`
- Do NOT name a specific peer-reviewed journal — write "target heterodox economics journal" throughout
- Do NOT add `Co-Authored-By: Claude` to any git commit
- Do NOT set stock variables directly — all changes via ledger functions
- Do NOT use string interpolation in SQL or Cypher queries
- Do NOT read `.env` files
- Do NOT claim the model is "complete" or "validated" without the honest limitations section — the batting average is 0.48 (PARTIAL) and must be reported as such
- Do NOT skip the pre-registered hypotheses section in the Obsidian sprint plan
- Do NOT tune calibration beyond 5 rounds per episode without documenting the theoretical justification in the iteration log
- Do NOT expose exact calibration parameter values, exposure matrix entries, or contagion channel weights in the paper — these are IP

---

## Appendix: Key File Locations

For reference during implementation:

| File | Purpose |
|------|---------|
| `src/guhmm/calibration/blackit_wrapper.py` | Existing Black-it wrapper — extend, do not rewrite |
| `src/guhmm/calibration/country_calibrator.py` | Country config from FRED — foundation for crisis calibrator |
| `src/guhmm/calibration/keen_estimator.py` | Keen ODE parameter estimation — reuse in crisis calibrator |
| `src/guhmm/calibration/julia_bridge.py` | juliacall bridge — `JuliaBridge.run_simulation()` |
| `src/guhmm/calibration/julia_subprocess.py` | Subprocess fallback — used when juliacall fails |
| `engine/src/evidence/serialization.jl` | `request_rfc3161_timestamp()` — the function to exercise |
| `engine/src/evidence/database.jl` | `write_srm_to_db!()` — stores SRM to PostgreSQL |
| `engine/test/runtests.jl` | Add RFC 3161 integration test here |
| `tests/test_api_sprint41.py` | Latest Python API tests — extend for Sprint 42 |
| `scripts/create_calibration_tables.sql` | Add `crisis_calibration_runs` table here |
| `src/guhmm/api/routes/calibration.py` | Add 2 new calibration endpoints here |
| `src/guhmm/pipeline/scenario_runner.py` | Crisis episode metadata source |
| `docs/claude/sprint-40.5-prompt.md` | Format reference for this document |
