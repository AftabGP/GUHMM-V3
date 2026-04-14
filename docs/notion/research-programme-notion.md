# GUHMM Research Programme

> **This is the master Notion page content — to be created as a TOP-LEVEL page in the GUHMM Project Hub (parent of the existing Sprint Tracker, Decision Log, and Test Registry).**
> **Notion parent page ID**: 3349148e55a481b9bd36c50230df6244

---

## Principal Investigator

**Muhammad Aftab Ali**, BSc, MSc (Economics)

## Research Title

The Global Unified Heterodox Macroeconomic Model (GUHMM): An Agent-Based Stock-Flow Consistent Framework for Analysing the Structural Architecture of Post-1971 Global Finance

## Central Research Question

To what extent does the regulatory and institutional architecture of the post-1971 international monetary system — specifically the compound interaction of sovereign debt privilege, primary dealer oligopoly, OTC derivatives price discovery, central bank swap line hierarchy, and endogenous credit-money dynamics — produce structurally determined outcomes that cannot be captured by representative-agent equilibrium models?

---

## The Literature Gap

No existing macroeconomic model integrates all five institutional dimensions:

| Feature | DSGE | Godley-Lavoie | Keen-Minsky | EURACE | BeforeIT | **GUHMM** |
|---------|:---:|:---:|:---:|:---:|:---:|:---:|
| Endogenous money + interest gap | No | Yes | Yes | Partial | Partial | **Yes** |
| International hierarchy + swap lines | No | No | No | No | No | **Yes** |
| Derivatives price discovery | No | No | No | No | No | **Yes** |
| Individual primary dealers | No | No | No | No | No | **Yes** |
| Compound privilege stack | No | Partial | No | No | No | **Yes** |

## The Six Pillars

### Pillar 1: Credit-Money Structural Tendency
97% of money created as bank debt (BoE 2014). Interest never simultaneously created.
- **Measurement M1**: Debt Gap
- **Status**: Keen ODE operational (Sprint 15, 22)

### Pillar 2: Sovereign Privilege Stack
10 regulatory dimensions give domestic sovereign debt uniquely preferential treatment.
- **Measurement M3**: Hierarchy Tax (~726 bps V1, needs EMBI+ validation)
- **Status**: 29 heterogeneous G-SIBs (Sprint 23), insurer + pension (Sprint 22)

### Pillar 3: Primary Dealer Oligopoly
8 banks straddle 6 sovereign markets. 4 US banks control 87.3% of $223.5T derivatives notional.
- **Measurement M2**: Dealer Bottleneck (HHI)
- **Status**: 8 DealerAgents implemented (Sprint 24)

### Pillar 4: C6 Swap Line Hierarchy
Permanent unlimited swap lines since Oct 2013: Fed-ECB-BoE-BoJ-BoC-SNB.
- **Measurement M3**: Hierarchy Tax (shared with Pillar 2)
- **Status**: Multi-country module operational (Sprint 15, 22)

### Pillar 5: OTC Price Discovery
$699T OTC derivatives market. Swap rates lead bond yields — the tail wags the dog.
- **Measurement M4**: Granger causality (swap rates -> bond yields)
- **Status**: **CONFIRMED p < 0.05 (Sprint 24)** — the model's most important result

### Pillar 6: Intervention Asymmetry
CB balance sheets: $5T (2008) -> $32T peak. QE takes months; QT takes years.
- **Measurement M5**: Intervention Ratchet
- **Status**: Partial (Sprint 29 target)

---

## Five Core Measurements

| ID | Measurement | Definition | Status |
|----|-------------|-----------|--------|
| M1 | Debt Gap | Debt growth - money supply growth | Operational |
| M2 | Dealer Bottleneck | HHI of bond intermediation | Implemented |
| M3 | Hierarchy Tax | EM cost - C6 average (bps) | V1: ~726 bps |
| M4 | Derivatives Tail Wags Dog | Granger F-stat | **CONFIRMED** |
| M5 | Intervention Ratchet | QE rate / QT rate | Partial |

## Eight Open Research Questions

| # | Question | Status | Target |
|---|---------|--------|--------|
| Q1 | Privilege stack as single bps number? | Open | Sprint 29 |
| Q2 | Swap line enforcement mechanism? | Open | Sprint 29 |
| Q3 | Derivatives tail wags dog? | **RESOLVED** | Sprint 24 |
| Q4 | Minimum dealer granularity? | **RESOLVED** | Sprint 23 |
| Q5 | Japan counterexample? | Open | Sprint 29 |
| Q6 | Basel exemption removal crisis? | Open | Sprint 29 |
| Q7 | 2022 UK LDI crisis endogenous? | Open | Sprint 26-29 |
| Q8 | How to treat China? | Open | Sprint 29 |

## Research Programme Chronology

| Phase | Period | Achievement |
|-------|--------|-------------|
| Genesis | Feb-Mar 2026 | 7 literature surveys, ~400 parameters, 6-pillar thesis |
| Sprint 0-13 (V1) | Mar 2026 | Python ontology + simulation. 420 inst, 25/25 tests, 21,423 LOC |
| Sprint 14-15 | Mar 2026 | PostgreSQL/Neo4j + Julia bootstrap. 30/30 tests |
| Sprint 16-21 (Phase A) | Mar-Apr 2026 | Ontology: 767 inst, 235 params, 1,840 rels. 268/268 tests |
| Sprint 22-24 (Phase B) | Apr 2026 | SFC rewrite, 29 G-SIBs, 8 dealers, **Pillar 5 confirmed**. 48/48 tests |
| Sprint 25-29 | Planned | HedgeFund, MMF, RealEstate, FX, calibration |
| Sprint 30-36 (Phase C) | Planned | Web platform, paper |

## Crisis Dynamics Requirements (Sprints 25-29)

1. Sovereign-Bank Doom Loop (2010 Euro)
2. Collateral Spiral (March 2020)
3. CRA Cliff Effect (fallen angels)
4. LDI Spiral (Sept 2022 UK)
5. Swap Line Activation (Dec 2008)
6. Minsky Cycle (2004-2008 US)

## Anticipated Critiques

- **Shaikh**: Institutional form vs value-theoretic content -> complementary, not competing
- **Mattei**: Power as analytical primitive -> GUHMM encodes + quantifies power relations

## Documentation Links

- **Obsidian**: research/research-programme.md (master), research/vault-index.md (navigation)
- **V2 Repo**: docs/claude/research-foundation.md
- **Linear**: Research Foundation epic (to be created)

---

> *Sub-pages to create under this master page:*
> 1. Literature Gap Analysis
> 2. Empirical Evidence Base
> 3. Regulatory Architecture (with parameter tables)
> 4. Academic Critique and Response
> 5. Open Research Questions (with status tracking)
> 6. Privilege Stack Methodology
> 7. Crisis Dynamics Specifications
> 8. Sprint 0-13 History
> 9. Parameter Corrections Register
