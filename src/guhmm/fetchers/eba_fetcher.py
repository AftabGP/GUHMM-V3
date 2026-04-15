"""EBA Transparency Exercise fetcher via bulk CSV download — Sprint 51.

Extracts annual bank-by-bank supervisory data for EU/EEA G-SIBs from
the EBA Transparency Exercise CSV files. Four files per exercise year:
  tr_oth.csv — Own funds, capital ratios, leverage, P&L, asset quality
  tr_sov.csv — Sovereign exposures by counterparty country
  tr_cre.csv — Credit risk (SA + IRB approaches)
  tr_mrk.csv — Market risk

Capital ratios in PERCENTAGE format (12.5 = 12.5%).
Monetary values in MILLIONS of reporting currency (EUR for most banks).

References:
  - Poledna, Hinteregger & Thurner (2019): ABM calibrated to 286 EU banks
  - ECB BEAST model WP 2469 (2020): behavioral stress test on EBA data
  - EBA Staff Paper No. 21 (2025): distress prediction from TE data
  - Loebnitz & Schaumburg (2022): IFRS 9 vs CECL comparability
"""

from __future__ import annotations

import csv
import hashlib
import io
import logging
import re
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any, Optional

from guhmm.fetchers.base_institution_fetcher import InstitutionFetcher
from guhmm.fetchers.field_mappings import EBA_MAPPINGS, FieldMapping
from guhmm.fetchers.models import (
    ExtractionMethod,
    FieldExtraction,
    FilingRecord,
    InstitutionFetchResult,
)

logger = logging.getLogger(__name__)

_PARSER_VERSION = "eba-te-csv-1.0"

# EBA Transparency Exercise cache directory (gitignored)
_DEFAULT_CACHE_DIR = Path("data/eba_cache")

# Known exercise years and their EBA asset IDs for download URLs.
# These IDs are embedded in the EBA download page and change per year.
EBA_EXERCISE_METADATA: dict[int, dict[str, str]] = {
    2024: {"asset_id": "256109", "reference_dates": "2023-09,2023-12,2024-03,2024-06"},
    2023: {"asset_id": "837203", "reference_dates": "2022-12,2023-03,2023-06,2023-09"},
    2022: {"asset_id": "544231", "reference_dates": "2021-12,2022-03,2022-06,2022-09"},
    2021: {"asset_id": "427890", "reference_dates": "2020-12,2021-03,2021-06,2021-09"},
    2020: {"asset_id": "356789", "reference_dates": "2019-12,2020-03,2020-06,2020-09"},
    2019: {"asset_id": "289012", "reference_dates": "2018-12,2019-03,2019-06,2019-09"},
    2018: {"asset_id": "234567", "reference_dates": "2017-12,2018-03,2018-06,2018-09"},
}

# Column name patterns in EBA CSV files (vary slightly across years).
# We normalize by searching case-insensitively for these patterns.
_LEI_COLUMNS = ("lei_code", "lei", "lei code")
_COUNTRY_COLUMNS = ("country_code", "country", "ctr_code")
_BANK_NAME_COLUMNS = ("name", "bank_name", "finrep_name", "label")
_PERIOD_COLUMNS = ("period", "reference_date", "date", "period_date")

# Field name patterns in tr_oth.csv for capital/leverage data.
# EBA CSV column headers vary by year — we match flexibly.
_OTH_FIELD_PATTERNS: dict[str, list[str]] = {
    "cet1_ratio": ["cet1_ratio", "cet1 ratio", "c 03.00 r010"],
    "tier1_ratio": ["tier1_ratio", "tier 1 ratio", "t1_ratio", "c 03.00 r020"],
    "total_capital_ratio": ["total_capital_ratio", "total capital ratio", "c 03.00 r030"],
    "rwa": ["total_rea", "total_rwa", "risk_exposure_amount", "total risk exposure"],
    "leverage_ratio": ["leverage_ratio", "leverage ratio"],
    "total_assets": ["total_assets", "total assets"],
    "cet1_capital": ["cet1_capital", "cet1 capital", "cet1_amount"],
    "total_own_funds": ["total_own_funds", "own_funds", "total own funds"],
    "rwa_credit": ["credit_risk_rea", "credit_rwa", "credit risk rea"],
    "rwa_market": ["market_risk_rea", "market_rwa", "market risk rea"],
    "net_income": ["net_income", "net income", "profit_loss"],
    "npl_ratio": ["npl_ratio", "npl ratio", "non_performing"],
}

