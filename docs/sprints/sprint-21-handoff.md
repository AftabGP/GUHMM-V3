# Sprint 21 Handoff — QA + FIBO Alignment

**Dates**: 2026-04-01
**Status**: Complete

## Completed

- **Citation matching fix** in `src/guhmm/data/loader.py`:
  - Root cause: `_build_citation_index()` indexed only one key per legal basis (`lb.citation or lb.name`), but parameter hints often match the legal basis NAME rather than the formal CITATION
  - Fix: index by BOTH `lb.citation` AND `lb.name` — two keys per legal basis where citation exists
  - Result: 0 citation warnings (down from 103 in S20)
- **9 new legal bases** in `src/guhmm/data/legal_bases_data_sources.py`:
  - 7 central bank statistical publications (BIS Triennial Survey, FRBNY, ECB SDW, BoE Bankstats, BoJ Statistics, BoC Valet, SNB Data Portal)
  - 1 market data provider (Markit/IHS → S&P Global Market Intelligence CDS pricing)
  - 1 accounting standard (ASC 210-20 — FASB balance sheet offsetting)
- **8 abbreviated citation hints fixed** in `src/guhmm/data/parameters_derivatives.py`:
  - "CPMI-IOSCO PFMI" (6 params) → "Principles for Financial Market Infrastructures (PFMI)"
  - "EMIR Art 10" (1 param) → "European Market Infrastructure Regulation (EMIR)"
  - "Dodd-Frank Act" (1 param) → "Dodd-Frank Wall Street Reform"
- **OWL/FIBO export** via rdflib in `src/guhmm/export/owl_exporter.py`:
  - `GUHMMOntology` class: builds RDF graph with FIBO-aligned class hierarchy
  - 48 InstitutionType OWL classes under `guhmm:FinancialInstitution` → `fibo-fnd-org:Organization`
  - 767 institution individuals, 235 parameter individuals, 120 legal basis individuals
  - 1,840 relationship assertions as OWL ObjectProperty edges
  - 15,988 RDF triples total
  - Serializes to RDF/XML (.owl) loadable in Protege
  - CLI: `python scripts/export_owl.py` → `exports/guhmm_v2.owl`
- **82 QA verification checks** in `tests/test_qa_verification.py`:
  - Cross-tier referential integrity (10): source/target acronym validity, no self-refs, no duplicate triples, citation match rate, orphaned legal bases, G-SIB parent_of edges, supervises direction
  - Per-jurisdiction coverage (13): C6 central bank + regulator per jurisdiction, 20 sectors per production jurisdiction
  - Per-type entity counts (17): minimum counts for G-SIBs, D-SIBs, CCPs, carbon markets, OFC authorities, sanctions programs, swap dealers, hedge funds, etc.
  - Relationship topology (12): swap line sources are CBs, PD sources are T6, carbon pricing edges valid, minimum counts for key edge types
  - Parameter completeness (10): all have value/name/valid type, carbon prices positive, climate targets plausible, no duplicate (name, jurisdiction) pairs
  - Legal basis quality (8): all have name/jurisdiction/document_type, valid URL format, ISO dates, 100% citation match rate, no duplicate citations
  - Enum exhaustiveness (9): all InstitutionType/ParameterType/RelationshipType values used (with documented Phase B reservations)
  - OWL export verification (3): build succeeds with correct counts, 10K+ triples, roundtrip parse
- **268/268 tests pass** (186 S20 + 82 new S21 QA checks)

## Not Completed (carry forward)

- Protege manual validation (user can open `exports/guhmm_v2.owl` in Protege, run HermiT reasoner)
- FIBO property restrictions (e.g., cardinality constraints, domain/range narrowing) — deferred to Phase C web platform
- OFC-to-shadow-banking conduit edges (CIMA → T13 hedge fund domiciliation) — potential future addition

## Key Decisions

- **Index by both name AND citation**: The fix indexes each legal basis under BOTH its `name` field and `citation` field, not just one. This is correct because parameter hints can match either.
- **Data source legal bases**: Statistical data portals (ECB SDW, BoE Bankstats, etc.) are legitimate citation sources for market data parameters, even though they're not "laws" — categorized as `statistical_publication` and `market_data` document types.
- **Phase B enum reservations**: `swap_line` (ParameterType), `posts_margin_to`, `employs_labor_from`, `contributes_default_fund_to` (RelationshipType) are defined in enums but not yet used — reserved for Phase B agent implementation (Sprints 22-29). QA tests document this explicitly.
- **55% orphaned legal bases is acceptable**: Many legal bases (treaties, directives, accords) provide regulatory context referenced by institutions and relationships, not by parameters. The orphan check allows up to 60%.

## Technical Debt Introduced

- None — this sprint was explicitly about reducing tech debt (citation matching, verification)

## Dependencies for Next Sprint

- Sprint 22 (SFC Accounting Rewrite) can proceed independently — no dependency on QA/FIBO work
- OWL export can be refreshed any time via `python scripts/export_owl.py`

## Files Changed

### New files (6)
- `src/guhmm/data/legal_bases_data_sources.py` — 9 data-source legal bases
- `src/guhmm/export/__init__.py` — export package init
- `src/guhmm/export/owl_exporter.py` — OWL/FIBO export module (GUHMMOntology class)
- `scripts/export_owl.py` — CLI OWL export script
- `tests/test_qa_verification.py` — 82 QA verification checks across 8 categories
- `docs/sprints/sprint-21-handoff.md` — this file

### Modified files (7)
- `src/guhmm/data/loader.py` — fixed `_build_citation_index()` to index by both name and citation, added legal_bases_data_sources import
- `src/guhmm/data/parameters_derivatives.py` — fixed 8 abbreviated citation hints
- `tests/test_data_integrity.py` — updated legal bases import + count (111 → 120)
- `scripts/populate_db.py` — `_verify_sprint21()` replaces `_verify_sprint20()`
- `pyproject.toml` — added `rdflib>=7.0` dependency
- `.gitignore` — added `exports/` directory
- `CLAUDE.md` — Sprint 21 complete, Sprint 22 current

## Cumulative Totals

| Metric | S20 | S21 | Delta |
|--------|-----|-----|-------|
| Institutions | 767 | 767 | 0 |
| Parameters | 235 | 235 | 0 |
| Relationships | 1,840 | 1,840 | 0 |
| Legal bases | 111 | 120 | +9 |
| Tiers | 1-17 | 1-17 | 0 |
| Tests | 186 | 268 | +82 |
| Citation NULL rate | ~44% | 0% | -44% |
| OWL triples | 0 | 15,988 | new |

## Phase A Summary

Sprint 21 closes Phase A (Ontology Expansion, Sprints 16-21):

| Metric | V1 (S13) | Phase A Start (S16) | Phase A End (S21) |
|--------|----------|--------------------|--------------------|
| Institutions | 420 | 420 | 767 |
| Parameters | 113 | 113 | 235 |
| Relationships | 774 | 774 | 1,840 |
| Legal bases | 65 | 65 | 120 |
| Tiers | 11 | 11 | 17 |
| Tests | 25 | 25 | 268 |
| InstitutionTypes | 37 | 37 | 48 |
| ParameterTypes | 20 | 20 | 34 |
| RelationshipTypes | 37 | 37 | 53 |
| OWL export | none | none | 15,988 triples |

Phase B (Simulation Engine, Sprints 22-29) begins next with the SFC Accounting Rewrite.
