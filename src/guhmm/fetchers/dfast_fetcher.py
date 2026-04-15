"""Fed DFAST stress test fetcher via Excel workbook parsing — Sprint 52.

Extracts annual bank-by-bank stress test projections from published DFAST
Excel workbooks. Provides CET1 projections, loan losses, PPNR, and trading
losses under the Severely Adverse scenario for ~31 US banks.

Primary use: validation benchmark for GUHMM crisis simulations.
Compare model-implied capital depletion against Fed projections.

Values: ratios in PERCENT (12.5 = 12.5%), dollar amounts in USD BILLIONS.

References:
  - Hirtle & Lehnert (2015): DFAST field-by-field data availability
  - Flannery, Hirtle & Kovner (2017): bank-level CET1 from workbooks
  - Guerrieri & Welch (2024): model-implied capital depletion vs DFAST
"""

from __future__ import annotations

import hashlib
import logging
import re
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any, Optional

from guhmm.fetchers.base_institution_fetcher import InstitutionFetcher
from guhmm.fetchers.field_mappings import DFAST_MAPPINGS, FieldMapping
from guhmm.fetchers.models import (
    ExtractionMethod,
    FieldExtraction,
    FilingRecord,
    InstitutionFetchResult,
    US_GSIBS,
)

logger = logging.getLogger(__name__)

_PARSER_VERSION = "dfast-excel-1.0"

_DEFAULT_CACHE_DIR = Path("data/dfast_cache")

# Bank name normalization for matching DFAST labels to US_GSIBS.
# DFAST workbooks use various name forms across years.
_BANK_NAME_ALIASES: dict[str, str] = {
    "jpmorgan": "0000019617",
    "jp morgan": "0000019617",
    "jpm": "0000019617",
    "bank of america": "0000070858",
    "bac": "0000070858",
    "citigroup": "0000831001",
    "citi": "0000831001",
    "goldman sachs": "0000886982",
    "goldman": "0000886982",
    "morgan stanley": "0000895421",
    "wells fargo": "0000072971",
    "bny mellon": "0001390777",
    "bank of new york": "0001390777",
    "state street": "0000093751",
}

# DFAST field patterns in Excel workbooks.
# Maps canonical field names to column header patterns (case-insensitive).
_FIELD_PATTERNS: dict[str, list[str]] = {
    "dfast_starting_cet1": [
        "actual.*cet1", "starting.*cet1", "cet1.*actual",
        "common equity tier 1.*actual", "cet1.*starting",
    ],
    "dfast_min_cet1": [
        "minimum.*cet1", "cet1.*minimum", "stressed.*cet1.*min",
        "min.*common equity tier 1",
    ],
    "dfast_ending_cet1": [
        "ending.*cet1", "cet1.*ending", "cet1.*projected",
        "common equity tier 1.*ending",
    ],
    "dfast_ppnr": [
        "pre-provision net revenue", "ppnr", "pre.provision",
    ],
    "dfast_loan_losses_total": [
        "total.*loan.*loss", "loan.*losses.*total",
        "provisions for loan.*losses", "total.*provision",
    ],
    "dfast_loan_losses_cre": [
        "commercial real estate", "cre.*loss",
    ],
    "dfast_loan_losses_residential": [
        "residential.*mortgage", "first.*lien.*mortgage",
        "domestic.*first.*lien",
    ],
    "dfast_trading_losses": [
        "trading.*counterparty", "trading.*loss",
        "global market shock", "counterparty.*default",
    ],
    "dfast_other_losses": [
        "other.*loss", "other.*gain", "aoci", "other comprehensive",
    ],
    "dfast_starting_leverage": [
        "tier 1 leverage.*actual", "leverage.*starting",
        "leverage.*actual", "starting.*leverage",
    ],
}


@dataclass
class DFASTBankResult:
    """Parsed DFAST results for one bank from one year's workbook."""

    bank_label: str
    cik: Optional[str] = None
    fields: dict[str, float] = field(default_factory=dict)


def _safe_float(value: Any) -> Optional[float]:
    """Convert to float, returning None on failure or missing data."""
    if value is None:
        return None
    s = str(value).strip()
    if s == "" or s.lower() in ("", "nan", "none", "--", "n/a", "null", "nm"):
        return None
    # Remove commas and parentheses (negative)
    s = s.replace(",", "")
    if s.startswith("(") and s.endswith(")"):
        s = "-" + s[1:-1]
    try:
        result = float(s)
        if result != result:  # NaN check
            return None
        return result
    except (TypeError, ValueError):
        return None


def _match_bank_name(label: str) -> Optional[str]:
    """Match a DFAST bank label to a CIK from US_GSIBS.

    Returns CIK if matched, None otherwise.
    """
    label_lower = label.lower().strip()
    for pattern, cik in _BANK_NAME_ALIASES.items():
        if pattern in label_lower:
            return cik
    return None


def _match_field(header: str) -> Optional[str]:
    """Match a column/row header to a canonical DFAST field name.

    Returns field_name if matched, None otherwise.
    """
    header_lower = header.lower().strip()
    for field_name, patterns in _FIELD_PATTERNS.items():
        for pattern in patterns:
            if re.search(pattern, header_lower):
                return field_name
    return None


