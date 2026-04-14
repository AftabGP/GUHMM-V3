"""GUHMM FastAPI application — Sprint 40.

Full Layer 2 API + macro pipeline + regime classifier + academic view (Layer 3a)
+ ontology explorer + network visualizer + risk analytics + regulatory exporters
+ simulation lab + commercial security (Layer 3b) + scenario pipeline
+ contagion accuracy evaluation.
Phase D continues.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from guhmm.api.middleware.audit_logger import AuditLoggerMiddleware
from guhmm.api.middleware.rate_limiter import RateLimiterMiddleware
from guhmm.api.routes import (
    accuracy,
    analysis,
    benchmarks,
    calibration,
    commercial,
    distributions,
    events,
    evidence,
    exports,
    health,
    macro,
    ml,
    monitoring,
    network,
    ontology,
    provenance,
    risk,
    runs,
    scenarios,
    simulation_lab,
    validation,
)

app = FastAPI(
    title="GUHMM API",
    description="Global Unified Heterodox Macroeconomic Model — Evidence System API",
    version="5.0.0",
)

# CORS — allow local development (GET + POST for calibration endpoints)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "Authorization", "X-Client-Id"],
)

# Sprint 35 — Commercial security middleware
# Order matters: audit wraps rate limiter, so both accepts and rejects are logged
app.add_middleware(AuditLoggerMiddleware)
app.add_middleware(RateLimiterMiddleware)

# Register routers — Sprint 30 (existing)
app.include_router(health.router)
app.include_router(runs.router)
app.include_router(analysis.router)

# Register routers — Sprint 31 (new)
app.include_router(benchmarks.router)
app.include_router(distributions.router)
app.include_router(provenance.router)
app.include_router(events.router)
app.include_router(macro.router)
app.include_router(calibration.router)
app.include_router(evidence.router)
app.include_router(ontology.router)

# Register routers — Sprint 33 (network visualizer)
app.include_router(network.router)

# Register routers — Sprint 34 (risk analytics + exports + simulation lab)
app.include_router(risk.router)
app.include_router(exports.router)
app.include_router(simulation_lab.router)

# Register routers — Sprint 35 (commercial security, Layer 3b)
app.include_router(commercial.router)

# Register routers — Sprint 36 (scenario pipeline)
app.include_router(scenarios.router)

# Register routers — Sprint 37 (validation campaign + compute status)
app.include_router(validation.router)

# Register routers — Sprint 38 (live monitoring + early warning)
app.include_router(monitoring.router)

# Register routers — Sprint 39 (ML meta-layer + trade signals)
app.include_router(ml.router)

# Register routers — Sprint 40 (contagion accuracy evaluation)
app.include_router(accuracy.router)
