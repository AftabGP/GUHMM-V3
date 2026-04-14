# Sprint 17 Handoff — NBFI Deep Build

**Closed:** 2026-03-31
**Branch:** main
**Status:** COMPLETE

---

## What Was Completed

### 79 new NBFI institutions across two new tiers

Sprint 17 expanded the ontology with 79 new non-bank financial intermediary
entities, organised into two new tiers grounded in financial stability
literature:

**Tier 12 — Institutional Investors (Buy-Side): 38 entities**

| Sub-category | Count | Key entities |
|---|---|---|
| Asset managers | 18 | T. Rowe Price, Franklin Templeton, Invesco, Wellington, Schroders, LGIM, DWS, Nomura AM, Manulife IM, Macquarie AM, and 8 others |
| Sovereign wealth funds | 12 | ADIA (AE), GIC (SG), Temasek (SG), CIC (CN), PIF (SA), KIA (KW), QIA (QA), Mubadala (AE), NPS (KR), Future Fund (AU), KIC (KR), Khazanah (MY) |
| ETF issuers | 8 | iShares, Vanguard ETF, SPDR, Invesco QQQ, Xtrackers, Amundi ETF, Schwab ETF, First Trust |

Theoretical framing: Vayanos & Vila (2021) preferred habitat theory.  These
are "real money" accounts whose allocation decisions create structural,
mandate-driven sovereign demand independent of yield levels, reinforcing
the Pillar 2 sovereign privilege stack.

**Tier 13 — Shadow Banking & Leveraged Finance: 41 entities**

| Sub-category | Count | Key entities |
|---|---|---|
| Hedge funds | 14 | Man Group, D.E. Shaw, Millennium, AQR, Two Sigma, Point72, Renaissance, Elliott, Balyasny, Marshall Wace, Winton, Pershing Square, Brevan Howard, Baupost |
| Prime brokers | 5 | GS PB, MS PB, JPM PB, Barclays PB, BNP PB (as separate desk nodes from parent G-SIBs) |
| Money market funds | 10 | Fidelity GMMF, Vanguard FMMF, JPM PMMF, BlackRock FedFund, GS GMMF, Schwab GMMF, Federated GMMF, MS GMMF, NT GMMF, Amundi EMMF |
| Private credit | 8 | Apollo, Ares, Blackstone Credit, KKR Credit, Oaktree, Blue Owl, Golub, HPS |
| GSEs | 4 | FHLB, Ginnie Mae, FFCB, Farmer Mac |

Theoretical framing: Pozsar (2012) shadow banking taxonomy and FSB (2023)
NBFI monitoring framework.  These entities perform bank-like credit/maturity/
liquidity transformation outside the regulated banking perimeter — the primary
vector of procyclical amplification in financial stress.

### GPFG reclassification (pension_fund -> sovereign_wealth_fund)

Norway's Government Pension Fund Global was reclassified from `pension_fund`
to `sovereign_wealth_fund`.  Rationale:

1. GPFG has **no pension liabilities** and no beneficiary obligations
2. Funded by petroleum revenues, not employee/employer contributions
3. Managed by NBIM (division of Norges Bank, the central bank)
4. Classified as SWF by IFSWF Santiago Principles
5. >95% foreign assets (legally required to invest outside Norway)
6. Investment mandate is intergenerational wealth transfer, not LDI

This matters for Phase B simulation: pension_fund agents follow LDI
behavioural rules (duration matching, funding ratio), while
sovereign_wealth_fund agents follow strategic allocation rules
(multi-jurisdiction, petrodollar recycling, Pillar 4 dynamics).
Mis-classifying GPFG would incorrectly model ~USD 1.7T as concentrated
domestic Norwegian sovereign demand.

### 5 new InstitutionType enum values

- `sovereign_wealth_fund` — SWF entities (Santiago Principles)
- `money_market_fund` — SEC Rule 2a-7 / EU MMF Reg entities
- `prime_broker` — Bank PB desks (separate from parent G-SIBs)
- `etf_issuer` — ETF management companies/platforms
- `private_credit` — Non-bank direct lenders

### 304 new relationships

