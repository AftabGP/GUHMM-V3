# Sprint 19 Handoff — Production Network

**Dates**: 2026-03-31
**Status**: Complete

## Completed

- **140 production sector entities** (Tier 16): 20 ISIC Rev.4 sectors x 7 jurisdictions (US, GB, DE, FR, JP, CN, CA) via programmatic `_build_sectors()` in `src/guhmm/data/tier_16_production.py`
- **280 domestic IO edges** (`supplies_input_to`): top-2 intermediate input suppliers per sector, uniform across jurisdictions; `value` field carries stylised Leontief technical coefficients (OECD ICIO 2021 approximation)
- **14 cross-border trade edges** (`exports_to`): major bilateral manufacturing/commodity flows (CN_ELECTRONICS->US_ELECTRONICS, DE_MACHINERY->US_MACHINERY, etc.)
- **14 bank-sector credit edges** (`provides_credit_to`): connects Pillar 1 G-SIBs (JPM, BARCLAYS, DB, BNP, MUFG, ICBC, RBC) to T16 production sectors
- **25 parameters**: 7 sectoral GDP HHI, 7 manufacturing GDP shares, 7 services GDP shares, 3 IO network topology measures (Rasmussen indices), 1 G7 agriculture employment share
- **8 legal bases**: ISIC Rev.4, SNA 2008, OECD ICIO, NAICS 2022, NACE Rev.2, JSIC Rev.14, GB/T 4754-2017, OECD STAN
- **7 new enum values**: InstitutionType.PRODUCTION_SECTOR, ParameterType.{GDP_SHARE, EMPLOYMENT_SHARE, IO_CONCENTRATION}, RelationshipType.{SUPPLIES_INPUT_TO, EMPLOYS_LABOR_FROM, EXPORTS_TO}
- **Tier ceiling raised**: models.py `le=15` -> `le=16`, schema.sql CHECK constraint updated
- **158/158 tests pass** (134 S18 + 24 new S19 tests)
- **populate_db.py**: Sprint 19 verification PASSED — 737 inst, 215 params, 1,785 rels

## Not Completed (carry forward)

- `EMPLOYS_LABOR_FROM` enum value added but no edges created (deferred to Sprint 28 calibration)
- Jurisdiction-specific IO coefficient calibration deferred to Sprint 28-29 (currently uniform across jurisdictions)
- Trade flow `value` fields (bilateral trade volumes) not yet populated

## Key Decisions

- **Programmatic entity generation**: `_build_sectors()` and `_domestic_io_edges()` generate 140 entities and 280 edges from compact data structures, avoiding 3,000+ lines of hand-coded dicts
- **`value` field on Relationship model**: reused existing but previously unused `value: float | None` field to carry Leontief technical coefficients — no schema change required
- **Production sectors as statistical aggregates**: `production_sector` type, no LEI/BIC (SNA 2008 constructs, not legal entities)
- **Finance sector overlap**: `{JUR}_FINANCE` (ISIC K aggregate) intentionally coexists with individual T1-15 bank/insurer entities — IO layer captures aggregate financial services as intermediate inputs
- **Uniform IO structure**: same top-2 supplier structure across all 7 jurisdictions; jurisdiction-specific calibration deferred to Sprint 28

## Technical Debt Introduced

- IO coefficients are stylised approximations of OECD ICIO 2021, not exact calibrated values (Sprint 28)
- Trade edges lack volume/value data (Sprint 28)
- Citation matching warnings persist for 80+ params from V1 data (Sprint 21 QA scope)

## Dependencies for Next Sprint

- Sprint 20 (Climate + Geopolitical) can proceed independently — no dependency on production network calibration
- Sprint 28 (Production Network simulation) will need calibrated IO coefficients, sectoral employment data, and trade volumes

## Files Changed

### New files (5)
- `src/guhmm/data/tier_16_production.py` — 140 entities via `_build_sectors()`
- `src/guhmm/data/relationships_production.py` — 308 edges (280 IO + 14 trade + 14 credit)
- `src/guhmm/data/parameters_production.py` — 25 parameters
- `src/guhmm/data/legal_bases_production.py` — 8 legal bases
- `docs/sprints/sprint-19-handoff.md` — this file

### Modified files (8)
- `src/guhmm/core/enums.py` — +1 InstitutionType, +3 ParameterType, +3 RelationshipType
- `src/guhmm/core/models.py` — tier ceiling `le=15` -> `le=16`
- `src/guhmm/db/schema.sql` — CHECK constraint `tier <= 15` -> `tier <= 16`
- `src/guhmm/data/loader.py` — imports for 4 new S19 data modules
- `tests/test_data_integrity.py` — updated counts, +3 S19 test classes (24 new tests)
- `tests/test_database.py` — updated counts, tier range 1-16
- `tests/test_models.py` — tier bound test updated for le=16
- `scripts/populate_db.py` — `_verify_sprint19()` replaces `_verify_sprint18()`
- `CLAUDE.md` — Sprint 19 complete, Sprint 20 next

## Cumulative Totals

| Metric | S18 | S19 | Delta |
|--------|-----|-----|-------|
| Institutions | 597 | 737 | +140 |
| Parameters | 190 | 215 | +25 |
| Relationships | 1,477 | 1,785 | +308 |
| Legal bases | 93 | 101 | +8 |
| Tiers | 1-15 | 1-16 | +1 |
| Tests | 134 | 158 | +24 |

## Theoretical References

- Leontief (1941): input-output technical coefficients — mathematical foundation
- Acemoglu, Carvalho, Ozdaglar & Tahbaz-Salehi (2012): network origins of aggregate fluctuations
- Baqaee & Farhi (2019): nonlinear amplification through production networks
- Gabaix (2011): granular origins of aggregate fluctuations
- Bigio & La'O (2020): financial frictions distort production networks — bridge between T1-15 financial ontology and T16 production layer
