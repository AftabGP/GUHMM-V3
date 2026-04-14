"""Base fetcher interface for macro data pipeline — Sprint 30."""

from abc import ABC, abstractmethod
from datetime import date

from guhmm.macro.models import FetchResult, MacroSeries


class BaseFetcher(ABC):
    """Abstract base class for all macro data fetchers.

    Each fetcher wraps a free public API and returns MacroSeries objects.
    Subclasses must implement fetch_series().
    """

    source: str = ""

    @abstractmethod
    def fetch_series(
        self,
        series_id: str,
        start: date,
        end: date,
        country: str | None = None,
    ) -> FetchResult:
        """Fetch a single time series.

        Args:
            series_id: Source-specific series identifier (e.g., 'GDPC1' for FRED).
            start: Start date (inclusive).
            end: End date (inclusive).
            country: ISO 3166-1 alpha-2 code (optional, for multi-country sources).

        Returns:
            FetchResult with success status and MacroSeries if successful.
        """
        ...

    @abstractmethod
    def available_series(self) -> list[str]:
        """List series IDs this fetcher can provide."""
        ...
