"""Macro data pipeline orchestrator — Sprint 30.

Coordinates fetchers, validates results, and stores to PostgreSQL.
All queries use parameterized statements (psycopg2 %s placeholders).
"""

import logging
from datetime import date

import psycopg2

from guhmm.macro.base_fetcher import BaseFetcher
from guhmm.macro.models import FetchResult, MacroSeries

logger = logging.getLogger(__name__)


class MacroPipeline:
    """Orchestrate macro data fetching, validation, and storage.

    Args:
        fetchers: List of BaseFetcher instances to use.
        db_url: PostgreSQL connection string (optional — skip DB writes if None).
    """

    def __init__(
        self,
        fetchers: list[BaseFetcher] | None = None,
        db_url: str | None = None,
    ) -> None:
        self.fetchers = fetchers or []
        self.db_url = db_url
        self._results: list[FetchResult] = []

    def add_fetcher(self, fetcher: BaseFetcher) -> None:
        """Register a fetcher."""
        self.fetchers.append(fetcher)

    def fetch_all(
        self,
        series_ids: list[tuple[str, str]],
        start: date,
        end: date,
        country: str | None = None,
    ) -> list[FetchResult]:
        """Fetch multiple series across fetchers.

        Args:
            series_ids: List of (source, series_id) tuples.
            start: Start date.
            end: End date.
            country: Default country code.

        Returns:
            List of FetchResult objects.
        """
        results = []
        fetcher_map = {f.source: f for f in self.fetchers}

        for source, sid in series_ids:
            fetcher = fetcher_map.get(source)
            if fetcher is None:
                results.append(
                    FetchResult(success=False, error=f"No fetcher for source: {source}")
                )
                continue
            result = fetcher.fetch_series(sid, start, end, country=country)
            results.append(result)
            if result.success:
                logger.info("Fetched %s:%s — %d observations", source, sid, len(result.series.dates))
            else:
                logger.warning("Failed %s:%s — %s", source, sid, result.error)

        self._results = results
        return results

    def store_to_db(self, series_list: list[MacroSeries]) -> int:
        """Store macro series to PostgreSQL macro_series table.

        Uses parameterized queries (psycopg2 %s placeholders).
        Returns number of rows inserted.
        """
        if self.db_url is None:
            logger.warning("No db_url configured — skipping DB write")
            return 0

        rows_inserted = 0
        conn = psycopg2.connect(self.db_url)
        try:
            with conn.cursor() as cur:
                for series in series_list:
                    records = series.to_records()
                    for rec in records:
                        cur.execute(
                            """INSERT INTO macro_series
                               (series_id, source, country, date, value,
                                unit, frequency, vintage_date)
                               VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                               ON CONFLICT (series_id, date, vintage_date) DO UPDATE
                               SET value = EXCLUDED.value""",
                            (
                                rec["series_id"],
                                rec["source"],
                                rec["country"],
                                rec["date"],
                                rec["value"],
                                rec["unit"],
                                rec["frequency"],
                                rec["vintage_date"],
                            ),
                        )
                        rows_inserted += 1
            conn.commit()
        finally:
            conn.close()

        logger.info("Stored %d rows to macro_series", rows_inserted)
        return rows_inserted

    def get_successful_series(self) -> list[MacroSeries]:
        """Return all successfully fetched series from last fetch_all() call."""
        return [r.series for r in self._results if r.success and r.series is not None]
