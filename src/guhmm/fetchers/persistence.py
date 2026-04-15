"""PostgreSQL persistence for institution-level fetcher data — Sprint 52.

Writes InstitutionFetchResult records into the institution_positions and
filing_metadata tables (DDL: scripts/create_institution_positions.sql).
Reads back snapshots and time series panels for calibration.

All queries parameterized (OWASP SQL injection prevention).
Graceful fallback to in-memory dict when DB unavailable.

References:
  - Wilkinson et al. (2016): FAIR data principles (data provenance)
  - Debreceny et al. (2010): XBRL data quality (vintage tracking)
"""

from __future__ import annotations

import logging
from datetime import UTC, date, datetime
from typing import Any, Optional

from guhmm.fetchers.models import (
    FieldExtraction,
    FilingRecord,
    InstitutionFetchResult,
)

logger = logging.getLogger(__name__)


def _get_connection() -> Any:
    """Get a PostgreSQL connection via psycopg2.

    Returns None if psycopg2 is not installed or DB is unavailable.
    """
    try:
        import os

        import psycopg2

        dsn = os.environ.get(
            "DATABASE_URL",
            "postgresql://postgres@localhost:5432/guhmm_v2",
        )
        conn = psycopg2.connect(dsn)
        return conn
    except Exception as e:
        logger.debug("DB connection unavailable: %s", e)
        return None


def persist_fetch_result(
    result: InstitutionFetchResult,
    institution_uuid: Optional[str] = None,
) -> bool:
    """Write a fetch result to PostgreSQL.

    Inserts into filing_metadata (once per filing) and
    institution_positions (one row per field).

    Args:
        result: Successful InstitutionFetchResult.
        institution_uuid: UUID from the institutions table. If None,
            uses filing.institution_cik as fallback text.

    Returns:
        True if persisted to DB, False if fallback (in-memory only).
    """
    if not result.success or not result.filing:
        return False

    conn = _get_connection()
    if conn is None:
        logger.info("DB unavailable — fetch result not persisted")
        return False

    filing = result.filing
    inst_id = institution_uuid or filing.institution_cik
    vintage = result.fetch_time

    try:
        with conn:
            with conn.cursor() as cur:
                # Upsert filing_metadata
                cur.execute(
                    """
                    INSERT INTO filing_metadata
                        (filing_id, institution_id, source, filing_type,
                         period_end, filed_date, url, sha256,
                         parser_version, field_count, parsed_at)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (filing_id) DO UPDATE SET
                        field_count = EXCLUDED.field_count,
                        parsed_at = EXCLUDED.parsed_at
                    """,
                    (
                        filing.filing_id,
                        inst_id,
                        filing.source,
                        filing.filing_type,
                        filing.period_end,
                        filing.filed_date,
                        filing.url,
                        filing.sha256,
                        filing.parser_version,
                        result.field_count,
                        vintage,
                    ),
                )

                # Insert position rows
                for field in result.fields:
                    cur.execute(
                        """
                        INSERT INTO institution_positions
                            (time, institution_id, source, filing_id,
                             field_name, field_value, unit, vintage, sha256)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                        ON CONFLICT (time, institution_id, field_name, vintage)
                        DO UPDATE SET
                            field_value = EXCLUDED.field_value,
                            source = EXCLUDED.source
                        """,
                        (
                            datetime.combine(
                                filing.period_end, datetime.min.time(), tzinfo=UTC
                            ),
                            inst_id,
                            filing.source,
                            filing.filing_id,
                            field.field_name,
                            field.value,
                            field.unit,
                            vintage,
                            filing.sha256,
                        ),
                    )

                    # Data lineage
                    cur.execute(
                        """
                        INSERT INTO data_lineage
                            (institution_id, field_name, time,
                             source_filing, extraction_method,
                             confidence, xbrl_concept, ffiec_mdrm, notes)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                        """,
                        (
                            inst_id,
                            field.field_name,
                            datetime.combine(
                                filing.period_end, datetime.min.time(), tzinfo=UTC
                            ),
                            filing.filing_id,
                            field.extraction_method.value,
                            field.confidence,
                            field.xbrl_concept,
                            field.ffiec_mdrm,
                            field.notes,
                        ),
                    )

        logger.info(
            "Persisted %d fields for %s/%s to DB",
            result.field_count, filing.source, filing.institution_cik,
        )
        return True

    except Exception as e:
        logger.error("DB persist failed: %s", e)
        return False
    finally:
        conn.close()


