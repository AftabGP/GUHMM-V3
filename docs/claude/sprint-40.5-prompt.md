# Sprint 40.5 Prompt — Frontend Educational Overhaul

## Instructions

Copy everything below the line into a fresh Claude Code chat as your opening prompt.

---

## Sprint 40.5 — GUHMM Frontend Educational Overhaul

**Objective:** Transform the GUHMM V2 React frontend from a developer dashboard into a publication-grade interactive companion to a peer-reviewed journal submission. Authored by Muhammad Aftab Ali (PI). Target audience: any graduate student in economics, including those unfamiliar with heterodox traditions.

**Branch:** `feature/sprint-40.5-frontend-educational-overhaul`
**Create the branch first:** `git checkout -b feature/sprint-40.5-frontend-educational-overhaul`

**Non-negotiable:** Do NOT use Playwright. If browser testing is needed, use Cypress (`pnpm add -D cypress` in frontend/).

**Honest caveat (MUST appear on landing page and /accuracy):** Current AUROC scores use synthetic evaluation data generated from the model's own crisis catalog. Real out-of-sample calibration runs against historical data are Sprint 41 scope. The accuracy engine infrastructure is complete and publication-ready; the evidence base is not yet populated with real predictions.

### What is GUHMM?

The Global Unified Heterodox Macroeconomic Model (GUHMM) is a 16-agent-type, 20-country, stock-flow consistent agent-based simulation of the post-1971 international monetary system. It integrates six institutional pillars that no existing model (DSGE, AB-SFC, or heterodox) combines simultaneously:

1. **Credit-Money** — 97% of money created as bank debt (BoE 2014), Keen-Goodwin ODE
2. **Sovereign Privilege Stack** — Basel III 0% RW, Solvency II 0% spread charge, LDI matching (compound, not additive)
3. **Primary Dealer Oligopoly** — 8 banks straddle 6 sovereign markets (individually modelled, never aggregated)
4. **C6 Swap Line Hierarchy** — Permanent unlimited lines create tiered international monetary system (~726 bps hierarchy tax for EM)
5. **OTC Price Discovery** — Derivatives lead cash bond yields (Granger causality confirmed p < 0.05, Sprint 24)
6. **Intervention Asymmetry** — CB balance sheets expanded $5T to $25T+; QE speed >> QT speed

The central research question: *To what extent does the regulatory and institutional architecture produce structurally determined outcomes that cannot be captured by representative-agent equilibrium models?*

### Why This Sprint Exists

The GUHMM frontend has 22 routes built across Sprints 32-40. The code works. The architecture is sound. But the pages were built sprint-by-sprint as feature demos, not as a coherent educational narrative. The result:

- 8 pages are pure data browsers with zero explanatory text (ontology, parameters, legal, runs, 4 detail pages)
- 7 pages are functional but lack educational context
- Only 5 pages (Sprint 39-40) meet the standard: tooltips, plain-English explainers, academic citations
- No page explains WHY the data matters, only WHAT it is
- No landing page tells the GUHMM story
- No reading order or curriculum flow exists
- A grad student landing on this site would learn nothing

This must be fixed before Sprint 41 (Paper + Docker).

### IP Protection Rules

This is a publication-grade academic companion, NOT an open-source dashboard. Follow these rules:

**PUBLISH (visible to all users):**
- The 6 Pillars conceptual descriptions
- Standard equations from published literature (Godley-Lavoie consumption, Keen investment, Taylor rule, Basel III CET1)
- AUROC results and benchmark comparisons (GUHMM vs BIS vs ECB)
- Institutional ontology STRUCTURE (tier names, types, jurisdictions, counts)
- Crisis catalog (23 episodes, dates, types — all public domain from Reinhart-Rogoff)
- Statistical test results (Granger p-values, DeLong z-statistics, Forbes-Rigobon adjusted correlations)
- Aggregate metrics (mean hierarchy tax, batting average, AUROC)

