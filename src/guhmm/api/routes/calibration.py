"""Calibration routes — Sprint 31 + Sprint 42 crisis calibration.

Wraps the deterministic regime classifier (27 states) as HTTP endpoints.
Sprint 42 adds crisis-specific Black-it calibration endpoints.
"""

import logging
from dataclasses import asdict
from typing import Optional

from fastapi import APIRouter, HTTPException, Query

from guhmm.api.models import (
    RegimeClassifyRequest,
    RegimeResponse,
    RegimeSequenceRequest,
)
from guhmm.calibration.crisis_calibrator import (
    CRISIS_SPECS,
    calibrate_crisis,
    get_latest_calibration,
    list_all_calibrations,
)
from guhmm.calibration.regime_classifier import (
    DEFAULT_THRESHOLDS,
    RegimeThresholds,
    classify_regime,
    classify_sequence,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/calibration", tags=["calibration"])


def _classification_to_response(rc) -> RegimeResponse:
    """Convert RegimeClassification dataclass to Pydantic RegimeResponse."""
    return RegimeResponse(
        country=rc.country,
        date=rc.date,
        gdp_growth=rc.gdp_growth,
        cpi_inflation=rc.cpi_inflation,
        credit_gap=rc.credit_gap,
        gdp_regime=rc.gdp_regime.value,
        inflation_regime=rc.inflation_regime.value,
        credit_regime=rc.credit_regime.value,
        composite_code=rc.composite_code,
        is_crisis=rc.is_crisis,
    )


def _build_thresholds(
    gdp_contraction: float | None = None,
    gdp_high_growth: float | None = None,
    cpi_deflation: float | None = None,
    cpi_high_inflation: float | None = None,
    credit_deleveraging: float | None = None,
    credit_boom: float | None = None,
) -> RegimeThresholds:
    """Build RegimeThresholds with overrides on top of defaults."""
    defaults = asdict(DEFAULT_THRESHOLDS)
    overrides = {
        "gdp_contraction": gdp_contraction,
        "gdp_high_growth": gdp_high_growth,
        "cpi_deflation": cpi_deflation,
        "cpi_high_inflation": cpi_high_inflation,
        "credit_deleveraging": credit_deleveraging,
        "credit_boom": credit_boom,
    }
    merged = {k: (overrides[k] if overrides[k] is not None else v) for k, v in defaults.items()}
    return RegimeThresholds(**merged)


@router.get("/thresholds")
async def get_thresholds() -> dict[str, float]:
    """Return default regime classification thresholds."""
    return asdict(DEFAULT_THRESHOLDS)


@router.post("/classify", response_model=RegimeResponse)
async def classify_single(
    req: RegimeClassifyRequest,
    gdp_contraction: float | None = Query(None),
    gdp_high_growth: float | None = Query(None),
    cpi_deflation: float | None = Query(None),
    cpi_high_inflation: float | None = Query(None),
    credit_deleveraging: float | None = Query(None),
    credit_boom: float | None = Query(None),
) -> RegimeResponse:
    """Classify a single country-quarter into one of 27 regime states."""
    thresholds = _build_thresholds(
        gdp_contraction=gdp_contraction,
        gdp_high_growth=gdp_high_growth,
        cpi_deflation=cpi_deflation,
        cpi_high_inflation=cpi_high_inflation,
        credit_deleveraging=credit_deleveraging,
        credit_boom=credit_boom,
    )
    result = classify_regime(
        country=req.country,
        quarter_date=req.quarter_date,
        gdp_growth=req.gdp_growth,
        cpi_inflation=req.cpi_inflation,
        credit_gap=req.credit_gap,
        thresholds=thresholds,
    )
    return _classification_to_response(result)


@router.post("/classify-sequence", response_model=list[RegimeResponse])
async def classify_multi(
    req: RegimeSequenceRequest,
    gdp_contraction: float | None = Query(None),
    gdp_high_growth: float | None = Query(None),
    cpi_deflation: float | None = Query(None),
    cpi_high_inflation: float | None = Query(None),
    credit_deleveraging: float | None = Query(None),
    credit_boom: float | None = Query(None),
) -> list[RegimeResponse]:
    """Classify a sequence of quarters into regime states."""
    thresholds = _build_thresholds(
        gdp_contraction=gdp_contraction,
        gdp_high_growth=gdp_high_growth,
        cpi_deflation=cpi_deflation,
        cpi_high_inflation=cpi_high_inflation,
        credit_deleveraging=credit_deleveraging,
        credit_boom=credit_boom,
    )
    results = classify_sequence(
        country=req.country,
        quarters=req.quarters,
        gdp_values=req.gdp_values,
        cpi_values=req.cpi_values,
        credit_values=req.credit_values,
        thresholds=thresholds,
    )
    return [_classification_to_response(r) for r in results]


# ── Sprint 42: Crisis-specific calibration endpoints ──────────────────


@router.get("/crisis")
async def list_crisis_calibrations() -> dict:
    """List all crisis calibration runs.

    Returns stored calibration results from PostgreSQL, or available
    crisis specs if database is unavailable.
    """
    try:
        from guhmm.calibration.country_calibrator import build_db_url
        import psycopg2

        db_url = build_db_url()
        if db_url:
            conn = psycopg2.connect(db_url)
            try:
                runs = list_all_calibrations(conn)
                return {"runs": runs, "source": "database"}
            finally:
                conn.close()
    except Exception as e:
        logger.warning("DB unavailable for crisis calibrations: %s", e)

    # Fallback: return available specs without stored results
    specs = [
        {
            "crisis_id": cid,
            "observed_gdp_decline": spec.observed_gdp_decline,
            "training_window": f"{spec.training_start} to {spec.training_end}",
            "validation_window": f"{spec.validation_start} to {spec.validation_end}",
            "status": "not_calibrated",
        }
        for cid, spec in CRISIS_SPECS.items()
    ]
    return {"specs": specs, "source": "in_memory"}


@router.get("/crisis/{crisis_id}/latest")
async def get_latest_crisis_calibration(crisis_id: str) -> dict:
    """Get the latest calibration result for a specific crisis episode.

    Args:
        crisis_id: Crisis episode identifier (e.g., "gfc_2008").
    """
    if crisis_id not in CRISIS_SPECS:
        raise HTTPException(
            status_code=404,
            detail=f"Unknown crisis ID: {crisis_id}. "
            f"Available: {list(CRISIS_SPECS.keys())}",
        )

    try:
        from guhmm.calibration.country_calibrator import build_db_url
        import psycopg2

        db_url = build_db_url()
        if db_url:
            conn = psycopg2.connect(db_url)
            try:
                result = get_latest_calibration(conn, crisis_id)
                if result:
                    return {"calibration": result, "source": "database"}
            finally:
                conn.close()
    except Exception as e:
        logger.warning("DB unavailable for crisis calibration lookup: %s", e)

    # No stored result — return spec info
    spec = CRISIS_SPECS[crisis_id]
    return {
        "calibration": None,
        "spec": {
            "crisis_id": crisis_id,
            "observed_gdp_decline": spec.observed_gdp_decline,
            "param_names": spec.param_names,
            "training_window": f"{spec.training_start} to {spec.training_end}",
            "validation_window": f"{spec.validation_start} to {spec.validation_end}",
        },
        "source": "not_calibrated",
    }


@router.post("/crisis/{crisis_id}")
async def run_crisis_calibration(crisis_id: str) -> dict:
    """Run Black-it calibration for a specific crisis episode.

    This is a long-running operation. Uses the Julia bridge (juliacall
    or subprocess fallback) to run simulations during calibration.

    Args:
        crisis_id: Crisis episode identifier (e.g., "gfc_2008").
    """
    if crisis_id not in CRISIS_SPECS:
        raise HTTPException(
            status_code=404,
            detail=f"Unknown crisis ID: {crisis_id}. "
            f"Available: {list(CRISIS_SPECS.keys())}",
        )

    spec = CRISIS_SPECS[crisis_id]

    # Get Julia bridge
    try:
        from guhmm.calibration.julia_bridge import JuliaBridge

        bridge = JuliaBridge.create_with_fallback()
    except Exception as e:
        logger.error("Julia bridge init failed: %s", e)
        raise HTTPException(
            status_code=503,
            detail="Julia bridge unavailable. Ensure Julia is installed and on PATH.",
        )

    # Get DB connection (optional)
    conn = None
    try:
        from guhmm.calibration.country_calibrator import build_db_url
        import psycopg2

        db_url = build_db_url()
        if db_url:
            conn = psycopg2.connect(db_url)
    except Exception as e:
        logger.warning("DB unavailable — calibration results will not be persisted: %s", e)

    try:
        result = calibrate_crisis(spec, bridge, conn)
        return {"result": result, "status": "completed"}
    except Exception as e:
        logger.error("Crisis calibration failed for %s: %s", crisis_id, e)
        raise HTTPException(
            status_code=500,
            detail="Calibration failed. Check server logs for details.",
        )
    finally:
        if conn:
            conn.close()
