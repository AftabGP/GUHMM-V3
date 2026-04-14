"""Simulation event routes — Sprint 31.

Serves stress triggers, regime changes, and forced sale events
from simulation_events table.
All queries use parameterized SQL.
"""

import json
import logging
import re
from typing import Any

from fastapi import APIRouter, HTTPException, Query

from guhmm.api.deps import get_db_connection
from guhmm.api.models import EventEntry, EventListResponse

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/runs", tags=["events"])

# Whitelist for event_type filter — only alphanumeric + underscore
_VALID_EVENT_TYPE_PATTERN = re.compile(r"^[a-z_]{1,64}$")

# In-memory store: run_id -> list of event dicts
_event_store: dict[str, list[dict[str, Any]]] = {}


def add_events_to_store(run_id: str, events: list[dict[str, Any]]) -> None:
    """Add event data to in-memory store (for testing/dev)."""
    _event_store[run_id] = events


def clear_store() -> None:
    """Clear in-memory store."""
    _event_store.clear()


@router.get("/{run_id}/events", response_model=EventListResponse)
async def list_events(
    run_id: str,
    event_type: str | None = Query(None, description="Filter by event type"),
    quarter: int | None = Query(None, ge=0, le=400, description="Filter by quarter number"),
) -> EventListResponse:
    """List simulation events for a run (Layer 1 event log)."""
    if event_type and not _VALID_EVENT_TYPE_PATTERN.match(event_type):
        raise HTTPException(status_code=400, detail="Invalid event_type format")

    conn = get_db_connection()
    if conn is not None:
        try:
            # Build parameterized WHERE clause
            conditions = ["run_id = %s"]
            params: list[Any] = [run_id]
            if event_type:
                conditions.append("event_type = %s")
                params.append(event_type)
            if quarter is not None:
                conditions.append("quarter = %s")
                params.append(quarter)

            where = " AND ".join(conditions)
            with conn.cursor() as cur:
                cur.execute(
                    f"""SELECT quarter, event_type, agent_type, agent_id, details
                       FROM simulation_events
                       WHERE {where}
                       ORDER BY quarter""",
                    tuple(params),
                )
                rows = cur.fetchall()
        finally:
            conn.close()

        entries = [
            EventEntry(
                quarter=row[0],
                event_type=row[1],
                agent_type=row[2],
                agent_id=row[3],
                details=row[4] if isinstance(row[4], dict) else json.loads(row[4] or "{}"),
            )
            for row in rows
        ]
        return EventListResponse(
            run_id=run_id, events=entries, total=len(entries)
        )

    # Fallback: in-memory store
    if run_id not in _event_store:
        raise HTTPException(status_code=404, detail=f"Run {run_id} not found")

    items = _event_store[run_id]
    if event_type:
        items = [e for e in items if e.get("event_type") == event_type]
    if quarter is not None:
        items = [e for e in items if e.get("quarter") == quarter]

    entries = [EventEntry(**e) for e in items]
    return EventListResponse(
        run_id=run_id, events=entries, total=len(entries)
    )
