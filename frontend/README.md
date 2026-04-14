# GUHMM V2 Frontend

React SPA for the GUHMM evidence system — dark-themed data dashboard serving 767 institutions, 1,840 relationships, simulation runs, and network analytics.

## Stack

- React 19 + TypeScript (strict) + Vite 8
- Tailwind CSS v4 (CSS-first, dark theme)
- TanStack Query v5 (server state)
- Sigma.js v3 + graphology (WebGL network graph)
- Recharts (charts), Lucide React (icons)

## Development

```bash
# Backend (terminal 1)
cd /c/ClaudeProjects/GUHMM/V2
PYTHONPATH=src python -m uvicorn guhmm.api.main:app --reload --port 8000

# Frontend (terminal 2)
cd /c/ClaudeProjects/GUHMM/V2/frontend
pnpm dev
```

Open `http://localhost:5173`. API calls proxy to `localhost:8000`.

## Build

```bash
pnpm build   # TypeScript check + Vite production bundle
```

## Routes

| Path | Page |
|------|------|
| `/` | Dashboard |
| `/runs` | Run Browser |
| `/runs/:runId` | Run Detail |
| `/ontology` | Ontology Explorer |
| `/ontology/institutions/:id` | Institution Detail |
| `/ontology/parameters` | Parameters |
| `/ontology/parameters/:id` | Parameter Detail |
| `/legal` | Legal Bases |
| `/legal/:id` | Legal Detail |
| `/network` | Network Visualizer |

## Architecture

See `docs/claude/frontend.md` for full documentation.
