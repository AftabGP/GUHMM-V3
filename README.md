# GUHMM V3 — Global Unified Heterodox Macroeconomic Model

Live Intelligence System: real institutional data, 24/7 regulatory filing parsers, testable consolidation hypothesis.

## Status

Sprint 49 — Foundation + Architecture. V2 codebase (48 sprints, 260 Julia tests, 821 Python tests) as foundation.

## Stack

- **Julia 1.12.5** — simulation engine (16 agents, 20 countries, 4-channel contagion)
- **Python 3.12.10** — data pipeline, institution fetchers, ML, FastAPI backend
- **PostgreSQL 17 + TimescaleDB** — relational store, time series, institution positions
- **Neo4j 2026.02.2** — institutional network graph
- **React 19 + TypeScript** — web frontend

## Quick Start

```bash
# Julia engine tests
julia --project=engine engine/test/runtests.jl

# Python tests
pytest tests/ -v

# API server
PYTHONPATH=src python -m uvicorn guhmm.api.main:app --reload --port 8000

# Frontend
cd frontend && pnpm dev
```

## Architecture

See `docs/claude/` for detailed documentation. See `engine/src/graphify-out/graph.html` for interactive architecture visualization.

## License

All rights reserved. Private repository.