**RESTRICT (do NOT render in the educational version):**
- Exact calibration parameter values (show parameter NAMES and TYPES, not numerical values)
- Exposure matrix numerical entries (show structure/pattern, not numbers)
- Contagion channel weights
- Individual institution LEIs, BICs, or exact relationship weights
- Raw simulation time series data
- Agent decision function extensions beyond published equations
- Commercial view (Layer 3b) — this is already behind auth

**Implementation approach:** Add a `PUBLICATION_MODE = true` constant. Pages check this flag and render explanatory text instead of raw numerical values where IP applies. Example: instead of showing `alpha1 = 0.65`, show "Propensity to consume from income (Godley-Lavoie 2007, calibrated from national accounts data)".

### The Educational Vision

Every page is a chapter in an interactive textbook. The reading order follows the paper structure:

**Part I — The Architecture (What exists)**
1. `/` Landing Page — "Why GUHMM Exists" (NEW: genesis narrative, 6 pillars visual, research question)
2. `/ontology` — "Chapter 1: The Institutional Architecture" (767 institutions, 17 tiers explained)
3. `/ontology/parameters` — "Chapter 2: Regulatory Parameters That Shape the System"
4. `/legal` — "Chapter 3: The Legal Foundations"
5. `/network` — "Chapter 4: Who Connects to Whom — The Network"

**Part II — The Dynamics (What happens)**
6. `/simulation` — "Chapter 5: Running the Model — How Agents Interact"
7. `/scenarios` — "Chapter 6: 23 Historical Crises (1973-2023)"
8. `/scenarios/:jobId` — "Chapter 6a: Crisis Results — Did the Model Get It Right?"
9. `/risk` — "Chapter 7: Measuring Systemic Risk (SRISK, CoVaR, MES)"

**Part III — The Intelligence (What it predicts)**
10. `/monitoring` — "Chapter 8: Live Early Warning System"
11. `/monitoring/:countryCode` — "Chapter 8a: Country Deep Dive"
12. `/early-warning-ml` — "Chapter 9: Machine Learning Crisis Prediction"
13. `/opportunities` — "Chapter 10: Where the Model Disagrees with Markets"

**Part IV — The Evidence (Is it right?)**
14. `/validation` — "Chapter 11: Systematic Validation Campaign"
15. `/accuracy` — "Chapter 12: Historical Accuracy — AUROC and Beyond"

**Appendices**
16. `/runs` — "Appendix A: Simulation Run Registry"
17. `/runs/:runId` — "Appendix B: Run Detail"

Detail pages (`/ontology/institutions/:id`, `/ontology/parameters/:id`, `/legal/:id`) are reference lookups, not chapters. They need brief context but not full narrative treatment.

### Page Template

Every chapter page MUST have this structure:

```
┌─────────────────────────────────────────────────────┐
│ Chapter N: [Title]                                   │
│ Part of: GUHMM Interactive Evidence System            │
│ Muhammad Aftab Ali                                    │
│                                                       │
│ ┌─ What This Shows ─────────────────────────────────┐ │
│ │ 3-4 sentences. Plain English. No jargon.           │ │
│ │ What the reader will see on this page.             │ │
│ │ Why it matters for understanding financial crises. │ │
│ └────────────────────────────────────────────────────┘ │
│                                                       │
│ ┌─ Why This Matters vs Standard Models ─────────────┐ │
│ │ 2-3 sentences bridging heterodox ↔ mainstream.     │ │
│ │ What DSGE cannot capture that GUHMM can.           │ │
│ │ Key reference: Author (Year), Journal.             │ │
│ └────────────────────────────────────────────────────┘ │
│                                                       │
│ [Interactive visualization / table / chart]            │
│                                                       │
│ ┌─ How To Read This ────────────────────────────────┐ │
│ │ Bullet list explaining each column, axis, color.   │ │
│ │ What "good" vs "concerning" looks like.             │ │
│ └────────────────────────────────────────────────────┘ │
│                                                       │
│ ┌─ The Economics ────────────────────────────────────┐ │
│ │ 1 paragraph: theoretical foundation.               │ │
│ │ Key equation if applicable (LaTeX-rendered).       │ │
│ │ Full citation: Author (Year), Journal, Vol, Pages. │ │
│ └────────────────────────────────────────────────────┘ │
│                                                       │
│ ← Previous: Chapter N-1 | Next: Chapter N+1 →        │
│                                                       │
│ Glossary terms on this page: [linked list]            │
└───────────────────────────────────────────────────────┘
```