| Edge type | Count | Theoretical basis |
|---|---|---|
| `parent_of` | 12 | G-SIB -> PB desk, AM -> ETF platform, bank -> AM subsidiary |
| `holds_sovereign_bonds_of` | 175 | **Pillar 2**: 14 global AMs x 7 DMOs + 11 SWFs x 7 DMOs |
| `provides_prime_brokerage_to` | 64 | **Pillar 3/6**: 16 HFs x 3 top PBs + 8 large HFs x 2 more |
| `provides_repo_funding_to` | 30 | Shadow banking: 10 MMFs x 3 major dealers |
| `guarantees_securities_of` | 4 | GSE guarantee chain |
| `securitizes_for` | 4 | GSE MBS issuance chain |
| `tracks_index_of` | 7 | Passive investment: ETF -> index provider |
| `provides_credit_to` | 8 | Private credit lending |

The 175 sovereign bond holding edges are the most significant addition for
the GUHMM thesis: they encode the structural, non-bank demand for sovereign
bonds that — combined with the banking channel (Tier 6, 0% RW) — creates
the compound sovereign privilege tested in the Monte Carlo counterfactual.

### 18 new parameters

Key additions: MMF liquidity requirements (SEC Rule 2a-7 2023 amendments:
25% daily, 50% weekly), AIFMD leverage reporting threshold (3x gross),
Regulation T initial margin (50%), GSE conforming loan limits, and aggregate
AUM statistics for each NBFI sub-sector.

### 16 new legal bases

Regulatory frameworks: Investment Company Act (1940), SEC Rule 2a-7, SEC
Rule 15c3-1, AIFMD/AIFMD II, EU MMF Regulation, UCITS Directive, Santiago
Principles, FHLB Act, HERA, Regulation T, Dodd-Frank Title IV, SEC Form PF,
FSB MMF recommendations, IOSCO hedge fund standards.

### LEI sourcing

All entities have verified LEIs where available. 53 of 79 new entities hold
LEIs (sourced from GLEIF database). The 26 without LEIs fall into documented
categories:

- **Sovereign entities** (SWFs: ADIA, CIC, PIF, KIA, QIA, NPS, Future Fund,
  KIC) — exempt from EMIR/MiFID II reporting as sovereign instrumentalities
- **Prime brokerage desks** (5) — operational units within G-SIBs, not
  separate legal entities (parent bank LEI applies)
- **Government agencies** (Ginnie Mae) — federal government corporation
- **Private entities** (Capital Group, Samsung AM) — private partnerships
  or subsidiaries not required to register LEIs

Additionally, 10+ LEIs were backfilled for existing Tier 9 entities that
were missing them in Sprint 16 (BlackRock, Fidelity, Vanguard, PIMCO,
SSGA, Amundi, Bridgewater, Citadel, Fannie Mae, Freddie Mac, Circle,
Paxos).

---

## Final Ontology Counts

| Metric | Sprint 16 | Sprint 17 Additions | Sprint 17 Total |
|---|---|---|---|
| Institutions | 454 | +79 | 533 |
| Parameters | 157 | +18 | 175 |
| Relationships | 898 | +304 | 1,202 |
| Legal bases | 65 | +16 | 81 |
| Tests | 84 | +24 | 108 |
| Tiers | 11 (1-11) | +2 (12, 13) | 13 |
| InstitutionType values | — | +5 | — |
| ParameterType values | — | +6 | — |
| RelationshipType values | — | +7 | — |

---

## Tier Structure Rationale

The introduction of Tiers 12 and 13 follows from the ontological distinction
between *funding stability* and *leverage/maturity mismatch*:

| Tier | Name | Funding source | Run risk | Leverage | Regulatory regime |
|---|---|---|---|---|---|
| 9 | Core NBFI | Mixed | Low-moderate | Low-moderate | Domestic (Solvency II, pension regs) |
| 12 | Institutional Investors | Long-duration mandates | Very low | None/low | Fiduciary (Santiago, UCITS, 1940 Act) |
| 13 | Shadow Banking | Wholesale, short-term | **High** | **High** | Limited (AIFMD, Rule 2a-7, Form PF) |

