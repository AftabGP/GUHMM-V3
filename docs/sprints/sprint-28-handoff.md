# Sprint 28 Handoff — Production Network

**Dates**: 2026-04-02
**Status**: Complete

## Completed

- **ProductionNetworkMod** (`engine/src/agents/production_network.jl`, 446 lines): 20 ISIC Rev.4 sectors with Leontief IO decomposition. Sector codes matching Sprint 19 ontology taxonomy (AGRI through PUBLIC). GDP shares calibrated to OECD STAN averages for advanced economies (sum to 1.0).
- **IO Technical Coefficient Matrix**: 20x20 matrix A from Sprint 19 ontology's 40 inter-sectoral edges (top-2 suppliers per sector) plus diagonal self-use (0.05-0.08). Hawkins-Simon condition validated (column sums < 1.0, spectral radius < 1.0).
- **Leontief Inverse**: L = (I - A)^{-1} computed once at initialization. Used for demand-pull shock propagation: x = L * d.
- **Supply Chain Shock Propagation**: `propagate_supply_shock!()` applies sector-specific shocks through Leontief inverse, computing indirect effects on all sectors and aggregate output multiplier.
- **Capacity Recovery**: Sector-specific mean-reversion rates (manufacturing 0.15/q, services 0.10/q, hospitality 0.07/q) create K-shaped recovery dynamics.
- **Credit-Production Channel** (Bigio & La'O 2020): `compute_credit_allocation!()` distributes lending across sectors proportional to output, with credit constraints binding under banking stress.
- **Simulation Step 1.5**: Inserted between Keen ODE (Step 1) and wages (Step 2). Decomposes aggregate GDP across 20 sectors, propagates IO shocks, feeds modified aggregate back.
- **Step 9 Credit Hook**: After existing lending, computes sectoral credit allocation modulated by banking system CET1 stress indicator.
- **Toggle Architecture**: `enable_production_network::Bool = true` in SimulationConfig, with `pn_shock_quarter` and `pn_sector_shocks` for crisis scenarios.
- **OFF-SFC Design**: Production network modulates REAL output variables only. No new financial stocks, no new balance sheet entries, no modifications to the 5 paired SFC identities at Step 14.
- **CD-7 COVID Supply Chain Crisis**: Differentiated sectoral lockdowns (HOSPITALITY -30%, TRANSPORT -20%, MACHINERY -15%, etc.) propagate through IO matrix. K-shaped recovery confirmed (ICT fast, hospitality slow).
- **12 new tests** (T85-T96) across 6 categories: construction, Leontief mechanics, shock propagation, credit channel, COVID crisis, integration + backward compatibility.
- **96/96 tests (850 assertions)** — 0 bugs encountered.

## Not Completed (carry forward)

- **Ghosh supply-push model**: Standard Leontief L = (I-A)^{-1} propagates demand shocks UPSTREAM (to suppliers). For downstream propagation (supply constraints), Ghosh inverse G = (I-B)^{-1} needed. Deferred to Sprint 29.
- **Jurisdiction-specific IO coefficients**: Currently all 7 jurisdictions use same IO structure. Sprint 19 deferred per-jurisdiction calibration.
- **Sectoral employment data**: `EMPLOYS_LABOR_FROM` edges defined in enum but no data populated.
- **Trade flow volumes**: Cross-border bilateral trade edges lack value data.
- **Repo market for HF/MMF/mREIT funding**: Carry-forward from Sprint 27.
- **DTI sensitivity tuning**: Carry-forward from Sprint 27.
- **CES production function**: Current model uses Leontief (perfect complements). Baqaee & Farhi (2019) nonlinear amplification requires CES with elasticity < 1.

## Key Decisions

- **Decomposition layer, not replacement**: Keen ODE remains the macro growth engine. ProductionNetwork operates as a modulation layer that distributes aggregate output across sectors. This follows Poledna et al. (2023) / BeforeIT.jl pattern.
- **OFF-SFC by design**: Sectors do not hold financial stocks. Credit allocation is informational (modulates capacity_utilization for next quarter) rather than creating new money. This avoids SFC complications and keeps the production layer cleanly separated from the financial layer.
- **Integer sector indices**: Used `const AGRI = 1` etc. instead of `@enum SectorCode` to avoid complications with `@kwdef` struct defaults for `Vector{Tuple{SectorCode,Float64}}`.
- **Demand-pull Leontief only**: Standard L = (I-A)^{-1} propagates demand shocks to upstream suppliers. Supply-side (downstream) propagation via Ghosh model deferred.
- **Recovery rates by sector type**: Manufacturing (0.15/q) > services (0.10/q) > hospitality (0.07/q). Creates K-shaped recovery observed in 2020-2021 data.

## Technical Debt Introduced

- **Panic premium coefficient (0.5)** — carried from Sprint 25, needs calibration against March 2020 data
- **Linear IO model**: Leontief is linear — combined shocks = sum of individual shocks. True nonlinear amplification requires CES production functions (Baqaee & Farhi 2019)
- **Uniform IO matrix across jurisdictions**: Same A matrix for all 7 countries; should differ (e.g., Germany has higher manufacturing IO density)
- **No sectoral price dynamics**: Sectors produce output quantities but no sector-specific price levels
- **Recovery rates assumed**: No empirical calibration of sector-specific recovery speeds

## Dependencies for Next Sprint

- Sprint 29 (Multi-Country Scale-Up) will need:
  - Jurisdiction-specific IO matrices (calibrated from OECD ICIO per country)
  - Black-it calibration targets: sectoral GDP shares, credit allocation patterns
  - Sobol sensitivity analysis: which of the 20x20 IO coefficients most affect aggregate dynamics
  - Validate hierarchy tax vs actual EMBI+ spreads with production network active

## Files Changed

### New files (2)
- `engine/src/agents/production_network.jl` — 446 lines, ProductionNetworkMod
- `docs/sprints/sprint-28-handoff.md` — this file

### Modified files (4)
- `engine/src/GUHMM.jl` — +16 lines (include, import, export for ProductionNetworkMod)
- `engine/src/simulation.jl` — +80 lines (Step 1.5, config, results, init, credit hook)
- `engine/test/runtests.jl` — +523 lines (T85-T96, 12 new tests, header update)
- `CLAUDE.md` — Sprint 28 entry, updated counts

### Totals
- 5 files changed, +1,066 lines, -12 lines

## Cumulative Engine Metrics

| Metric | S27 | S28 | Delta |
|--------|-----|-----|-------|
| Source files | 23 | 24 | +1 |
| Source LOC | ~4,058 | ~4,584 | +526 |
| Agent/system modules | 15 | 16 | +1 |
| Simulation steps | 20 | 21 (Step 1.5) | +1 |
| Tests | 84 | 96 | +12 |
| Assertions | 640 | 850 | +210 |

## Theoretical References

- Leontief (1941): Input-output technical coefficients — mathematical foundation
- Acemoglu, Carvalho, Ozdaglar & Tahbaz-Salehi (2012): Network origins of aggregate fluctuations — shock propagation via IO structure
- Baqaee & Farhi (2019): Nonlinear amplification through production networks with complementarities
- Gabaix (2011): Granular origins — large sectors drive disproportionate aggregate fluctuations
- Bigio & La'O (2020): Financial frictions distort production networks — credit-production feedback
- Poledna et al. (2023): Austrian ABM with IO tables — architecture validation
- Inoue & Todo (2019): COVID supply chain propagation
- Barrot & Sauvagnat (2016): Firm-level supply chain disruption amplification