### Page-by-Page Audit Results (from pre-sprint analysis)

**EXCELLENT — preserve, add chapter wrapper + navigation only:**
- `historical-accuracy.tsx` (731 lines) — model answer for educational dashboards
- `early-warning-ml.tsx` (404 lines) — layperson-friendly, extensive tooltips
- `opportunities.tsx` (407 lines) — professional, every signal explained
- `validation-dashboard.tsx` (372 lines) — clear acceptance criteria
- `live-dashboard.tsx` (341 lines) — good monitoring context

**GOOD — add chapter wrapper + "What This Shows" + "Economics" sections:**
- `risk-dashboard.tsx` (262 lines) — academic refs strong, needs plain-English context
- `network.tsx` (239 lines) — well-designed interaction, needs DebtRank explanation
- `country-detail.tsx` (349 lines) — visual guidance good, needs Minsky explanation
- `scenarios.tsx` (183 lines) — clear action, needs crisis context
- `scenario-results.tsx` (309 lines) — transparent pipeline, needs stage explanations
- `dashboard.tsx` (165 lines) — raw numbers, needs narrative transformation into landing page

**NEEDS WORK — substantial rewrite with educational content:**
- `ontology.tsx` (241 lines) — pure data browser, needs tier system explanation, institutional architecture narrative
- `parameters.tsx` (150 lines) — no parameter type guidance, needs regulatory context
- `legal.tsx` (148 lines) — document browser, needs "why legal bases matter" framing
- `runs.tsx` (124 lines) — "Layer 4" jargon, needs evidence system explanation
- `simulation-lab.tsx` (308 lines) — sliders without explanation of effects, needs reflexivity/Minsky context
- `institution-detail.tsx` (91 lines) — bare metadata, needs tier/G-SIB significance
- `parameter-detail.tsx` (98 lines) — value shown but not explained, needs "what happens if this changes"
- `legal-detail.tsx` (134 lines) — citation shown but not contextualised

### API Data Availability (from pre-sprint analysis)

65/86 endpoints (75.6%) return meaningful data WITHOUT PostgreSQL. The following endpoint categories work immediately with synthetic/hardcoded data:
- Accuracy engine (6 endpoints) — synthetic AUROC computation
- Ontology (8 endpoints) — 767 institutions from Python data modules
- Scenarios (8 endpoints) — 23 crises from scenario library
- ML (8 endpoints) — lazy-init classifiers with synthetic training
- Monitoring (10 endpoints) — synthetic traffic lights
- Network (5 endpoints) — 1,840 relationships from in-memory cache
- Risk (5 endpoints) — hardcoded G-SIB data
- Simulation lab (5 endpoints) — parameter presets
- Validation (6 endpoints) — in-memory campaign store
- Calibration (3 endpoints) — pure computation

Only runs/analysis/export/macro endpoints (21 endpoints, 24.4%) return empty without DB. For these pages (runs, run-detail), add graceful "No simulation runs available — this page populates after running the model" educational empty states.

### Landing Page Content (dashboard.tsx → complete rewrite)

The current dashboard shows raw health metrics and a tier bar chart. Replace with:

