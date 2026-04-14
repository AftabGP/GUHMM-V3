"""Abstract base class for institution-level data fetchers — Sprint 50.

Separate from macro/base_fetcher.py: institution fetchers return multi-field
records per filing (all balance sheet items for one bank for one period),
not single time series.

All V3 institution fetchers extend this class:
  - edgar_fetcher.py  (Sprint 50)
  - ffiec_fetcher.py   (Sprint 51)
  - eba_fetcher.py     (Sprint 51)
  - dfast_fetcher.py   (Sprint 51)
  - dtcc_fetcher.py    (Sprint 52)
"""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from datetime import date

from guhmm.fetchers.models import InstitutionFetchResult

logger = logging.getLogger(__name__)


class InstitutionFetcher(ABC):
    """Abstract base class for institution-level data fetchers.

    Each fetcher wraps a free public API or bulk data source and returns
    InstitutionFetchResult objects containing multi-field extractions
    from regulatory filings.

    Subclasses must implement fetch_institution() and available_fields().
    """

    source: str = ""

    @abstractmethod
    def fetch_institution(
        self,
        identifier: str,
        period_end: date,
    ) -> InstitutionFetchResult:
        """Fetch all available fields for one institution for one reporting period.

        Args:
            identifier: Source-specific institution identifier
                (CIK for EDGAR, RSSD ID for FFIEC, LEI for EBA).
            period_end: Reporting period end date (e.g., 2024-12-31 for Q4).

        Returns:
            InstitutionFetchResult with filing metadata and extracted fields.
        """
        ...

    @abstractmethod
    def fetch_history(
        self,
        identifier: str,
        start: date,
        end: date,
    ) -> list[InstitutionFetchResult]:
        """Fetch all available filings for one institution between dates.

        Args:
            identifier: Source-specific institution identifier.
            start: Start date (inclusive).
            end: End date (inclusive).

        Returns:
            List of InstitutionFetchResult, one per filing period found.
        """
        ...

    @abstractmethod
    def available_fields(self) -> list[str]:
        """List canonical field names this fetcher can provide."""
        ...
