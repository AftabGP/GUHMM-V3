# Sprint 20 Handoff — Climate + Geopolitical

**Dates**: 2026-03-31
**Status**: Complete

## Completed

- **30 Tier 17 entities** across 5 categories in `src/guhmm/data/tier_17_climate_geopolitical.py`:
  - 4 climate standards: NGFS, ISSB, SBTI, GCF (reuse existing InstitutionTypes)
  - 8 carbon markets: EU_ETS, CN_ETS, UK_ETS, KR_ETS, CA_CTP, RGGI, CORSIA, ICAP (new `carbon_market` type)
  - 4 voluntary carbon registries: VERRA, GOLD_STD, CBI_CLIMATE, PCAF (reuse `private_standard_setter`)
  - 8 OFC authorities: CIMA, BVI_FSC, BMA, JFSC, GFSC, IOM_FSA, DIFC_AUTHORITY, LABUAN_FSA (new `ofc_authority` type)
  - 6 sanctions programs: EU_SANCTIONS_CFSP, UN_SANCTIONS_SC, OFAC_SDN, SANCTIONS_RU, SANCTIONS_IR, SANCTIONS_KP (new `sanctions_program` type)
- **55 relationships** in `src/guhmm/data/relationships_climate_geo.py`:
  - 7 NGFS ← central bank coordination edges
  - 18 carbon market → T16 production sector `subject_to_carbon_pricing` edges
  - 8 FATF → OFC authority `issues_standards_for` edges
  - 5 ISSB → regulator `issues_standards_for` edges
  - 1 IFRS_FOUNDATION → ISSB `parent_of` edge
  - 8 sanctions oversight `regulates` edges (OFAC + OFSI)
  - 4 sanctions inter-cooperation `coordinates_with` edges
  - 4 GCF → treasury `coordinates_with` edges
- **20 parameters** in `src/guhmm/data/parameters_climate_geo.py`:
  - 8 carbon prices (EU ETS, CN ETS, UK ETS, KR ETS, CA C&T, RGGI, Verra, Gold Standard)
  - 8 NGFS climate targets (6 warming scenarios + 2 GDP impact ranges)
  - 2 financial secrecy indices (Cayman FSI, global OFC average)
  - 2 sanctions scope measures (OFAC SDN count, UN consolidated list)
- **10 legal bases** in `src/guhmm/data/legal_bases_climate_geo.py`: Paris Agreement, EU ETS Directive, NGFS Scenarios, IFRS S1/S2, EU Taxonomy, OFAC Regulations, UNSC 1267, FATF Recommendations, UK SAMLA 2018
- **14 new enum values**: 3 InstitutionType (`carbon_market`, `ofc_authority`, `sanctions_program`), 4 ParameterType (`carbon_price`, `climate_target`, `financial_secrecy`, `sanctions_scope`), 1 RelationshipType (`subject_to_carbon_pricing`), 6 Jurisdiction (KY, VG, BM, JE, GG, IM)
- **Tier ceiling raised**: models.py `le=16` -> `le=17`, schema.sql CHECK constraint updated
- **186/186 tests pass** (158 S19 + 28 new S20 tests)
- **populate_db.py**: Sprint 20 verification PASSED — 767 inst, 235 params, 1,840 rels

## Not Completed (carry forward)

- NGFS scenario GDP impact calibration to specific country models (Sprint 28-29 calibration)
- Carbon price time series (historical EUA prices) — deferred to TimescaleDB Sprint 28
- OFC-to-shadow-banking conduit edges (CIMA → T13 hedge fund domiciliation) — potential Sprint 21 QA addition
- Sanctions impact quantification (frozen assets, trade volume reduction) — Sprint 28 calibration

## Key Decisions

- **NGFS scenarios as parameters, not entities**: Scenarios are analytical constructs (probability distributions over future states), not institutions — modeled as 8 `climate_target` parameters attached to NGFS entity
- **CBI_CLIMATE acronym**: Climate Bonds Initiative uses `CBI_CLIMATE` to avoid conflict with CBI (Central Bank of Ireland, T3)
- **Existing entity reuse**: FATF (T2), OFAC (T4), OFSI (T4) referenced in relationships but NOT recreated in T17
- **`sanctions_program` vs `sanctions_authority`**: Programs (SDN list, CFSP) are distinct from authorities (OFAC, OFSI) that administer them — preserves T4 authority/T17 program separation
- **6 new OFC jurisdictions**: KY, VG, BM, JE, GG, IM added to Jurisdiction enum; DIFC uses existing AE, Labuan uses existing MY

## Technical Debt Introduced

- Carbon prices are stylised snapshots, not live market data (Sprint 28 calibration)
- Citation matching warnings persist for 80+ params from V1 data (Sprint 21 QA scope)
- OFC secrecy scores are point-in-time (TJN FSI 2022), not time series

## Dependencies for Next Sprint

- Sprint 21 (QA + FIBO Alignment) can proceed independently — no dependency on climate/geopolitical calibration
- Sprint 28 (calibration) will need historical carbon price time series and country-specific NGFS scenario parameters

## Files Changed

### New files (5)
- `src/guhmm/data/tier_17_climate_geopolitical.py` — 30 entities across 5 categories
- `src/guhmm/data/relationships_climate_geo.py` — 55 edges across 8 relationship categories
- `src/guhmm/data/parameters_climate_geo.py` — 20 parameters across 4 types
- `src/guhmm/data/legal_bases_climate_geo.py` — 10 legal bases
- `docs/sprints/sprint-20-handoff.md` — this file

### Modified files (8)
- `src/guhmm/core/enums.py` — +3 InstitutionType, +4 ParameterType, +1 RelationshipType, +6 Jurisdiction
- `src/guhmm/core/models.py` — tier ceiling `le=16` -> `le=17`
- `src/guhmm/db/schema.sql` — CHECK constraint `tier <= 16` -> `tier <= 17`
- `src/guhmm/data/loader.py` — imports for 4 new S20 data modules
- `tests/test_data_integrity.py` — updated counts, +3 S20 test classes (28 new tests)
- `tests/test_database.py` — updated counts, tier range 1-17
- `tests/test_models.py` — tier bound test updated for le=17
- `scripts/populate_db.py` — `_verify_sprint20()` replaces `_verify_sprint19()`

## Cumulative Totals

| Metric | S19 | S20 | Delta |
|--------|-----|-----|-------|
| Institutions | 737 | 767 | +30 |
| Parameters | 215 | 235 | +20 |
| Relationships | 1,785 | 1,840 | +55 |
| Legal bases | 101 | 111 | +10 |
| Tiers | 1-16 | 1-17 | +1 |
| Tests | 158 | 186 | +28 |

## Theoretical References

- Carney (2015): "Tragedy of the Horizon" — climate risks affect financial stability on timescales beyond market horizons
- NGFS (2022): 6 standardised climate scenarios for central bank stress testing
- Nordhaus (2018): climate-economy coupling via carbon pricing — social cost of carbon as production externality
- Farhi & Tirole (2018): sovereign-bank doom loops extend to sanctions — financial weaponisation creates systemic discontinuities
- Tax Justice Network (2022): Financial Secrecy Index — OFCs as conduits for regulatory arbitrage
- Paris Agreement (2015): global warming targets anchoring NGFS scenario framework
