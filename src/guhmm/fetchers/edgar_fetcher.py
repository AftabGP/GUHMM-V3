"""SEC EDGAR fetcher via edgartools — Sprint 50.

Extracts quarterly balance sheet and income statement data for 8 US G-SIBs
from 10-K/10-Q filings (2009-present). Uses edgartools (MIT, v5.29.0)
for pre-parsed XBRL financial data.

Two-tier extraction:
  Tier 1: Core financial statements via filing.xbrl().statements
  Tier 2: Granular XBRL facts via company.get_facts()

Regulatory capital fields (CET1, RWA, LCR) are NOT in standard US-GAAP XBRL.
Deferred to Sprint 51 (FFIEC Call Reports with standardized MDRM codes).

Rate limit: 10 req/sec (SEC requirement, handled by edgartools internally).
User-Agent: Required by SEC — set via edgar.set_identity().

References:
  - Debreceny et al. (2010): XBRL data quality baseline
  - Zhu & Wu (2014): ~21% custom extension tags
  - Bommarito et al. (2018): OpenEDGAR pipeline architecture
"""

from __future__ import annotations

import hashlib
import logging
import time
from datetime import UTC, date, datetime
from typing import Any, Optional

from guhmm.fetchers.base_institution_fetcher import InstitutionFetcher
from guhmm.fetchers.field_mappings import (
    ALL_MAPPINGS,
    TIER_1_MAPPINGS,
    TIER_2_MAPPINGS,
    FieldMapping,
)
from guhmm.fetchers.models import (
    ExtractionMethod,
    FieldExtraction,
    FilingRecord,
    InstitutionFetchResult,
    US_GSIBS,
)

logger = logging.getLogger(__name__)

# edgartools version used for parser_version tracking
_PARSER_VERSION = "edgartools-5.29.0"

# Minimum delay between SEC requests (seconds) as safety margin
# edgartools handles rate limiting internally, but we add a buffer
_REQUEST_DELAY = 0.15

# SEC requires User-Agent identity
_SEC_IDENTITY = "GUHMM/3.0 aftab@example.com"


def _init_edgar() -> None:
    """Initialize edgartools with SEC identity. Idempotent."""
    try:
        from edgar import set_identity
        set_identity(_SEC_IDENTITY)
    except ImportError:
        raise RuntimeError(
            "edgartools not installed. Run: pip install edgartools"
        )


def _hash_content(content: str) -> str:
    """Compute SHA-256 hex digest of string content."""
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def _safe_float(value: Any) -> Optional[float]:
    """Convert a value to float, returning None on failure."""
    if value is None:
        return None
    try:
        result = float(value)
        # Reject NaN and Inf
        if result != result or result == float("inf") or result == float("-inf"):
            return None
        return result
    except (TypeError, ValueError):
        return None


def _to_millions(value: float, unit_hint: str = "") -> float:
    """Convert raw XBRL values (typically in USD) to USD millions.

    SEC XBRL filings report in the unit specified by the filing.
    Most large bank 10-K/10-Q values are in USD (not thousands or millions).
    """
    unit_lower = unit_hint.lower() if unit_hint else ""
    if "thousand" in unit_lower:
        return value / 1_000.0
    if "million" in unit_lower:
        return value
    if "billion" in unit_lower:
        return value * 1_000.0
    # Default: assume raw USD, convert to millions
    return value / 1_000_000.0