**Section 1: "Why GUHMM Exists"**
The post-1971 international monetary system is not a market outcome but an institutional construction. Six structural features — credit-money creation, sovereign debt privilege, primary dealer oligopoly, central bank swap line hierarchy, OTC derivatives price discovery, and intervention asymmetry — form a self-reinforcing system. No existing macroeconomic model integrates all six simultaneously. GUHMM is the first computational framework to do so.

Brief for each pillar (2-3 sentences + key citation).

**Section 2: "What Makes This Different"**
Side-by-side comparison: GUHMM vs DSGE vs standard ABM. Table showing which features each captures.

**Section 3: "What You'll Find Here"**
Visual chapter map with the 15 chapters listed above. Click any chapter to navigate.

**Section 4: "The Numbers"**
Current system stats (from health endpoint): institutions, parameters, countries, agents, tests passing, API endpoints. But WITH context — "767 institutions modelled individually across 17 regulatory tiers, from the Federal Reserve (Tier 1) to money market funds (Tier 12)."

### Technical Requirements

- **Stack**: React 19 + TypeScript (strict) + Tailwind v4 + TanStack Query v5 + Recharts
- **Build must pass**: `pnpm build` with zero TS errors
- **Bundle target**: < 1.2MB (currently ~983KB)
- **No new dependencies** unless absolutely necessary (e.g., a lightweight markdown renderer for the economics sections)
- **Dark theme preserved** — this is a professional research tool, not a textbook
- **Mobile**: Not required. This is a desktop research companion.

### Shared Components to Create

1. **`ChapterWrapper`** — wraps every page: title, PI attribution, "What This Shows", "Why This Matters", navigation arrows
2. **`EconomicsPanel`** — collapsible panel for theoretical foundation + citation
3. **`HowToRead`** — bullet list component for chart/table interpretation guides
4. **`Tip` component** — already exists in historical-accuracy.tsx, extract and standardise for all pages
5. **`GlossaryLink`** — inline term that links to glossary page or shows popover definition
6. **`PublicationGate`** — component that checks PUBLICATION_MODE and renders explanation text instead of raw values

### Execution Plan

**Phase A (Session 1): Fix + Framework**
1. Create shared components (ChapterWrapper, EconomicsPanel, HowToRead, GlossaryLink, PublicationGate)
2. Rewrite `dashboard.tsx` → landing page with genesis narrative
3. Rewrite all 8 NEEDS WORK pages with educational content
4. Add chapter wrappers to all 7 GOOD pages
5. Add chapter wrappers + navigation to all 5 EXCELLENT pages (minimal changes)
6. Add Previous/Next navigation to all chapter pages
7. Build passes clean, all existing tests still pass

**Phase B (Session 2): Polish + Glossary + Navigation**
1. Create `/glossary` page with 30-40 key terms (SFC, AUROC, G-SIB, Minsky, etc.)
2. Add GlossaryLink components throughout all pages
3. Add "Why This Matters vs Standard Models" bridging paragraphs to every chapter
4. Implement PUBLICATION_MODE gating on sensitive pages (ontology detail, parameters, exposure matrix)
5. Visual polish: consistent section spacing, citation formatting, chapter numbering
6. Create a print-friendly CSS mode for the landing page
7. Final build verification + visual review of all 22 routes
8. Run existing Python test suite to verify API compatibility

### What NOT to Do

- Do NOT change any Python API code — frontend only
- Do NOT change any Julia engine code
- Do NOT add authentication or login screens
- Do NOT restructure the routing (keep all existing URLs working)
- Do NOT add a blog/CMS system — content is hardcoded React components
- Do NOT use Playwright for any testing
- Do NOT expose exact calibration parameter values, exposure matrix numbers, or agent decision function extensions
- Do NOT add emojis to the educational content
- Do NOT over-engineer — this is content work, not architecture work

### Academic Standards