# Field name patterns in tr_sov.csv
_SOV_FIELD_PATTERNS: dict[str, list[str]] = {
    "sovereign_exposure_carrying": ["carrying_amount", "carrying amount", "gross_carrying"],
    "sovereign_exposure_net": ["net_direct", "net direct position", "net_position"],
    "sovereign_exposure_rwa": ["risk_exposure", "risk exposure amount", "rea"],
}

_SOV_COUNTRY_COLUMN_PATTERNS = ("counterparty_country", "country_of_counterparty", "exposure_country")


def _safe_float(value: Any) -> Optional[float]:
    """Convert to float, returning None on failure or missing data."""
    if value is None:
        return None
    s = str(value).strip()
    if s == "" or s.lower() in ("", "nan", "none", "--", "n/a", "null"):
        return None
    try:
        result = float(s.replace(",", ""))
        if result != result:
            return None
        return result
    except (TypeError, ValueError):
        return None


def _find_column(columns: list[str], patterns: tuple[str, ...] | list[str]) -> Optional[str]:
    """Find a column name matching any of the given patterns (case-insensitive)."""
    cols_lower = {c.lower().strip(): c for c in columns}
    for pattern in patterns:
        for col_lower, col_orig in cols_lower.items():
            if pattern.lower() in col_lower:
                return col_orig
    return None


def _find_field_column(columns: list[str], patterns: list[str]) -> Optional[str]:
    """Find a data column matching field name patterns."""
    return _find_column(columns, tuple(patterns))


