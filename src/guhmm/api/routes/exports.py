"""Export routes — Sprint 34.

5 endpoints: EBA, DFAST, FSB, government view, open data.
Layer 3c outputs — regulatory format, tamper-evident.

References:
    - EBA (2023) "EU-wide Stress Test Methodological Note"
    - Federal Reserve (2023) "DFAST 2023 Stress Test Methodology"
    - FSB (2023) "Global Monitoring Report on NBFI"
"""

import logging
import re
from typing import Any

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import PlainTextResponse

from guhmm.api.models import (
    ExportResponse,
    GovernmentViewResponse,
)
from guhmm.risk.government_view import build_government_view
from guhmm.risk.regulatory_exporters import (
    export_dfast_ccar,
    export_eba_stress_test,
    export_fsb_systemic,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/export", tags=["export"])

# In-memory run data store: run_id -> Layer 2 data
_run_data_store: dict[str, dict[str, Any]] = {}


def set_run_data_store(data: dict[str, dict[str, Any]]) -> None:
    """Set run data store (for testing)."""
    _run_data_store.clear()
    _run_data_store.update(data)


def clear_run_data_store() -> None:
    """Clear run data store."""
    _run_data_store.clear()


def _validate_run_id(run_id: str) -> None:
    """Validate UUID format."""
    if not re.match(r"^[a-f0-9\-]{36}$", run_id):
        raise HTTPException(status_code=400, detail="Invalid run_id format")


def _get_run_data(run_id: str) -> dict[str, Any]:
    """Get Layer 2 data for a run."""
    _validate_run_id(run_id)
    if run_id not in _run_data_store:
        raise HTTPException(status_code=404, detail="Run not found")
    return _run_data_store[run_id]


@router.get("/eba/{run_id}")
async def export_eba(run_id: str) -> ExportResponse:
    """Export EBA EU-wide stress test CSV.

    Maps GUHMM quarterly time series to EBA template fields.
    Reference: EBA (2023) Methodological Note.
    """
    run_data = _get_run_data(run_id)
    result = export_eba_stress_test(run_data, run_id)
    return ExportResponse(
        format_name=result.format_name,
        filename=result.filename,
        row_count=result.row_count,
        content_type=result.content_type,
    )


@router.get("/eba/{run_id}/download")
async def download_eba(run_id: str) -> PlainTextResponse:
    """Download EBA stress test CSV file."""
    run_data = _get_run_data(run_id)
    result = export_eba_stress_test(run_data, run_id)
    return PlainTextResponse(
        content=result.content,
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={result.filename}"},
    )


@router.get("/dfast/{run_id}")
async def export_dfast(run_id: str) -> ExportResponse:
    """Export Fed DFAST/CCAR format CSV.

    Maps GUHMM data to FR Y-14A schedule fields (14-quarter horizon).
    Reference: Federal Reserve (2023) DFAST Methodology.
    """
    run_data = _get_run_data(run_id)
    result = export_dfast_ccar(run_data, run_id)
    return ExportResponse(
        format_name=result.format_name,
        filename=result.filename,
        row_count=result.row_count,
        content_type=result.content_type,
    )


@router.get("/fsb/{run_id}")
async def export_fsb(run_id: str) -> ExportResponse:
    """Export FSB systemic risk indicators (SRISK, CoVaR, MES).

    Reference: FSB (2023), Brownlees & Engle (2017), Adrian & Brunnermeier (2016).
    """
    _validate_run_id(run_id)
    result = export_fsb_systemic(run_id=run_id)
    return ExportResponse(
        format_name=result.format_name,
        filename=result.filename,
        row_count=result.row_count,
        content_type=result.content_type,
    )


@router.get("/government/{run_id}", response_model=GovernmentViewResponse)
async def export_government_view(run_id: str) -> GovernmentViewResponse:
    """Layer 3c government view — official, tamper-evident.

    Includes policy variable mapping, standardized metrics,
    SHA-256 + RFC 3161 integrity references.
    """
    run_data = _get_run_data(run_id)
    view = build_government_view(
        run_id=run_id,
        run_data=run_data,
        srm_hash=run_data.get("integrity", {}).get("sha256"),
        rfc3161_ref=run_data.get("integrity", {}).get("rfc3161_timestamp"),
    )
    return GovernmentViewResponse(**view)


@router.get("/open-data/{run_id}")
async def export_open_data(
    run_id: str,
    format: str = Query("csv", description="Export format: csv, json"),
) -> Any:
    """Open data export in CSV or JSON format.

    FAIR Data Principles (Wilkinson et al. 2016): Findable, Accessible,
    Interoperable, Reusable.
    """
    if format not in ("csv", "json"):
        raise HTTPException(status_code=400, detail="Format must be 'csv' or 'json'")

    run_data = _get_run_data(run_id)

    if format == "csv":
        result = export_eba_stress_test(run_data, run_id)
        return PlainTextResponse(
            content=result.content,
            media_type="text/csv",
            headers={"Content-Disposition": f"attachment; filename=GUHMM-{run_id}.csv"},
        )
    elif format == "json":
        return {
            "run_id": run_id,
            "format": "json",
            "time_series": run_data.get("time_series", {}),
            "config": run_data.get("config", {}),
        }
    else:
        raise HTTPException(status_code=400, detail="Format must be 'csv' or 'json'")
