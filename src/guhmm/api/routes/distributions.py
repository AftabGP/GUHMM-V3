"""Monte Carlo distribution routes — Sprint 31.

Serves confidence intervals and distribution summaries from simulation_distributions table.
All queries use parameterized SQL.
"""

import logging
from typing import Any

from fastapi import APIRouter, HTTPException, Query

from guhmm.api.deps import get_db_connection
from guhmm.api.models import DistributionEntry, DistributionListResponse

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/runs", tags=["distributions"])

# In-memory store: run_id -> list of distribution dicts
_distribution_store: dict[str, list[dict[str, Any]]] = {}


def add_distributions_to_store(
    run_id: str, distributions: list[dict[str, Any]]
) -> None:
    """Add distribution data to in-memory store (for testing/dev)."""
    _distribution_store[run_id] = distributions


def clear_store() -> None:
    """Clear in-memory store."""
    _distribution_store.clear()


@router.get("/{run_id}/distributions", response_model=DistributionListResponse)
async def list_distributions(
    run_id: str,
    scenario: str | None = Query(None, description="Filter by scenario name"),
) -> DistributionListResponse:
    """List Monte Carlo distributions for a run (Layer 2)."""
    conn = get_db_connection()
    if conn is not None:
        try:
            with conn.cursor() as cur:
                if scenario:
                    cur.execute(
                        """SELECT scenario_name, metric_name, mean, std,
                                  ci_lower, ci_upper
                           FROM simulation_distributions
                           WHERE run_id = %s AND scenario_name = %s
                           ORDER BY scenario_name, metric_name""",
                        (run_id, scenario),
                    )
                else:
                    cur.execute(
                        """SELECT scenario_name, metric_name, mean, std,
                                  ci_lower, ci_upper
                           FROM simulation_distributions
                           WHERE run_id = %s
                           ORDER BY scenario_name, metric_name""",
                        (run_id,),
                    )
                rows = cur.fetchall()
        finally:
            conn.close()

        entries = [
            DistributionEntry(
                scenario_name=row[0],
                metric_name=row[1],
                mean=row[2],
                std=row[3],
                ci_lower=row[4],
                ci_upper=row[5],
            )
            for row in rows
        ]
        return DistributionListResponse(
            run_id=run_id, distributions=entries, total=len(entries)
        )

    # Fallback: in-memory store
    if run_id not in _distribution_store:
        raise HTTPException(status_code=404, detail=f"Run {run_id} not found")

    items = _distribution_store[run_id]
    if scenario:
        items = [d for d in items if d.get("scenario_name") == scenario]

    entries = [DistributionEntry(**d) for d in items]
    return DistributionListResponse(
        run_id=run_id, distributions=entries, total=len(entries)
    )
