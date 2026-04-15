"""FFIEC Call Report fetcher via CDR bulk CSV download — Sprint 51.

Extracts quarterly regulatory capital and balance sheet data for US banks
from FFIEC Call Reports (Form 031/041/051). Uses bulk TSV files from the
FFIEC Central Data Repository.

Key data: CET1 ratio, Tier 1 ratio, RWA, leverage ratio, sovereign holdings
— fields NOT available in standard US-GAAP XBRL (Sprint 50 gap).

MDRM codes: Micro Data Reference Manual (Federal Reserve).
  RCFD = consolidated (foreign + domestic offices)
  RCON = domestic offices only
  Capital ratios stored as DECIMAL FRACTIONS (0.125 = 12.5%).
  Dollar amounts in THOUSANDS.

References:
  - Kashyap & Stein (2000): Call Report extraction for monetary policy research
  - Den Haan (2006): Construction manual for aggregate bank data from Call Reports
  - FDIC Schedule RC-R Part I instructions (2024)
"""

from __future__ import annotations

import csv
import hashlib
import io
import logging
import re
import zipfile
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any, Optional

from guhmm.fetchers.base_institution_fetcher import InstitutionFetcher
from guhmm.fetchers.field_mappings import FFIEC_MAPPINGS, FieldMapping
from guhmm.fetchers.models import (
    ExtractionMethod,
    FieldExtraction,
    FilingRecord,
    InstitutionFetchResult,
)

logger = logging.getLogger(__name__)

_PARSER_VERSION = "ffiec-cdr-bulk-1.0"

# FFIEC bulk data cache directory (gitignored)
_DEFAULT_CACHE_DIR = Path("data/ffiec_cache")

# Mapping from MDRM prefix to whether values are in thousands of dollars
# Capital ratios (RCON7xxx) are decimal fractions, not dollar amounts.
_RATIO_MDRM_PREFIXES = {"RCON7", "RCFD7"}
_RATIO_MDRM_CODES = {"RCON7273", "RCON7274", "RCON7275", "RCON7204", "RCFD7204"}

# Safety limits for bulk data parsing
_MAX_ZIP_ENTRY_SIZE = 500 * 1024 * 1024  # 500 MB per file in ZIP
_MAX_ZIP_ENTRIES = 50  # FFIEC bulk ZIPs have ~7-10 schedule files


def _is_ratio_field(mdrm_code: str) -> bool:
    """Check if an MDRM code represents a ratio (not a dollar amount)."""
    return mdrm_code in _RATIO_MDRM_CODES


def _thousands_to_millions(value: float) -> float:
    """Convert FFIEC dollar amounts from thousands to millions."""
    return value / 1_000.0


def _safe_float(value: Any) -> Optional[float]:
    """Convert a value to float, returning None on failure or missing data."""
    if value is None:
        return None
    s = str(value).strip()
    if s == "" or s.lower() in ("", "nan", "none", "--", "n/a"):
        return None
    try:
        result = float(s)
        if result != result:  # NaN check
            return None
        return result
    except (TypeError, ValueError):
        return None


def _quarter_end(year: int, quarter: int) -> date:
    """Return the quarter-end date for a given year and quarter (1-4)."""
    month_day = {1: (3, 31), 2: (6, 30), 3: (9, 30), 4: (12, 31)}
    m, d = month_day[quarter]
    return date(year, m, d)


def _date_to_quarter(d: date) -> tuple[int, int]:
    """Return (year, quarter) for a date, snapping to nearest quarter end."""
    if d.month <= 3:
        return (d.year, 1)
    if d.month <= 6:
        return (d.year, 2)
    if d.month <= 9:
        return (d.year, 3)
    return (d.year, 4)


def _quarter_label(period_end: date) -> str:
    """Format a period_end date as MMDDYYYY for FFIEC file naming."""
    return period_end.strftime("%m%d%Y")