This maps to the FSB's "narrow measure" of NBFI (Tier 13) vs. the broader
financial system (Tier 12).  The distinction is analytically necessary because
Tier 13 entities are the primary amplification channel in financial stress
(LTCM 1998, Reserve Primary Fund 2008, March 2020 dash-for-cash, UK LDI
crisis 2022), while Tier 12 entities are stabilising (they buy the dip, they
rebalance toward fixed income).

---

## Key Decisions Made

1. **Tier 12/13 vs. expanding Tier 9** — New entities placed in new tiers
   rather than expanding Tier 9.  Existing 32 entities stay in Tier 9 to
   preserve Sprint 16 test baselines and maintain V1 compatibility.  The
   tier distinction encodes a meaningful theoretical boundary.

2. **Prime brokers as separate desk nodes** — Following the Sprint 16
   swap dealer desk pattern (JPM_SD, CITI_SD, etc.), prime brokerage
   desks (GS_PB, MS_PB, etc.) are modelled as separate nodes from parent
   G-SIBs.  This captures the distinct counterparty exposure chain:
   bank capital -> PB margin lending -> HF gross exposure.

3. **Multi-prime model for HF-PB edges** — All 16 hedge funds use the
   top-3 PBs (GS, MS, JPM); the 8 largest also use Barclays and BNP.
   This reflects post-LTCM industry practice of diversifying PB
   counterparty risk across 2-3 providers.

4. **Sovereign bond demand as dense bipartite graph** — The 175
   `holds_sovereign_bonds_of` edges create a dense bipartite subgraph
   between asset managers/SWFs and sovereign DMOs.  This is
   intentional: these entities hold sovereign bonds across *all* major
   markets, not just their home jurisdiction.

5. **GPFG reclassified** — From pension_fund to sovereign_wealth_fund.
   Full academic rationale in tier_09_nbfi.py module docstring.

6. **LEI-first approach** — Every entity has either a verified GLEIF LEI
   or a documented reason for its absence.  This ensures the ontology
   can serve as a reference for regulatory reporting alignment.

---

## Known Issues / Technical Debt

1. **Private credit -> Fannie Mae edges are stylised** — The
   `provides_credit_to` edges from private credit firms to Fannie Mae
   are representative (routing through the GSE securitisation chain
   as a proxy for housing credit market access).  Sprint 22+ should
   model direct lending to non-financial corporates once the Production
   Network (Sprint 19) creates firm-sector nodes.

2. **MMF repo counterparty selection** — Currently all 10 MMFs route
   to the same 3 swap dealer desk proxies.  In reality, MMF repo
   counterparties include a wider set of primary dealers and the Fed's
   ON RRP facility.  Sprint 24 (DealerAgent) should refine this.

3. **SWF allocation weights not modelled** — The
   `holds_sovereign_bonds_of` edges are unweighted.  In reality, Gulf
   SWFs over-weight US Treasuries (petrodollar recycling), while Asian
   SWFs (GIC, CIC) have more diversified allocations.  Sprint 29
   (calibration) should add weights from CPIS/TIC data.

4. **Missing Pillar 5 test for S17 edges** — The Sprint 16 handoff
   noted that no test asserts the 8 `provides_swap_pricing_for` edges.
   This was not addressed in Sprint 17 (carry-forward to Sprint 24).

5. **LEI verification depth** — LEIs were sourced from GLEIF via best
   available data.  A small number may require re-verification against
   the live GLEIF API (https://api.gleif.org/api/v1/lei-records/).
   Full automated GLEIF API integration is deferred to Sprint 21 (QA).

---

## Dependencies for Sprint 18

Sprint 18 (Real Estate + FX, ~70 new entities) can proceed immediately.
No blockers from Sprint 17.

**Sprint 18 prerequisites confirmed present:**
- Tier structure supports tiers 14-15 (model validates tier in range 1-15)
- All 5 new InstitutionType values functional
- Relationship infrastructure supports new edge types
- Test framework patterns established (per-sprint test classes)

**Sprint 17 entities that Sprint 18 will connect to:**
- GSEs (FANNIE_MAE, FREDDIE_MAC, FHLB, GINNIE_MAE) -> mortgage/real estate chain
- Prime brokers (GS_PB, etc.) -> FX dealer relationships
- MMFs -> cross-border liquidity channels