def load_latest_position(
    institution_id: str,
    field_name: str,
    source: Optional[str] = None,
) -> Optional[dict[str, Any]]:
    """Load the most recent position for one institution/field.

    Args:
        institution_id: UUID or CIK.
        field_name: Canonical field name.
        source: Optional source filter (e.g., 'edgar', 'ffiec').

    Returns:
        Dict with time, field_value, unit, source, vintage — or None.
    """
    conn = _get_connection()
    if conn is None:
        return None

    try:
        with conn:
            with conn.cursor() as cur:
                if source:
                    cur.execute(
                        """
                        SELECT time, field_value, unit, source, vintage
                        FROM institution_positions
                        WHERE institution_id = %s
                          AND field_name = %s
                          AND source = %s
                        ORDER BY time DESC, vintage DESC
                        LIMIT 1
                        """,
                        (institution_id, field_name, source),
                    )
                else:
                    cur.execute(
                        """
                        SELECT time, field_value, unit, source, vintage
                        FROM institution_positions
                        WHERE institution_id = %s
                          AND field_name = %s
                        ORDER BY time DESC, vintage DESC
                        LIMIT 1
                        """,
                        (institution_id, field_name),
                    )

                row = cur.fetchone()
                if row is None:
                    return None

                return {
                    "time": row[0],
                    "field_value": row[1],
                    "unit": row[2],
                    "source": row[3],
                    "vintage": row[4],
                }
    except Exception as e:
        logger.error("DB load_latest_position failed: %s", e)
        return None
    finally:
        conn.close()


def load_snapshot(
    institution_id: str,
    period_end: date,
    source: Optional[str] = None,
) -> list[dict[str, Any]]:
    """Load all fields for one institution at one reporting date.

    Returns list of dicts with field_name, field_value, unit, source, vintage.
    """
    conn = _get_connection()
    if conn is None:
        return []

    try:
        with conn:
            with conn.cursor() as cur:
                period_ts = datetime.combine(
                    period_end, datetime.min.time(), tzinfo=UTC
                )
                if source:
                    cur.execute(
                        """
                        SELECT DISTINCT ON (field_name)
                            field_name, field_value, unit, source, vintage
                        FROM institution_positions
                        WHERE institution_id = %s
                          AND time = %s
                          AND source = %s
                        ORDER BY field_name, vintage DESC
                        """,
                        (institution_id, period_ts, source),
                    )
                else:
                    cur.execute(
                        """
                        SELECT DISTINCT ON (field_name)
                            field_name, field_value, unit, source, vintage
                        FROM institution_positions
                        WHERE institution_id = %s
                          AND time = %s
                        ORDER BY field_name, vintage DESC
                        """,
                        (institution_id, period_ts),
                    )

                rows = cur.fetchall()
                return [
                    {
                        "field_name": r[0],
                        "field_value": r[1],
                        "unit": r[2],
                        "source": r[3],
                        "vintage": r[4],
                    }
                    for r in rows
                ]
    except Exception as e:
        logger.error("DB load_snapshot failed: %s", e)
        return []
    finally:
        conn.close()


def load_panel(
    institution_id: str,
    field_name: str,
    start: date,
    end: date,
    source: Optional[str] = None,
) -> list[dict[str, Any]]:
    """Load a time series panel for one institution/field over a date range.

    Returns list of dicts sorted by time ascending.
    """
    conn = _get_connection()
    if conn is None:
        return []

    try:
        with conn:
            with conn.cursor() as cur:
                start_ts = datetime.combine(
                    start, datetime.min.time(), tzinfo=UTC
                )
                end_ts = datetime.combine(
                    end, datetime.min.time(), tzinfo=UTC
                )

                if source:
                    cur.execute(
                        """
                        SELECT DISTINCT ON (time)
                            time, field_value, unit, source, vintage
                        FROM institution_positions
                        WHERE institution_id = %s
                          AND field_name = %s
                          AND source = %s
                          AND time >= %s
                          AND time <= %s
                        ORDER BY time ASC, vintage DESC
                        """,
                        (institution_id, field_name, source, start_ts, end_ts),
                    )
                else:
                    cur.execute(
                        """
                        SELECT DISTINCT ON (time)
                            time, field_value, unit, source, vintage
                        FROM institution_positions
                        WHERE institution_id = %s
                          AND field_name = %s
                          AND time >= %s
                          AND time <= %s
                        ORDER BY time ASC, vintage DESC
                        """,
                        (institution_id, field_name, start_ts, end_ts),
                    )

                rows = cur.fetchall()
                return [
                    {
                        "time": r[0],
                        "field_value": r[1],
                        "unit": r[2],
                        "source": r[3],
                        "vintage": r[4],
                    }
                    for r in rows
                ]
    except Exception as e:
        logger.error("DB load_panel failed: %s", e)
        return []
    finally:
        conn.close()