class FFIECFetcher(InstitutionFetcher):
    """Fetch institution-level data from FFIEC CDR bulk Call Report downloads.

    Extracts regulatory capital, balance sheet, and securities data
    using standardized MDRM codes from quarterly Call Report TSV files.
    """

    source = "ffiec"

    def __init__(self, cache_dir: Optional[Path] = None) -> None:
        self._cache_dir = cache_dir or _DEFAULT_CACHE_DIR
        self._cache_dir.mkdir(parents=True, exist_ok=True)
        # Cache parsed data: {period_label: {schedule: {rssd_id: {mdrm: value}}}}
        self._parsed_cache: dict[str, dict[str, dict[str, dict[str, float]]]] = {}

    def fetch_institution(
        self,
        identifier: str,
        period_end: date,
    ) -> InstitutionFetchResult:
        """Fetch all available FFIEC fields for one bank for one quarter.

        Args:
            identifier: RSSD ID (e.g., '852218' for JPMorgan Chase Bank, N.A.).
            period_end: Reporting period end date (e.g., 2024-12-31).

        Returns:
            InstitutionFetchResult with filing metadata and extracted fields.
        """
        rssd_id = str(identifier).strip()
        if not re.match(r"^\d{1,10}$", rssd_id):
            return InstitutionFetchResult(
                success=False,
                error=f"Invalid RSSD ID format: {rssd_id!r} (expected 1-10 digit number)",
            )
        year, quarter = _date_to_quarter(period_end)
        period = _quarter_end(year, quarter)

        try:
            # Load bulk data for this quarter (from cache or downloaded file)
            all_data = self._load_quarter_data(period)
            if all_data is None:
                return InstitutionFetchResult(
                    success=False,
                    error=f"No FFIEC bulk data available for {period.isoformat()}. "
                          f"Download from https://cdr.ffiec.gov/public/PWS/DownloadBulkData.aspx "
                          f"and place in {self._cache_dir}/",
                )

            # Extract fields for this RSSD ID
            fields: list[FieldExtraction] = []
            for mapping in FFIEC_MAPPINGS:
                extraction = self._extract_field(all_data, rssd_id, mapping)
                if extraction is not None:
                    fields.append(extraction)

            if not fields:
                return InstitutionFetchResult(
                    success=False,
                    error=f"RSSD {rssd_id} not found in FFIEC data for {period.isoformat()}",
                )

            filing_record = FilingRecord(
                filing_id=f"FFIEC:{rssd_id}:{period.isoformat()}",
                institution_cik=rssd_id,
                institution_name=f"RSSD-{rssd_id}",
                source="ffiec",
                filing_type="Call Report (031)",
                period_end=period,
                filed_date=None,
                url=f"https://cdr.ffiec.gov/public/ManageFacsimiles.aspx?selectedID={rssd_id}",
                sha256=hashlib.sha256(
                    f"FFIEC:{rssd_id}:{period.isoformat()}".encode()
                ).hexdigest(),
                parser_version=_PARSER_VERSION,
            )

            return InstitutionFetchResult(
                success=True,
                filing=filing_record,
                fields=fields,
            )

        except Exception as e:
            logger.error("FFIEC fetch failed for RSSD %s: %s", rssd_id, e)
            return InstitutionFetchResult(
                success=False,
                error=f"FFIEC fetch failed for RSSD {rssd_id}: {e}",
            )

    def fetch_history(
        self,
        identifier: str,
        start: date,
        end: date,
    ) -> list[InstitutionFetchResult]:
        """Fetch all available Call Reports for one bank between dates."""
        results: list[InstitutionFetchResult] = []
        y_start, q_start = _date_to_quarter(start)
        y_end, q_end = _date_to_quarter(end)

        year, quarter = y_start, q_start
        while (year, quarter) <= (y_end, q_end):
            period = _quarter_end(year, quarter)
            if start <= period <= end:
                result = self.fetch_institution(identifier, period)
                if result.success:
                    results.append(result)
            quarter += 1
            if quarter > 4:
                quarter = 1
                year += 1

        return results

    def available_fields(self) -> list[str]:
        """List canonical field names this fetcher can provide."""
        return [m.field_name for m in FFIEC_MAPPINGS]

    def load_bulk_zip(self, zip_path: Path, period_end: date) -> None:
        """Load and cache data from a pre-downloaded FFIEC bulk ZIP file.

        Args:
            zip_path: Path to downloaded FFIEC bulk ZIP.
            period_end: The quarter this ZIP covers.
        """
        label = _quarter_label(period_end)
        data = self._parse_bulk_zip(zip_path)
        if data:
            self._parsed_cache[label] = data
            logger.info(
                "Loaded FFIEC bulk data for %s: %d schedules",
                period_end.isoformat(),
                len(data),
            )

    def load_tsv_data(
        self,
        tsv_content: str,
        schedule_name: str,
        period_end: date,
    ) -> None:
        """Load pre-parsed TSV content directly (for testing or manual loading).

        Args:
            tsv_content: Tab-separated content with MDRM header row.
            schedule_name: Schedule identifier (e.g., 'RC', 'RC-R').
            period_end: The quarter this data covers.
        """
        label = _quarter_label(period_end)
        if label not in self._parsed_cache:
            self._parsed_cache[label] = {}

        parsed = self._parse_tsv(tsv_content)
        if parsed:
            self._parsed_cache[label][schedule_name] = parsed

    def _load_quarter_data(
        self, period_end: date
    ) -> Optional[dict[str, dict[str, dict[str, float]]]]:
        """Load data for a quarter from cache or disk.

        Returns:
            Dict of {schedule: {rssd_id: {mdrm: value}}} or None.
        """
        label = _quarter_label(period_end)

        # Check in-memory cache first
        if label in self._parsed_cache:
            return self._parsed_cache[label]

        # Check for cached ZIP on disk
        for pattern in (f"*{label}*.zip", f"*{period_end.isoformat()}*.zip"):
            zips = list(self._cache_dir.glob(pattern))
            if zips:
                data = self._parse_bulk_zip(zips[0])
                if data:
                    self._parsed_cache[label] = data
                    return data

        return None

    def _parse_bulk_zip(
        self, zip_path: Path
    ) -> dict[str, dict[str, dict[str, float]]]:
        """Parse an FFIEC bulk download ZIP into structured data.

        Returns:
            Dict of {schedule_name: {rssd_id: {mdrm_code: value}}}.
        """
        result: dict[str, dict[str, dict[str, float]]] = {}
        try:
            with zipfile.ZipFile(zip_path, "r") as zf:
                entries = zf.namelist()
                if len(entries) > _MAX_ZIP_ENTRIES:
                    logger.error(
                        "ZIP %s has %d entries (max %d) — possible zip bomb",
                        zip_path, len(entries), _MAX_ZIP_ENTRIES,
                    )
                    return result
                for name in entries:
                    name_lower = name.lower()
                    if not name_lower.endswith(".txt") and not name_lower.endswith(".csv"):
                        continue
                    schedule = self._detect_schedule(name)
                    if schedule is None:
                        continue
                    info = zf.getinfo(name)
                    if info.file_size > _MAX_ZIP_ENTRY_SIZE:
                        logger.warning(
                            "Skipping %s in ZIP (%.1f MB > %.1f MB limit)",
                            name, info.file_size / 1e6, _MAX_ZIP_ENTRY_SIZE / 1e6,
                        )
                        continue
                    content = zf.read(name).decode("utf-8", errors="replace")
                    parsed = self._parse_tsv(content)
                    if parsed:
                        result[schedule] = parsed
        except (zipfile.BadZipFile, OSError) as e:
            logger.error("Failed to parse FFIEC ZIP %s: %s", zip_path, e)
        return result

    def _detect_schedule(self, filename: str) -> Optional[str]:
        """Detect which Call Report schedule a TSV filename represents."""
        name_upper = filename.upper()
        # Order matters: check specific schedules before generic 'RC'
        schedule_patterns = [
            ("RC-R", ["RC-R", "RCR", "SCHEDULE RC-R"]),
            ("RC-B", ["RC-B", "RCB", "SCHEDULE RC-B"]),
            ("RC-C", ["RC-C", "RCC", "SCHEDULE RC-C"]),
            ("RC-E", ["RC-E", "RCE", "SCHEDULE RC-E"]),
            ("RC-L", ["RC-L", "RCL", "SCHEDULE RC-L"]),
            ("RI", [" RI ", "_RI_", "SCHEDULE RI"]),
            ("RC", [" RC ", "_RC_", "SCHEDULE RC "]),
        ]
        for schedule, patterns in schedule_patterns:
            if any(p in name_upper for p in patterns):
                return schedule
        return None

    def _parse_tsv(self, content: str) -> dict[str, dict[str, float]]:
        """Parse a TSV file into {rssd_id: {mdrm_code: value}}.

        First column is IDRSSD. Remaining columns are MDRM-coded headers.
        """
        result: dict[str, dict[str, float]] = {}
        reader = csv.DictReader(io.StringIO(content), delimiter="\t")
        if reader.fieldnames is None:
            return result

        # Find the RSSD ID column (case-insensitive)
        id_col = None
        for col in reader.fieldnames:
            if col.upper().strip() in ("IDRSSD", "ID_RSSD", "RSSD_ID", "RSSDID"):
                id_col = col
                break

        if id_col is None:
            logger.debug("No IDRSSD column found in TSV")
            return result

        for row in reader:
            rssd = str(row.get(id_col, "")).strip()
            if not rssd:
                continue
            fields: dict[str, float] = {}
            for col, val in row.items():
                if col == id_col:
                    continue
                mdrm = col.strip()
                num = _safe_float(val)
                if num is not None:
                    fields[mdrm] = num
            if fields:
                result[rssd] = fields

        return result

    def _extract_field(
        self,
        all_data: dict[str, dict[str, dict[str, float]]],
        rssd_id: str,
        mapping: FieldMapping,
    ) -> Optional[FieldExtraction]:
        """Extract a single field for an institution from parsed bulk data."""
        if mapping.mdrm_code is None:
            return None

        # Search across all loaded schedules for this MDRM code
        for schedule_name, schedule_data in all_data.items():
            inst_data = schedule_data.get(rssd_id)
            if inst_data is None:
                continue
            raw_value = inst_data.get(mapping.mdrm_code)
            if raw_value is None:
                continue

            # Convert units
            if _is_ratio_field(mapping.mdrm_code):
                # Ratios stored as decimal fractions — pass through
                value = raw_value
            else:
                # Dollar amounts in thousands → convert to millions
                value = _thousands_to_millions(raw_value)

            return FieldExtraction(
                field_name=mapping.field_name,
                value=value,
                unit=mapping.unit,
                confidence=mapping.default_confidence,
                extraction_method=ExtractionMethod.FFIEC_BULK,
                ffiec_mdrm=mapping.mdrm_code,
                notes=f"Schedule {mapping.ffiec_schedule}" if mapping.ffiec_schedule else None,
            )

        return None
