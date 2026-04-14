# Linear Issues — Research Foundation

> **These issues are ready to be created in Linear (AftabGP team) when the Linear MCP is available.**

---

## Epic: Research Foundation Integration

**Title**: Research Foundation — Integrate foundational research into project documentation
**Status**: Done
**Description**:
Integrated all pre-Sprint 14 foundational research (genesis/ and misc/ Obsidian folders) into the project documentation system. Created master research programme document, 11 synthesized research notes with wikilinks, tagged all 28 source files, updated CLAUDE.md with @import reference, prepared Notion master page content.

Deliverables:
- Obsidian: research/research-programme.md (master), 10 thematic notes, vault-index.md
- V2 repo: docs/claude/research-foundation.md, updated CLAUDE.md
- Notion: docs/notion/research-programme-notion.md (ready to deploy)

---

## Open Research Question Issues

### Issue: Q1 — Can the privilege stack be expressed as a single bps number?
**Title**: RQ-1: Quantify compound sovereign privilege as single bps metric
**Status**: Backlog
**Target**: Sprint 29
**Labels**: research-question, pillar-2
**Description**:
The 10 regulatory dimensions of sovereign privilege interact multiplicatively. Design and implement a methodology to convert the compound effect into a single funding cost advantage in basis points. Methodology outlined in Obsidian research/privilege-stack-method.md. Requires Monte Carlo counterfactual with privilege removal experiments on 29 heterogeneous G-SIBs.

### Issue: Q2 — Swap line enforcement mechanism
**Title**: RQ-2: Identify swap line hierarchy enforcement mechanism
**Status**: Backlog
**Target**: Sprint 29
**Labels**: research-question, pillar-4
**Description**:
C6 swap lines have no formal conditionality. Hypothesis: the existence of swap lines (not activation) reduces risk premia. Test against CIP deviations during stress episodes (2008, 2020). Requires cross-currency basis data.

### Issue: Q5 — Japan counterexample
**Title**: RQ-5: Model Japan as extreme privilege stack case (234.9% debt/GDP)
**Status**: Backlog
**Target**: Sprint 29
**Labels**: research-question, pillar-2, calibration
**Description**:
Japan has 234.9% debt/GDP yet ~0.8% 10Y yield. Key insight: "no market for JGB pricing" — BoJ holds ~50%, captive domestic demand. Model as special case where privilege stack is maximally exploited. Validates hierarchy tax by showing C6 can sustain debt levels EM cannot.

### Issue: Q6 — Basel sovereign exemption removal
**Title**: RQ-6: Counterfactual — remove 0% sovereign risk weight
**Status**: Backlog
**Target**: Sprint 29
**Labels**: research-question, pillar-2, counterfactual
**Description**:
If Basel imposed 20% RW on domestic sovereign debt, what capital shortfall results? 20% RW x 8% CET1 x ~EUR 2.6T EU bank sovereign holdings = massive impact. Run Monte Carlo varying sovereign RW from 0% to 20% in steps. Requires all 29 G-SIBs with full capital constraints.

### Issue: Q7 — UK LDI crisis endogenous generation
**Title**: RQ-7: Reproduce September 2022 UK LDI crisis endogenously
**Status**: Backlog
**Target**: Sprint 26-29
**Labels**: research-question, pillar-2, crisis-dynamics
**Description**:
Gilt yield spike -> LDI leverage deterioration -> margin calls -> forced gilt selling -> yield amplification -> BoE emergency purchase. Requires PensionAgent with LDI leverage + margin dynamics + endogenous gilt yield response. Formal spec in Obsidian research/crisis-specifications.md (CD-4).

### Issue: Q8 — China treatment
**Title**: RQ-8: Design decision — China within or outside GUHMM framework
**Status**: Backlog
**Target**: Sprint 29
**Labels**: research-question, design-decision
**Description**:
China: state-directed banking, capital controls, dual-circulation, non-convertible currency. Options: (a) EM with state-direction parameters, (b) dedicated ChinaAgent with directed lending, (c) exclude initially. Decision required before Sprint 29 multi-country scale-up.

---

## Note

Q3 (derivatives lead confirmed, Sprint 24) and Q4 (individual dealer modelling required, Sprint 23) are RESOLVED — no Linear issues needed.
