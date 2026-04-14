# GUHMM V2 — Coding Standards

## Julia Style Guide

### Naming
- `snake_case` for functions and variables: `risk_weighted_assets()`, `net_cash_outflows`
- `PascalCase` for types and modules: `BankAgent`, `HouseholdMod`, `KeenParameters`
- `SCREAMING_SNAKE` for constants: `DEFAULT_COUNTRIES`, `DEFAULT_SCENARIOS`
- Mutating functions end with `!`: `transfer!()`, `step!()`, `verify_sfc!()`
- Boolean functions start with `is_` or `can_`: `is_gsib`, `can_activate_swap_line()`

### Types
- Use `mutable struct` for agents (state changes each step)
- Use `struct` (immutable) for config/parameters: `SimulationConfig`, `KeenParameters`
- Explicit type annotations on all struct fields: `deposits::Float64`
- Use `Float64` for monetary values (not `BigFloat` unless precision issues arise)

### Module Pattern
```julia
module MyAgentMod
export MyAgent, my_function

mutable struct MyAgent
    field1::Float64
    field2::Float64
end

function my_function(a::MyAgent)::Float64
    # implementation
end

function net_worth(a::MyAgent)::Float64
    # shared name — will be dispatch-wrapped in GUHMM.jl
end

end # module MyAgentMod
```

### GUHMM.jl Export Pattern (Sprint 15 fix — CRITICAL)
```julia
# For shared function names across agents: use import + dispatch wrappers
import .HouseholdMod   # NOT using — avoids pulling exports into namespace
import .FirmMod

# Dispatch wrappers resolve ambiguity
net_worth(h::Household) = HouseholdMod.net_worth(h)
net_worth(f::Firm) = FirmMod.net_worth(f)

# For unique function names: safe to use `using`
using .BankMod: risk_weighted_assets, cet1_ratio, hqla, lcr, nsfr, max_new_lending
```

### Documentation
- Triple-quote docstrings on all public functions:
```julia
"""
    risk_weighted_assets(b::BankAgent) -> Float64

Compute Basel III risk-weighted assets. Sovereign bonds at 0% RW (Pillar 2 privilege).
Corporate loans at `rw_corporate` (default 0.65 under SA).
"""
function risk_weighted_assets(b::BankAgent)::Float64
```

### Error Handling
- Use `@assert` for SFC invariants that must never fail (bug = halt)
- Use `throw(ArgumentError(...))` for invalid user input
- Never silently swallow errors — if balances don't match, it's a bug

---

## Python Style Guide

### Naming
- PEP 8: `snake_case` functions/vars, `PascalCase` classes, `UPPER_CASE` constants
- Google-style docstrings on all public functions
- Type annotations on all function signatures

### Formatting & Linting
- **Black** for formatting (line length 88)
- **Ruff** for linting (replaces flake8 + isort)
- **mypy** for type checking (strict mode)

### Database Access
```python
# ALWAYS parameterized — NEVER f-strings or .format()
cursor.execute(
    "SELECT * FROM institutions WHERE jurisdiction = %s AND tier = %s",
    (jurisdiction, tier)
)

# Neo4j — ALWAYS use parameters
session.run(
    "MATCH (n:Institution) WHERE n.jurisdiction = $jurisdiction RETURN n",
    jurisdiction=jurisdiction
)
```

### Data Population Pattern (from V1)
```python
# Each tier has its own data file: data/tier_XX.py
# Pattern: define entities as list of dicts, then bulk insert
TIER_16_ENTITIES = [
    {
        "name": "CME Clearing",
        "acronym": "CME",
        "type": InstitutionType.CCP,
        "tier": 8,
        "jurisdiction": Jurisdiction.US,
        "lei": "SNZ2OJLFK8MNNCLQOF39",  # verified via GLEIF
    },
    # ...
]
```

---

## Testing Requirements

### Julia Tests
- Framework: `Test` stdlib with `@testset` and `@test`
- Location: `engine/test/runtests.jl`
- Run: `julia --project=engine engine/test/runtests.jl`
- Every agent type must have:
  - Construction test (valid defaults)
  - Balance sheet identity: `assets - liabilities == net_worth`
  - Regulatory constraint test (CET1 >= min, LCR >= 100%, etc.)
- Every simulation must run `verify_sfc!()` at each step
- Keen ODE: test equilibria computation, trajectory bounds (< 5.0 for omega, not < 2.0)
- Monte Carlo: wall clock measured with `time_ns()` (not `time()`, which rounds to 0.0)
- Multi-country: hierarchy tax must be positive for EM

### Python Tests
- Framework: pytest
- Location: `test/` or `tests/`
- Run: `pytest -v`
- Ontology tests: entity counts per tier, relationship counts, parameter coverage
- Verification: all 80+ checks must pass (0 critical, 0 errors)
- Data quality: LEI format validation, ISO date format, jurisdiction codes

### Test Naming
- Julia: `@testset "T01: Household construction"`, `@testset "T15: Multi-country hierarchy tax"`
- Python: `test_t01_household_construction()`, `test_ontology_institution_count()`

---

## Git Conventions

### Commit Format
```
feat(agents): add DealerAgent with inventory management
fix(keen-ode): widen omega bounds to < 5.0 in T10
docs(pillars): document Pillar 5 implementation gap
refactor(ledger): extract transfer validation to separate function
test(bank): add CET1 ratio boundary tests
chore(deps): update DifferentialEquations.jl to v7.x
```

### Branch Strategy
- `main` — stable, tested, deployable
- `feature/sprint-16-otc-ontology` — sprint work
- `fix/keen-ode-bounds` — bug fixes
- Always rebase before merge: `git pull --rebase origin main`
- Never force push to main

### Sprint Lifecycle
1. Create branch: `feature/sprint-XX-description`
2. Implement + test
3. Run full test suite (Julia + Python)
4. PR with sprint handoff summary
5. Merge to main
6. Tag: `vX.Y.Z` (semver)
7. Close sprint in Notion

---

## Code Review Checklist

Before closing any sprint or merging any PR:

- [ ] All Julia tests pass (30/30 minimum, growing each sprint)
- [ ] All Python tests pass
- [ ] SFC verification runs at every simulation step
- [ ] No direct stock variable assignment (all via ledger functions)
- [ ] No string-interpolated SQL or Cypher
- [ ] No hardcoded file paths
- [ ] No secrets in code
- [ ] New parameters have legal_basis citation
- [ ] New entities have LEI where available
- [ ] Docstrings on all new public functions
- [ ] Conventional commit messages
- [ ] V1 files unmodified