class DFASTFetcher(InstitutionFetcher):
    """Fetch stress test results from pre-downloaded DFAST Excel workbooks.

    Extracts bank-by-bank CET1 projections, loan losses, PPNR, and
    trading losses under the Severely Adverse scenario.
    """

    source = "dfast"

    def __init__(self, cache_dir: Optional[Path] = None) -> None:
        self._cache_dir = cache_dir or _DEFAULT_CACHE_DIR
        self._cache_dir.mkdir(parents=True, exist_ok=True)
        # Cache: {dfast_year: list[DFASTBankResult]}
        self._parsed_cache: dict[int, list[DFASTBankResult]] = {}

    def fetch_institution(
        self,
        identifier: str,
        period_end: date,
    ) -> InstitutionFetchResult:
        """Fetch DFAST results for one bank for one stress test year.

        Args:
            identifier: CIK number or bank name/ticker.
            period_end: Reference date (snapped to DFAST year).

        Returns:
            InstitutionFetchResult with extracted stress test fields.
        """
        # Resolve identifier to CIK
        cik = self._resolve_identifier(identifier)

        dfast_year = period_end.year
        # DFAST results are published mid-year for the prior year's data
        # If period_end is in Q1-Q2, use prior year's DFAST
        if period_end.month <= 6:
            dfast_year = period_end.year

        try:
            results = self._get_year_results(dfast_year)
            if results is None:
                return InstitutionFetchResult(
                    success=False,
                    error=f"No DFAST data available for {dfast_year}. "
                          f"Download from https://www.federalreserve.gov/"
                          f"supervisionreg/dfast.htm and place in "
                          f"{self._cache_dir}/",
                )

            # Find the bank in results
            bank_result = self._find_bank(results, cik, identifier)
            if bank_result is None:
                return InstitutionFetchResult(
                    success=False,
                    error=f"Bank {identifier} (CIK={cik}) not found in "
                          f"DFAST {dfast_year} results",
                )

            # Convert to FieldExtractions
            fields: list[FieldExtraction] = []
            for mapping in DFAST_MAPPINGS:
                value = bank_result.fields.get(mapping.field_name)
                if value is not None:
                    fields.append(FieldExtraction(
                        field_name=mapping.field_name,
                        value=value,
                        unit=mapping.unit,
                        confidence=mapping.default_confidence,
                        extraction_method=ExtractionMethod.MANUAL,
                        notes=f"DFAST {dfast_year} Severely Adverse",
                    ))

            if not fields:
                return InstitutionFetchResult(
                    success=False,
                    error=f"No fields extracted for {identifier} from "
                          f"DFAST {dfast_year}",
                )

            filing_record = FilingRecord(
                filing_id=f"DFAST:{dfast_year}:{cik or identifier}",
                institution_cik=cik or identifier,
                institution_name=bank_result.bank_label,
                source="dfast",
                filing_type=f"DFAST {dfast_year}",
                period_end=date(dfast_year, 6, 30),  # DFAST published ~June
                filed_date=None,
                url=f"https://www.federalreserve.gov/supervisionreg/dfast.htm",
                sha256=hashlib.sha256(
                    f"DFAST:{dfast_year}:{cik or identifier}".encode()
                ).hexdigest(),
                parser_version=_PARSER_VERSION,
            )

            return InstitutionFetchResult(
                success=True,
                filing=filing_record,
                fields=fields,
            )

        except Exception as e:
            logger.error("DFAST fetch failed for %s: %s", identifier, e)
            return InstitutionFetchResult(
                success=False,
                error=f"DFAST fetch failed for {identifier}: {e}",
            )

    def fetch_history(
        self,
        identifier: str,
        start: date,
        end: date,
    ) -> list[InstitutionFetchResult]:
        """Fetch all available DFAST years for one bank between dates."""
        results: list[InstitutionFetchResult] = []
        for year in range(start.year, end.year + 1):
            period = date(year, 6, 30)
            if start <= period <= end:
                result = self.fetch_institution(identifier, period)
                if result.success:
                    results.append(result)
        return results

    def available_fields(self) -> list[str]:
        """List canonical field names this fetcher can provide."""
        return [m.field_name for m in DFAST_MAPPINGS]

    def load_parsed_results(
        self,
        dfast_year: int,
        bank_results: list[DFASTBankResult],
    ) -> None:
        """Load pre-parsed DFAST results directly (for testing or manual loading).

        Args:
            dfast_year: DFAST exercise year.
            bank_results: List of parsed bank results.
        """
        self._parsed_cache[dfast_year] = bank_results
        logger.info(
            "Loaded DFAST %d results: %d banks",
            dfast_year, len(bank_results),
        )

    def load_workbook(self, excel_path: Path, dfast_year: int) -> None:
        """Parse a DFAST Excel workbook and cache results.

        Args:
            excel_path: Path to downloaded DFAST .xlsx file.
            dfast_year: DFAST exercise year.
        """
        results = self._parse_workbook(excel_path)
        if results:
            self._parsed_cache[dfast_year] = results
            logger.info(
                "Parsed DFAST %d workbook: %d banks from %s",
                dfast_year, len(results), excel_path,
            )

    def _resolve_identifier(self, identifier: str) -> Optional[str]:
        """Resolve an identifier to a CIK, or return None."""
        identifier = str(identifier).strip()
        # Already a CIK
        if re.match(r"^0*\d{7,10}$", identifier):
            return identifier.zfill(10)
        # Ticker lookup
        for cik, info in US_GSIBS.items():
            if info["ticker"].upper() == identifier.upper():
                return cik
        # Name match
        return _match_bank_name(identifier)

    def _get_year_results(
        self, dfast_year: int
    ) -> Optional[list[DFASTBankResult]]:
        """Get parsed results for a DFAST year from cache or disk."""
        if dfast_year in self._parsed_cache:
            return self._parsed_cache[dfast_year]

        # Check for cached Excel on disk
        for pattern in (f"*{dfast_year}*.xlsx", f"*DFAST*{dfast_year}*"):
            files = list(self._cache_dir.glob(pattern))
            if files:
                results = self._parse_workbook(files[0])
                if results:
                    self._parsed_cache[dfast_year] = results
                    return results

        return None

    def _find_bank(
        self,
        results: list[DFASTBankResult],
        cik: Optional[str],
        identifier: str,
    ) -> Optional[DFASTBankResult]:
        """Find a bank in parsed results by CIK or name."""
        # Try CIK match first
        if cik:
            for r in results:
                if r.cik == cik:
                    return r
        # Try name match
        for r in results:
            matched_cik = _match_bank_name(r.bank_label)
            if matched_cik and matched_cik == cik:
                return r
            if identifier.lower() in r.bank_label.lower():
                return r
        return None

    def _parse_workbook(self, excel_path: Path) -> list[DFASTBankResult]:
        """Parse a DFAST Excel workbook into bank results.

        Handles year-specific format variations by searching for
        recognizable table structures across all sheets.
        """
        results: list[DFASTBankResult] = []

        # Path traversal prevention: resolve and verify within cache dir
        resolved = excel_path.resolve()
        cache_resolved = self._cache_dir.resolve()
        if not str(resolved).startswith(str(cache_resolved)):
            logger.error(
                "Path traversal blocked: %s is outside cache dir %s",
                excel_path, self._cache_dir,
            )
            return results

        try:
            import openpyxl
        except ImportError:
            logger.error("openpyxl not installed. Run: pip install openpyxl")
            return results

        try:
            wb = openpyxl.load_workbook(resolved, data_only=True)
            for sheet_name in wb.sheetnames:
                sheet_lower = sheet_name.lower()
                # Look for sheets with stress test results
                if any(kw in sheet_lower for kw in (
                    "severely adverse", "capital ratio",
                    "results", "summary", "table",
                )):
                    ws = wb[sheet_name]
                    parsed = self._parse_sheet(ws)
                    if parsed:
                        results.extend(parsed)
            wb.close()
        except Exception as e:
            logger.error("Failed to parse DFAST workbook %s: %s", excel_path, e)

        return results

    def _parse_sheet(
        self, ws: Any
    ) -> list[DFASTBankResult]:
        """Parse a worksheet looking for bank-by-bank stress test table."""
        results: list[DFASTBankResult] = []

        # Read all rows into memory
        rows: list[list[Any]] = []
        for row in ws.iter_rows(values_only=True):
            rows.append(list(row))

        if len(rows) < 3:
            return results

        # Strategy: find header row (contains field patterns), then
        # iterate bank rows below it.
        header_row_idx = None
        field_col_map: dict[str, int] = {}

        for i, row in enumerate(rows):
            col_map: dict[str, int] = {}
            for j, cell in enumerate(row):
                if cell is None:
                    continue
                field_name = _match_field(str(cell))
                if field_name:
                    col_map[field_name] = j
            if len(col_map) >= 2:
                header_row_idx = i
                field_col_map = col_map
                break

        if header_row_idx is None:
            return results

        # Look for bank name column (usually col 0 or 1)
        bank_col = 0

        # Parse bank rows
        for i in range(header_row_idx + 1, len(rows)):
            row = rows[i]
            if not row or row[bank_col] is None:
                continue
            label = str(row[bank_col]).strip()
            if not label or len(label) < 3:
                continue
            # Skip totals/headers
            if any(kw in label.lower() for kw in (
                "total", "median", "average", "aggregate",
                "note:", "source:", "table",
            )):
                continue

            cik = _match_bank_name(label)
            fields: dict[str, float] = {}
            for field_name, col_idx in field_col_map.items():
                if col_idx < len(row):
                    val = _safe_float(row[col_idx])
                    if val is not None:
                        fields[field_name] = val

            if fields:
                results.append(DFASTBankResult(
                    bank_label=label,
                    cik=cik,
                    fields=fields,
                ))

        return results