- Every citation must be: Author (Year), "Title", *Journal*, Vol(Issue), Pages
- Key references per chapter are listed in CLAUDE.md docs/claude/pillars.md
- Theoretical framing: post-Keynesian, complexity economics, institutionalist — but ALWAYS bridge to mainstream so any economist can follow
- Equations: render as styled text (not LaTeX images), using standard notation
- Verdicts, results, and accuracy metrics: always state limitations alongside claims
- The honest caveat from the Validation Registry MUST appear: "Current AUROC scores use synthetic evaluation data. Real out-of-sample calibration runs are Sprint 41 scope."

### Genesis Narrative (for landing page)

This is the core story the landing page must tell:

The 2008 Global Financial Crisis revealed a fundamental gap in macroeconomic modelling. DSGE models — the workhorses of central bank forecasting — failed to predict the crisis because they assume representative agents, rational expectations, and equilibrium clearing. These assumptions exclude precisely the institutional features that caused the crisis: leveraged banks creating credit-money, regulatory privileges that concentrate sovereign bond demand, primary dealer oligopolies that dominate price discovery, and central bank swap lines that create a hierarchical international monetary system.

GUHMM addresses this gap by modelling all six features simultaneously in a stock-flow consistent framework where every financial asset is someone's liability — enforced by construction, not assumption. The model contains 767 institutions across 17 regulatory tiers, 16 heterogeneous agent types with post-Keynesian behavioral rules, and endogenous 4-channel cross-country contagion across 20 countries.

This interactive evidence system allows you to explore the institutional architecture, run historical crisis simulations, examine early warning signals, and evaluate the model's accuracy against 23 historical crises from 1973 to 2023. Every result shown here is generated from the computational framework described in the accompanying paper.

### Key Academic Citations Per Chapter

Use these references in the relevant chapter's "The Economics" section:

| Chapter | Key Citation |
|---------|-------------|
| 1 (Landing) | McLeay, Radia & Thomas (2014), "Money creation in the modern economy", *BoE Quarterly Bulletin* |
| 2 (Ontology) | Pozsar (2012), "Institutional Cash Pools and the Triffin Dilemma", *IMF Working Paper* |
| 3 (Parameters) | Basel Committee (2017), *Basel III: Finalising post-crisis reforms*, BCBS d424 |
| 4 (Legal) | Pistor (2019), *The Code of Capital*, Princeton University Press |
| 5 (Network) | Battiston et al. (2012), "DebtRank", *Scientific Reports* 2:541 |
| 6 (Simulation) | Godley & Lavoie (2007), *Monetary Economics*, Palgrave Macmillan |
| 7 (Scenarios) | Reinhart & Rogoff (2009), *This Time Is Different*, Princeton |
| 8 (Monitoring) | Drehmann & Tsatsaronis (2014), "The credit-to-GDP gap", *BIS Quarterly Review* |
| 9 (ML) | Holopainen & Sarlin (2017), "Toward robust EWS", *JFS* 32:62-76 |
| 10 (Opportunities) | Thorp (2006), "The Kelly Criterion in Blackjack", in *Handbook of Asset and Liability Management* |
| 11 (Validation) | Grimm et al. (2020), "ODD Protocol update", *JASSS* 23(2):7 |
| 12 (Accuracy) | DeLong et al. (1988), "Comparing AUROCs of correlated tests", *Biometrics* 44(3):837-845 |

### Sprint Close

After implementation, update:
1. CLAUDE.md — add Sprint 40.5 to completed sprints table, update frontend route count and file counts
2. docs/claude/frontend.md — update page descriptions, file counts, component list, add Sprint 40.5 file history
3. Obsidian — write sprints/sprint-40.5-close.md with academic framing
4. Notion Project Hub — update Sprint 40.5 row from PLANNED to COMPLETE
5. Linear — close Sprint 40.5 tickets
6. Memory — save completion record

Commit format: `feat(frontend): Sprint 40.5 — Educational overhaul, publication-grade interactive companion`