class EDGARFetcher(InstitutionFetcher):
    """Fetch institution-level data from SEC EDGAR via edgartools.

    Extracts balance sheet and income statement fields from 10-K/10-Q
    filings using pre-parsed XBRL data.
    """

    source = "edgar"

    def __init__(self) -> None:
        _init_edgar()
        self._company_cache: dict[str, Any] = {}

    def _get_company(self, identifier: str) -> Any:
        """Get edgartools Company object by CIK or ticker. Cached."""
        if identifier not in self._company_cache:
            from edgar import Company
            # edgartools accepts CIK (int or str) or ticker
            self._company_cache[identifier] = Company(identifier)
        return self._company_cache[identifier]

    def _extract_tier1_from_xbrl(
        self,
        xbrl: Any,
        mapping: FieldMapping,
    ) -> Optional[FieldExtraction]:
        """Extract a Tier 1 field from XBRL statements (balance_sheet/income_statement).

        Args:
            xbrl: edgartools XBRL object from filing.xbrl()
            mapping: Field mapping with extraction_source and xbrl_concept

        Returns:
            FieldExtraction if successful, None otherwise.
        """
        try:
            statements = xbrl.statements if hasattr(xbrl, "statements") else None
            if statements is None:
                return None

            # Get the appropriate statement
            if mapping.extraction_source == "balance_sheet":
                stmt = (
                    statements.balance_sheet()
                    if hasattr(statements, "balance_sheet")
                    else None
                )
            elif mapping.extraction_source == "income_statement":
                stmt = (
                    statements.income_statement()
                    if hasattr(statements, "income_statement")
                    else None
                )
            else:
                return None

            if stmt is None:
                return None

            # Try to find the concept in the statement
            # edgartools statements provide a DataFrame or structured data
            concept_name = mapping.xbrl_concept.split(":")[-1]  # Strip namespace
            all_concepts = [concept_name] + [
                c.split(":")[-1] for c in mapping.alternative_concepts
            ]

            value = self._find_value_in_statement(stmt, all_concepts)
            if value is None:
                return None

            return FieldExtraction(
                field_name=mapping.field_name,
                value=_to_millions(value),
                unit=mapping.unit,
                confidence=mapping.default_confidence,
                extraction_method=ExtractionMethod.XBRL_FINANCIALS,
                xbrl_concept=mapping.xbrl_concept,
            )
        except Exception as e:
            logger.debug(
                "Tier 1 extraction failed for %s: %s", mapping.field_name, e
            )
            return None

    def _find_value_in_statement(
        self,
        statement: Any,
        concept_names: list[str],
    ) -> Optional[float]:
        """Search a financial statement for a value by concept name.

        Handles multiple edgartools statement formats:
        - DataFrame with 'concept' or 'label' column
        - Object with get_value() or similar method
        - Dict-like access
        """
        # Try DataFrame access
        if hasattr(statement, "columns") and hasattr(statement, "iterrows"):
            for concept in concept_names:
                concept_lower = concept.lower()
                for _, row in statement.iterrows():
                    label = str(row.get("concept", row.get("label", ""))).lower()
                    if concept_lower in label:
                        # Get the most recent value column
                        for col in reversed(list(statement.columns)):
                            if col not in ("concept", "label", "level", "abstract"):
                                val = _safe_float(row.get(col))
                                if val is not None:
                                    return val
            return None

        # Try dict-like access
        if hasattr(statement, "get"):
            for concept in concept_names:
                val = _safe_float(statement.get(concept))
                if val is not None:
                    return val
            return None

        return None

    def _extract_tier2_from_facts(
        self,
        company: Any,
        mapping: FieldMapping,
        period_end: date,
    ) -> Optional[FieldExtraction]:
        """Extract a Tier 2 field from XBRL facts (company.get_facts()).

        Args:
            company: edgartools Company object
            mapping: Field mapping with xbrl_concept
            period_end: Target reporting period end date

        Returns:
            FieldExtraction if successful, None otherwise.
        """
        try:
            facts = company.get_facts()
            all_concepts = [mapping.xbrl_concept] + list(mapping.alternative_concepts)

            for concept in all_concepts:
                try:
                    df = facts.to_pandas(concept)
                    if df is None or (hasattr(df, "empty") and df.empty):
                        continue

                    # Find value closest to period_end
                    value = self._find_closest_value(df, period_end)
                    if value is not None:
                        return FieldExtraction(
                            field_name=mapping.field_name,
                            value=_to_millions(value),
                            unit=mapping.unit,
                            confidence=mapping.default_confidence,
                            extraction_method=ExtractionMethod.XBRL_FACTS,
                            xbrl_concept=concept,
                        )
                except Exception:
                    continue

            return None
        except Exception as e:
            logger.debug(
                "Tier 2 extraction failed for %s: %s", mapping.field_name, e
            )
            return None

    def _find_closest_value(
        self,
        df: Any,
        period_end: date,
        tolerance_days: int = 45,
    ) -> Optional[float]:
        """Find the value in a facts DataFrame closest to the target date.

        Args:
            df: pandas DataFrame from facts.to_pandas()
            period_end: Target date
            tolerance_days: Maximum days from target to accept

        Returns:
            Float value if found within tolerance, None otherwise.
        """
        import pandas as pd

        target = pd.Timestamp(period_end)

        # Look for 'end' or 'end_date' column (period end dates)
        date_col = None
        for candidate in ("end", "end_date", "filed", "period"):
            if candidate in df.columns:
                date_col = candidate
                break

        if date_col is None:
            # Try index
            if hasattr(df.index, "dtype") and "datetime" in str(df.index.dtype):
                df = df.reset_index()
                date_col = df.columns[0]
            else:
                return None

        df[date_col] = pd.to_datetime(df[date_col], errors="coerce")
        df = df.dropna(subset=[date_col])

        if df.empty:
            return None

        # Find closest row
        df["_dist"] = (df[date_col] - target).abs()
        closest = df.loc[df["_dist"].idxmin()]

        if closest["_dist"].days > tolerance_days:
            return None

        # Get value column
        for col in ("val", "value", "amount"):
            if col in df.columns:
                return _safe_float(closest[col])

        return None

    def _extract_from_xbrl_facts_data(
        self,
        xbrl: Any,
        mapping: FieldMapping,
    ) -> Optional[FieldExtraction]:
        """Extract from xbrl.facts.data DataFrame as fallback."""
        try:
            if not hasattr(xbrl, "facts") or not hasattr(xbrl.facts, "data"):
                return None

            df = xbrl.facts.data
            if df is None or df.empty:
                return None

            all_concepts = [mapping.xbrl_concept] + list(mapping.alternative_concepts)

            for concept in all_concepts:
                concept_short = concept.split(":")[-1]
                # Filter by namespace and fact name
                mask = df["fact"].str.contains(concept_short, case=False, na=False)
                if "namespace" in df.columns:
                    mask = mask & (df["namespace"] == "us-gaap")

                matches = df[mask]
                if matches.empty:
                    continue

                # Take the last (most recent) value
                val = _safe_float(matches.iloc[-1].get("value", matches.iloc[-1].get("val")))
                if val is not None:
                    return FieldExtraction(
                        field_name=mapping.field_name,
                        value=_to_millions(val),
                        unit=mapping.unit,
                        confidence=mapping.default_confidence * 0.9,  # Slightly lower for fallback
                        extraction_method=ExtractionMethod.XBRL_FACTS,
                        xbrl_concept=concept,
                    )

            return None
        except Exception as e:
            logger.debug(
                "XBRL facts.data extraction failed for %s: %s",
                mapping.field_name, e,
            )
            return None

    def fetch_institution(
        self,
        identifier: str,
        period_end: date,
    ) -> InstitutionFetchResult:
        """Fetch all available fields for one US G-SIB for one quarter.

        Args:
            identifier: CIK number (e.g., '0000019617') or ticker (e.g., 'JPM').
            period_end: Reporting period end date (e.g., 2024-12-31).

        Returns:
            InstitutionFetchResult with filing metadata and extracted fields.
        """
        try:
            company = self._get_company(identifier)
            company_name = getattr(company, "name", identifier)

            # Get filings — try 10-K first for annual, 10-Q for quarterly
            filing = self._find_filing(company, period_end)
            if filing is None:
                return InstitutionFetchResult(
                    success=False,
                    error=f"No 10-K/10-Q filing found for {identifier} "
                          f"near {period_end.isoformat()}",
                )

            # Build content hash from filing representation
            filing_repr = (
                f"{getattr(filing, 'accession_no', 'unknown')}"
                f":{getattr(filing, 'form', 'unknown')}"
                f":{getattr(filing, 'filing_date', 'unknown')}"
            )
            sha256 = _hash_content(filing_repr)

            accession = getattr(filing, "accession_no", "unknown")
            form_type = getattr(filing, "form", "unknown")
            filing_date_raw = getattr(filing, "filing_date", None)
            period_raw = getattr(filing, "period_of_report", None)

            filing_date = (
                filing_date_raw.date()
                if hasattr(filing_date_raw, "date")
                else filing_date_raw
            )
            actual_period = (
                period_raw.date() if hasattr(period_raw, "date") else period_raw
            )

            filing_url = getattr(filing, "homepage_url", None) or getattr(
                filing, "url", None
            )

            filing_record = FilingRecord(
                filing_id=f"EDGAR:{accession}",
                institution_cik=identifier,
                institution_name=company_name,
                source="edgar",
                filing_type=str(form_type),
                period_end=actual_period or period_end,
                filed_date=filing_date,
                url=str(filing_url) if filing_url else None,
                sha256=sha256,
                parser_version=_PARSER_VERSION,
            )

            # Extract fields
            fields: list[FieldExtraction] = []

            # Get XBRL object for Tier 1 extraction
            xbrl = None
            try:
                xbrl = filing.xbrl()
            except Exception as e:
                logger.warning("Could not get XBRL for %s: %s", accession, e)

            # Tier 1: Core financial statement fields
            for mapping in TIER_1_MAPPINGS:
                extraction = None
                if xbrl is not None:
                    extraction = self._extract_tier1_from_xbrl(xbrl, mapping)
                if extraction is None and xbrl is not None:
                    # Fallback: try xbrl.facts.data
                    extraction = self._extract_from_xbrl_facts_data(xbrl, mapping)
                if extraction is not None:
                    fields.append(extraction)

            # Tier 2: Granular XBRL facts
            for mapping in TIER_2_MAPPINGS:
                extraction = None
                if xbrl is not None:
                    extraction = self._extract_from_xbrl_facts_data(xbrl, mapping)
                if extraction is None:
                    # Fallback: company-level facts
                    extraction = self._extract_tier2_from_facts(
                        company, mapping, period_end
                    )
                if extraction is not None:
                    fields.append(extraction)

            time.sleep(_REQUEST_DELAY)

            return InstitutionFetchResult(
                success=True,
                filing=filing_record,
                fields=fields,
            )

        except Exception as e:
            logger.error("EDGAR fetch failed for %s: %s", identifier, e)
            return InstitutionFetchResult(
                success=False,
                error=f"EDGAR fetch failed for {identifier}: {e}",
            )

    def _find_filing(self, company: Any, period_end: date) -> Any:
        """Find the most appropriate filing for a given period end date.

        Searches 10-K and 10-Q filings, returning the one whose
        period_of_report is closest to the target date.
        """
        try:
            # Try both form types
            for form in ("10-K", "10-Q"):
                try:
                    filings = company.get_filings(form=form)
                    if filings is None:
                        continue

                    # Iterate to find closest match
                    best = None
                    best_dist = float("inf")

                    for filing in filings:
                        por = getattr(filing, "period_of_report", None)
                        if por is None:
                            continue
                        por_date = por.date() if hasattr(por, "date") else por
                        if isinstance(por_date, str):
                            from datetime import date as dt_date
                            por_date = dt_date.fromisoformat(por_date)

                        dist = abs((por_date - period_end).days)
                        if dist < best_dist:
                            best_dist = dist
                            best = filing

                        # Stop searching if we've gone past the target
                        if por_date < period_end and dist > 180:
                            break

                    # Accept if within 45 days of target
                    if best is not None and best_dist <= 45:
                        return best

                except Exception as e:
                    logger.debug("Could not get %s filings: %s", form, e)
                    continue

            return None
        except Exception as e:
            logger.debug("Filing search failed: %s", e)
            return None

    def fetch_history(
        self,
        identifier: str,
        start: date,
        end: date,
    ) -> list[InstitutionFetchResult]:
        """Fetch all available filings for one institution between dates.

        Iterates through quarterly periods from start to end,
        fetching the closest 10-K/10-Q for each quarter.

        Args:
            identifier: CIK number or ticker symbol.
            start: Start date (inclusive).
            end: End date (inclusive).

        Returns:
            List of InstitutionFetchResult, one per filing period found.
        """
        results: list[InstitutionFetchResult] = []
        seen_accessions: set[str] = set()

        # Generate quarterly period-end dates
        periods = _quarterly_dates(start, end)
        logger.info(
            "Fetching EDGAR history for %s: %d quarters (%s to %s)",
            identifier,
            len(periods),
            start.isoformat(),
            end.isoformat(),
        )

        for i, period in enumerate(periods):
            result = self.fetch_institution(identifier, period)
            if result.success and result.filing is not None:
                # Deduplicate: same filing covers both Q4 (10-K) and Q4 (10-Q)
                if result.filing.filing_id not in seen_accessions:
                    seen_accessions.add(result.filing.filing_id)
                    results.append(result)
                    logger.info(
                        "  [%d/%d] %s %s: %d fields extracted",
                        i + 1,
                        len(periods),
                        result.filing.filing_type,
                        result.filing.period_end.isoformat(),
                        result.field_count,
                    )
            else:
                logger.debug(
                    "  [%d/%d] %s: no filing found",
                    i + 1,
                    len(periods),
                    period.isoformat(),
                )

        logger.info(
            "EDGAR history for %s: %d filings, %d total fields",
            identifier,
            len(results),
            sum(r.field_count for r in results),
        )
        return results

    def available_fields(self) -> list[str]:
        """List canonical field names this fetcher can provide."""
        return [m.field_name for m in ALL_MAPPINGS]


def _quarterly_dates(start: date, end: date) -> list[date]:
    """Generate quarter-end dates between start and end (inclusive).

    Quarter ends: March 31, June 30, September 30, December 31.
    """
    quarter_ends = {3: 31, 6: 30, 9: 30, 12: 31}
    dates: list[date] = []

    year = start.year
    while year <= end.year + 1:
        for month, day in quarter_ends.items():
            d = date(year, month, day)
            if start <= d <= end:
                dates.append(d)
        year += 1

    return sorted(dates)
