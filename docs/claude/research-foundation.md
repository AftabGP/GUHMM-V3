# GUHMM V2 — Research Foundation

**Principal Investigator**: Muhammad Aftab Ali, BSc, MSc (Economics)
**Target Journal**: Peer-reviewed heterodox economics journal (post-Keynesian, institutionalist)

## Central Research Question

To what extent does the regulatory and institutional architecture of the post-1971 international monetary system — specifically the compound interaction of sovereign debt privilege, primary dealer oligopoly, OTC derivatives price discovery, central bank swap line hierarchy, and endogenous credit-money dynamics — produce structurally determined outcomes that cannot be captured by representative-agent equilibrium models?

## The Literature Gap

No existing macroeconomic model integrates all five institutional dimensions simultaneously:

1. Endogenous money creation with balance-sheet-level interest-money gap tracking
2. International monetary hierarchy with swap line network topology
3. OTC derivatives feedback where swap rates endogenously lead cash bond yields
4. Primary dealer intermediation with individually modelled G-SIBs
5. Compound regulatory privilege stack with multiplicative (not additive) interactions

Models assessed: DSGE (Smets-Wouters, FRB/US), Godley-Lavoie SFC, Keen-Minsky, EURACE, BeforeIT.jl, DebtRank. None fill this gap.

## Five Core Measurements

| ID | Measurement | Definition | Status |
|----|-------------|-----------|--------|
| M1 | Debt Gap | Aggregate debt growth - money supply growth | Keen ODE operational |
| M2 | Dealer Bottleneck | HHI of bond market intermediation | DealerAgent implemented (Sprint 24) |
| M3 | Hierarchy Tax | EM borrowing cost - C6 average (bps) | V1: ~726 bps (needs EMBI+ validation) |
| M4 | Derivatives Tail Wags Cash Dog | Granger F-stat: swaps → bonds | **CONFIRMED p < 0.05 (Sprint 24)** |
| M5 | Intervention Ratchet | QE expansion / QT contraction rate | Partial (Sprint 29) |

## Eight Open Research Questions

| # | Question | Status | Target |
|---|---------|--------|--------|
| Q1 | Can the privilege stack be expressed as a single bps number? | Open | Sprint 29 |
| Q2 | What is the swap line enforcement mechanism? | Open | Sprint 29 |
| Q3 | Does the derivatives tail genuinely wag the cash dog? | **RESOLVED** (Sprint 24) | — |
| Q4 | Minimum granularity for dealer concentration? | **RESOLVED** (Sprint 23) | — |
| Q5 | How to handle the Japan counterexample (234.9% debt/GDP)? | Open | Sprint 29 |
| Q6 | Would removing Basel sovereign exemption trigger a crisis? | Open | Sprint 29 |
| Q7 | Can the model generate the 2022 UK LDI crisis endogenously? | Open | Sprint 26-29 |
| Q8 | How to treat China? | Open | Sprint 29 |

## Parameter Corrections Pending

From primary source verification (Obsidian: `misc/Sovereign privilege stack verification`):

- BBB corporate RW: 75% (not 100%) — BCBS d424
- Basel large exposure standard: BCBS 283 (not d295)
- Swiss govt debt/GDP: 37-41% (not 28-30%)
- Italian bank sovereign holdings: ~EUR 370B (not 387B)
- UK FSCS coverage: GBP 120K (raised Dec 2025)

Apply when relevant ontology data files are next modified.

## Six Crisis Dynamics (Sprints 25-29 Requirements)

1. **Sovereign-Bank Doom Loop** — 2010 Euro crisis validation
2. **Collateral Spiral** — March 2020 dash-for-cash validation
3. **CRA Cliff Effect** — Fallen angel forced selling
4. **LDI Spiral** — September 2022 UK mini-budget validation
5. **Swap Line Activation Cascade** — December 2008 validation
6. **Minsky Cycle** — 2004-2008 US credit cycle validation

Formal specifications: Obsidian `research/crisis-specifications.md`

## Anticipated Critiques

- **Shaikh**: Empirical regularities more fundamental than institutional architecture → Response: Institutional features *modulate* value-theoretic dynamics; the two are complementary
- **Mattei**: Power dynamics should be analytical primitive → Response: GUHMM ontology *encodes* power relations (8-bank oligopoly, C6 exclusivity); counterfactuals make them quantifiable

## Foundational Research Archive

All pre-Sprint 14 research is in the Obsidian vault (`C:\ClaudeProjects\GUHMM\GUHMM-Research\`):
- `research/` — 11 synthesized academic notes with wikilinks
- `genesis/` — 17 foundational research documents (literature surveys, regulatory mapping, parameter identification)
- `misc/` — 11 implementation documents (verification, lifecycle roadmap, build handoffs)
- `sprints/` — Sprint plans (13-24) and close notes
- `tests/` — Test narratives and registry

Full vault navigation: Obsidian `research/vault-index.md`
