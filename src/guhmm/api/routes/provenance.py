"""Calibration provenance routes — Sprint 31.

Serves parameter-source chains from simulation_provenance table.
All queries use parameterized SQL.
"""

import logging
from typing import Any

from fastapi import APIRouter, HTTPException

from guhmm.api.deps import get_db_connection
from guhmm.api.models import ProvenanceEntry, ProvenanceListResponse

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/runs", tags=["provenance"])

# In-memory store: run_id -> list of provenance dicts
_provenance_store: dict[str, list[dict[str, Any]]] = {}


def add_provenance_to_store(
    run_id: str, provenance: list[dict[str, Any]]
) -> None:
    """Add provenance data to in-memory store (for testing/dev)."""
    _provenance_store[run_id] = provenance


def clear_store() -> None:
    """Clear in-memory store."""
    _provenance_store.clear()


@router.get("/{run_id}/provenance", response_model=ProvenanceListResponse)
async def list_provenance(run_id: str) -> ProvenanceListResponse:
    """List calibration provenance for a run (Layer 2)."""
    conn = get_db_connection()
    if conn is not None:
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """SELECT parameter_name, parameter_value,
                              source_type, source_reference
                       FROM simulation_provenance
                       WHERE run_id = %s
                       ORDER BY parameter_name""",
                    (run_id,),
                )
                rows = cur.fetchall()
        finally:
            conn.close()

        entries = [
            ProvenanceEntry(
                parameter_name=row[0],
                parameter_value=row[1],
                source_type=row[2],
                source_reference=row[3],
            )
            for row in rows
        ]
        return ProvenanceListResponse(
            run_id=run_id, provenance=entries, total=len(entries)
        )

    # Fallback: in-memory store
    if run_id not in _provenance_store:
        raise HTTPException(status_code=404, detail=f"Run {run_id} not found")

    entries = [ProvenanceEntry(**p) for p in _provenance_store[run_id]]
    return ProvenanceListResponse(
        run_id=run_id, provenance=entries, total=len(entries)
    )