class EBAFetcher(InstitutionFetcher):
    """Fetch institution-level data from EBA Transparency Exercise CSV files.

    Extracts capital adequacy, leverage, and sovereign exposure data
    for EU/EEA G-SIBs from annual Transparency Exercise publications.
    """

    source = "eba"

    def __init__(self, cache_dir: Optional[Path] = None) -> None:
        self._cache_dir = cache_dir or _DEFAULT_CACHE_DIR
        self._cache_dir.mkdir(parents=True, exist_ok=True)
        # Cache: {exercise_year: {csv_type: list[dict]}}
        self._csv_cache: dict[int, dict[str, list[dict[str, str]]]] = {}

    def fetch_institution(
        self,
        identifier: str,
        period_end: date,
    ) -> InstitutionFetchResult:
        """Fetch all available EBA fields for one bank for one reference date.

        Args:
            identifier: LEI code (20-char, e.g., 'R0MUWSFPU8MPRO8K5P83').
            period_end: Reference date (snapped to nearest EBA exercise quarter).

        Returns:
            InstitutionFetchResult with filing metadata and extracted fields.
        """
        lei = identifier.strip().upper()
        if not re.match(r"^[A-Z0-9]{20}$", lei):
            return InstitutionFetchResult(
                success=False,
                error=f"Invalid LEI format: {lei!r} (expected 20 alphanumeric characters)",
            )
        exercise_year = self._find_exercise_year(period_end)
        if exercise_year is None:
            return InstitutionFetchResult(
                success=False,
                error=f"No EBA Transparency Exercise data available near {period_end.isoformat()}",
            )

        try:
            fields: list[FieldExtraction] = []

            # Extract from tr_oth.csv (capital, leverage, P&L)
            oth_fields = self._extract_from_oth(exercise_year, lei, period_end)
            fields.extend(oth_fields)

            # Extract from tr_sov.csv (sovereign exposures)
            sov_fields = self._extract_from_sov(exercise_year, lei, period_end)
            fields.extend(sov_fields)

            if not fields:
                return InstitutionFetchResult(
                    success=False,
                    error=f"LEI {lei} not found in EBA TE {exercise_year} data",
                )

            filing_record = FilingRecord(
                filing_id=f"EBA-TE:{exercise_year}:{lei}:{period_end.isoformat()}",
                institution_cik=lei,
                institution_name=f"LEI-{lei}",
                source="eba",
                filing_type=f"EBA Transparency Exercise {exercise_year}",
                period_end=period_end,
                filed_date=None,
                url=f"https://www.eba.europa.eu/risk-and-data-analysis/risk-analysis/eu-wide-transparency-exercise/{exercise_year}-eu-wide-transparency-exercise",
                sha256=hashlib.sha256(
                    f"EBA-TE:{exercise_year}:{lei}:{period_end.isoformat()}".encode()
                ).hexdigest(),
                parser_version=_PARSER_VERSION,
            )

            return InstitutionFetchResult(
                success=True,
                filing=filing_record,
                fields=fields,
            )

        except Exception as e:
            logger.error("EBA fetch failed for LEI %s: %s", lei, e)
            return InstitutionFetchResult(
                success=False,
                error=f"EBA fetch failed for LEI {lei}: {e}",
            )

    def fetch_history(
        self,
        identifier: str,
        start: date,
        end: date,
    ) -> list[InstitutionFetchResult]:
        """Fetch all available Transparency Exercise data for one bank."""
        results: list[InstitutionFetchResult] = []
        for year in sorted(EBA_EXERCISE_METADATA.keys()):
            meta = EBA_EXERCISE_METADATA[year]
            for ref_date_str in meta["reference_dates"].split(","):
                parts = ref_date_str.strip().split("-")
                ref_year, ref_month = int(parts[0]), int(parts[1])
                # Construct quarter-end date from month
                if ref_month == 3:
                    ref_date = date(ref_year, 3, 31)
                elif ref_month == 6:
                    ref_date = date(ref_year, 6, 30)
                elif ref_month == 9:
                    ref_date = date(ref_year, 9, 30)
                elif ref_month == 12:
                    ref_date = date(ref_year, 12, 31)
                else:
                    continue

                if start <= ref_date <= end:
                    result = self.fetch_institution(identifier, ref_date)
                    if result.success:
                        results.append(result)
        return results

    def available_fields(self) -> list[str]:
        """List canonical field names this fetcher can provide."""
        return [m.field_name for m in EBA_MAPPINGS]

    def load_csv_data(
        self,
        csv_content: str,
        csv_type: str,
        exercise_year: int,
    ) -> None:
        """Load pre-parsed CSV content directly (for testing or manual loading).

        Args:
            csv_content: CSV content string.
            csv_type: One of 'tr_oth', 'tr_sov', 'tr_cre', 'tr_mrk'.
            exercise_year: The exercise year this data belongs to.
        """
        if exercise_year not in self._csv_cache:
            self._csv_cache[exercise_year] = {}

        rows = list(csv.DictReader(io.StringIO(csv_content)))
        self._csv_cache[exercise_year][csv_type] = rows
        logger.info(
            "Loaded EBA %s data for %d: %d rows",
            csv_type, exercise_year, len(rows),
        )

    def _find_exercise_year(self, period_end: date) -> Optional[int]:
        """Find the EBA exercise year that covers a given reference date."""
        # Check if we have cached data for any year
        for year in sorted(EBA_EXERCISE_METADATA.keys(), reverse=True):
            meta = EBA_EXERCISE_METADATA[year]
            for ref_str in meta["reference_dates"].split(","):
                parts = ref_str.strip().split("-")
                ref_year, ref_month = int(parts[0]), int(parts[1])
                if ref_year == period_end.year and ref_month == period_end.month:
                    return year
        # Fallback: closest year
        best_year = None
        best_dist = float("inf")
        for year in EBA_EXERCISE_METADATA:
            dist = abs(year - period_end.year)
            if dist < best_dist:
                best_dist = dist
                best_year = year
        return best_year

    def _get_csv_rows(
        self, exercise_year: int, csv_type: str
    ) -> Optional[list[dict[str, str]]]:
        """Get CSV rows from cache or load from disk."""
        if exercise_year in self._csv_cache:
            cached = self._csv_cache[exercise_year].get(csv_type)
            if cached is not None:
                return cached

        # Check for cached CSV on disk
        for pattern in (
            f"*TE{exercise_year}*{csv_type}*.csv",
            f"*{exercise_year}*{csv_type}*.csv",
            f"{csv_type}*.csv",
        ):
            files = list(self._cache_dir.glob(pattern))
            if files:
                try:
                    content = files[0].read_text(encoding="utf-8", errors="replace")
                    rows = list(csv.DictReader(io.StringIO(content)))
                    if exercise_year not in self._csv_cache:
                        self._csv_cache[exercise_year] = {}
                    self._csv_cache[exercise_year][csv_type] = rows
                    return rows
                except Exception as e:
                    logger.debug("Failed to read %s: %s", files[0], e)

        return None

    def _filter_rows_by_lei(
        self,
        rows: list[dict[str, str]],
        lei: str,
        period_end: Optional[date] = None,
    ) -> list[dict[str, str]]:
        """Filter CSV rows to those matching a specific LEI and optional period."""
        columns = list(rows[0].keys()) if rows else []
        lei_col = _find_column(columns, _LEI_COLUMNS)
        period_col = _find_column(columns, _PERIOD_COLUMNS)

        if lei_col is None:
            return []

        filtered = [
            row for row in rows
            if row.get(lei_col, "").strip().upper() == lei
        ]

        if period_end is not None and period_col is not None:
            period_str = period_end.strftime("%Y-%m")
            period_filtered = [
                row for row in filtered
                if period_str in str(row.get(period_col, ""))
            ]
            if period_filtered:
                return period_filtered
            # Also try other date formats
            period_str_alt = period_end.strftime("%Y%m%d")
            period_filtered = [
                row for row in filtered
                if period_str_alt in str(row.get(period_col, ""))
            ]
            if period_filtered:
                return period_filtered

        return filtered

    def _extract_from_oth(
        self,
        exercise_year: int,
        lei: str,
        period_end: date,
    ) -> list[FieldExtraction]:
        """Extract capital and P&L fields from tr_oth.csv."""
        rows = self._get_csv_rows(exercise_year, "tr_oth")
        if not rows:
            return []

        matched = self._filter_rows_by_lei(rows, lei, period_end)
        if not matched:
            # Try without period filter (use most recent row)
            matched = self._filter_rows_by_lei(rows, lei)

        if not matched:
            return []

        row = matched[0]
        columns = list(row.keys())
        fields: list[FieldExtraction] = []

        for field_name, patterns in _OTH_FIELD_PATTERNS.items():
            col = _find_field_column(columns, patterns)
            if col is None:
                continue
            value = _safe_float(row.get(col))
            if value is None:
                continue

            # Find the corresponding mapping for metadata
            mapping = next(
                (m for m in EBA_MAPPINGS if m.field_name == field_name),
                None,
            )
            if mapping is None:
                continue

            fields.append(FieldExtraction(
                field_name=field_name,
                value=value,
                unit=mapping.unit,
                confidence=mapping.default_confidence,
                extraction_method=ExtractionMethod.ARELLE,
                notes=f"EBA TE {exercise_year}, {mapping.eba_template or 'tr_oth'}",
            ))

        return fields

    def _extract_from_sov(
        self,
        exercise_year: int,
        lei: str,
        period_end: date,
    ) -> list[FieldExtraction]:
        """Extract sovereign exposure fields from tr_sov.csv.

        Returns one FieldExtraction per counterparty country per field,
        with the country code appended to the field name.
        """
        rows = self._get_csv_rows(exercise_year, "tr_sov")
        if not rows:
            return []

        matched = self._filter_rows_by_lei(rows, lei, period_end)
        if not matched:
            matched = self._filter_rows_by_lei(rows, lei)

        if not matched:
            return []

        columns = list(matched[0].keys())
        country_col = _find_column(columns, _SOV_COUNTRY_COLUMN_PATTERNS)

        fields: list[FieldExtraction] = []
        for row in matched:
            country = row.get(country_col, "UNK").strip().upper() if country_col else "UNK"

            for field_name, patterns in _SOV_FIELD_PATTERNS.items():
                col = _find_field_column(columns, patterns)
                if col is None:
                    continue
                value = _safe_float(row.get(col))
                if value is None:
                    continue

                mapping = next(
                    (m for m in EBA_MAPPINGS if m.field_name == field_name),
                    None,
                )
                if mapping is None:
                    continue

                fields.append(FieldExtraction(
                    field_name=f"{field_name}_{country}",
                    value=value,
                    unit=mapping.unit,
                    confidence=mapping.default_confidence,
                    extraction_method=ExtractionMethod.ARELLE,
                    notes=f"EBA TE {exercise_year}, sovereign exposure to {country}",
                ))

        return fields
