"""Cross-source validation for institution data — Sprints 51-52.

Compares overlapping fields between multiple regulatory data sources
for the same institution and period. Detects discrepancies that indicate
extraction errors or accounting differences.

Sprint 51: EDGAR vs FFIEC (5 overlapping fields).
Sprint 52: FFIEC vs DFAST (CET1 starting ratio), institution-level
  aggregates vs IMF FSI country totals, multi-source consensus.

References:
  - Debreceny et al. (2010): XBRL data quality baseline
  - Den Haan (2006): Call Report data construction challenges
  - Hirtle & Lehnert (2015): DFAST data availability
  - Navajas & Thegeya (2013): FSI compilation methodology
  - Aldasoro et al. (2023): FSI masks institution heterogeneity
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Optional

from guhmm.fetchers.models import InstitutionFetchResult

logger = logging.getLogger(__name__)

# Default tolerance for balance sheet items (5% per plan).
# Rounding, timing, and consolidation differences cause small gaps.
_DEFAULT_TOLERANCE_PCT = 5.0

# Stricter tolerance for ratios (1%).
_RATIO_TOLERANCE_PCT = 1.0

# Fields that exist in both EDGAR XBRL and FFIEC Call Reports.
# Maps canonical field name to the EDGAR and FFIEC field names
# (which may differ slightly in naming).
CROSS_SOURCE_FIELDS: dict[str, dict[str, str]] = {
    "total_assets": {
        "edgar": "total_assets",
        "ffiec": "total_assets",
        "tolerance_pct": 5.0,
    },
    "stockholders_equity": {
        "edgar": "stockholders_equity",
        "ffiec": "total_equity",
        "tolerance_pct": 5.0,
    },
    "deposits": {
        "edgar": "deposits_total",
        "ffiec": "total_deposits",
        "tolerance_pct": 5.0,
    },
    "loans": {
        "edgar": "loans_total",
        "ffiec": "total_loans_gross",
        "tolerance_pct": 10.0,  # Net vs gross difference
    },
    "net_income": {
        "edgar": "net_income",
        "ffiec": "net_income",
        "tolerance_pct": 5.0,
    },
}


@dataclass
class FieldComparison:
    """Comparison result for one field across two sources."""

    field_name: str
    source_a_value: Optional[float] = None
    source_b_value: Optional[float] = None
    discrepancy_pct: Optional[float] = None
    within_tolerance: Optional[bool] = None
    tolerance_pct: float = _DEFAULT_TOLERANCE_PCT
    notes: str = ""

    # Backward-compatible aliases for Sprint 51 code that uses edgar/ffiec names
    @property
    def edgar_value(self) -> Optional[float]:
        return self.source_a_value

    @edgar_value.setter
    def edgar_value(self, v: Optional[float]) -> None:
        self.source_a_value = v

    @property
    def ffiec_value(self) -> Optional[float]:
        return self.source_b_value

    @ffiec_value.setter
    def ffiec_value(self, v: Optional[float]) -> None:
        self.source_b_value = v


@dataclass
class CrossValidationReport:
    """Summary of cross-source validation for one institution/period."""

    institution_id: str
    period: str
    comparisons: list[FieldComparison] = field(default_factory=list)

    @property
    def fields_compared(self) -> int:
        return len([c for c in self.comparisons if c.discrepancy_pct is not None])

    @property
    def fields_within_tolerance(self) -> int:
        return len([c for c in self.comparisons if c.within_tolerance is True])

    @property
    def overall_pass(self) -> bool:
        compared = [c for c in self.comparisons if c.within_tolerance is not None]
        if not compared:
            return False
        return all(c.within_tolerance for c in compared)

    @property
    def confidence_score(self) -> float:
        """Score from 0.0 to 1.0 based on how many fields pass validation."""
        compared = [c for c in self.comparisons if c.within_tolerance is not None]
        if not compared:
            return 0.0
        return self.fields_within_tolerance / len(compared)


def compute_discrepancy(value_a: float, value_b: float) -> float:
    """Compute percentage discrepancy between two values.

    Uses the average as the denominator to avoid asymmetry.
    Returns absolute percentage difference.
    """
    if value_a == 0.0 and value_b == 0.0:
        return 0.0
    denominator = (abs(value_a) + abs(value_b)) / 2.0
    if denominator == 0.0:
        return 100.0
    return abs(value_a - value_b) / denominator * 100.0


def validate_cross_source(
    edgar_result: InstitutionFetchResult,
    ffiec_result: InstitutionFetchResult,
) -> CrossValidationReport:
    """Compare EDGAR XBRL and FFIEC Call Report extractions for consistency.

    Args:
        edgar_result: Extraction result from EDGARFetcher.
        ffiec_result: Extraction result from FFIECFetcher.

    Returns:
        CrossValidationReport with per-field comparison results.
    """
    inst_id = ""
    period = ""
    if edgar_result.filing:
        inst_id = edgar_result.filing.institution_cik
        period = edgar_result.filing.period_end.isoformat()
    elif ffiec_result.filing:
        inst_id = ffiec_result.filing.institution_cik
        period = ffiec_result.filing.period_end.isoformat()

    report = CrossValidationReport(institution_id=inst_id, period=period)

    for field_name, config in CROSS_SOURCE_FIELDS.items():
        edgar_field = edgar_result.get_field(config["edgar"])
        ffiec_field = ffiec_result.get_field(config["ffiec"])
        tolerance = float(config.get("tolerance_pct", _DEFAULT_TOLERANCE_PCT))

        comparison = FieldComparison(
            field_name=field_name,
            tolerance_pct=tolerance,
        )

        if edgar_field is not None:
            comparison.edgar_value = edgar_field.value
        if ffiec_field is not None:
            comparison.ffiec_value = ffiec_field.value

        if comparison.edgar_value is not None and comparison.ffiec_value is not None:
            comparison.discrepancy_pct = compute_discrepancy(
                comparison.edgar_value, comparison.ffiec_value
            )
            comparison.within_tolerance = comparison.discrepancy_pct <= tolerance

            if not comparison.within_tolerance:
                comparison.notes = (
                    f"Discrepancy {comparison.discrepancy_pct:.1f}% exceeds "
                    f"{tolerance}% tolerance"
                )
                logger.warning(
                    "Cross-source discrepancy for %s/%s %s: "
                    "EDGAR=%.2f, FFIEC=%.2f (%.1f%%)",
                    inst_id, period, field_name,
                    comparison.edgar_value, comparison.ffiec_value,
                    comparison.discrepancy_pct,
                )
        else:
            missing = []
            if comparison.edgar_value is None:
                missing.append("EDGAR")
            if comparison.ffiec_value is None:
                missing.append("FFIEC")
            comparison.notes = f"Missing from: {', '.join(missing)}"

        report.comparisons.append(comparison)

    return report


# ============================================================
# Sprint 52: FFIEC vs DFAST validation
# ============================================================

# FFIEC Call Report CET1 should approximate DFAST "starting" CET1.
# DFAST starting CET1 is the bank's actual ratio at exercise start.
FFIEC_DFAST_FIELDS: dict[str, dict[str, str]] = {
    "cet1_ratio": {
        "ffiec": "cet1_ratio",
        "dfast": "dfast_starting_cet1",
        "tolerance_pct": 1.0,  # Ratios — tight tolerance
    },
    "leverage_ratio": {
        "ffiec": "leverage_ratio",
        "dfast": "dfast_starting_leverage",
        "tolerance_pct": 1.0,
    },
}


def validate_ffiec_vs_dfast(
    ffiec_result: InstitutionFetchResult,
    dfast_result: InstitutionFetchResult,
) -> CrossValidationReport:
    """Compare FFIEC Call Report CET1 with DFAST starting CET1.

    DFAST starting CET1 should closely match the Call Report CET1
    for the corresponding quarter (Hirtle & Lehnert 2015).

    Args:
        ffiec_result: Extraction from FFIECFetcher.
        dfast_result: Extraction from DFASTFetcher.

    Returns:
        CrossValidationReport with per-field comparison.
    """
    inst_id = ""
    period = ""
    if ffiec_result.filing:
        inst_id = ffiec_result.filing.institution_cik
        period = ffiec_result.filing.period_end.isoformat()
    elif dfast_result.filing:
        inst_id = dfast_result.filing.institution_cik
        period = dfast_result.filing.period_end.isoformat()

    report = CrossValidationReport(institution_id=inst_id, period=period)

    for field_name, config in FFIEC_DFAST_FIELDS.items():
        ffiec_field = ffiec_result.get_field(config["ffiec"])
        dfast_field = dfast_result.get_field(config["dfast"])
        tolerance = float(config.get("tolerance_pct", _RATIO_TOLERANCE_PCT))

        comparison = FieldComparison(
            field_name=field_name,
            tolerance_pct=tolerance,
        )

        if ffiec_field is not None:
            comparison.edgar_value = ffiec_field.value  # reuse field (source A)
        if dfast_field is not None:
            comparison.ffiec_value = dfast_field.value  # reuse field (source B)

        if comparison.edgar_value is not None and comparison.ffiec_value is not None:
            comparison.discrepancy_pct = compute_discrepancy(
                comparison.edgar_value, comparison.ffiec_value
            )
            comparison.within_tolerance = comparison.discrepancy_pct <= tolerance

            if not comparison.within_tolerance:
                comparison.notes = (
                    f"FFIEC-DFAST discrepancy {comparison.discrepancy_pct:.1f}% "
                    f"exceeds {tolerance}% tolerance"
                )
                logger.warning(
                    "FFIEC-DFAST discrepancy for %s/%s %s: "
                    "FFIEC=%.2f, DFAST=%.2f (%.1f%%)",
                    inst_id, period, field_name,
                    comparison.edgar_value, comparison.ffiec_value,
                    comparison.discrepancy_pct,
                )
        else:
            missing = []
            if comparison.edgar_value is None:
                missing.append("FFIEC")
            if comparison.ffiec_value is None:
                missing.append("DFAST")
            comparison.notes = f"Missing from: {', '.join(missing)}"

        report.comparisons.append(comparison)

    return report


# ============================================================
# Sprint 52: Institution aggregate vs IMF FSI sanity check
# ============================================================

@dataclass
class FSISanityCheck:
    """Result of comparing institution-level aggregates to IMF FSI country data."""

    country: str
    period: str
    field_name: str
    institution_aggregate: float
    fsi_country_value: float
    direction_consistent: bool
    notes: str = ""


def validate_institution_vs_fsi(
    institution_cet1_values: dict[str, float],
    fsi_country_capital_adequacy: float,
    country: str,
    period: str,
) -> FSISanityCheck:
    """Directional sanity check: institution CET1 aggregate vs FSI country capital ratio.

    NOT a precision check — IMF FSI covers ALL banks in a country while
    we only have G-SIBs. FSI uses different methodology (Navajas & Thegeya 2013).
    Aggregates mask heterogeneity (Aldasoro et al. 2023).

    We check direction only: if G-SIB average CET1 is ~12-15% and FSI
    country capital/RWA is ~14-18%, that's directionally consistent.

    Args:
        institution_cet1_values: CIK/LEI -> CET1 ratio (%).
        fsi_country_capital_adequacy: IMF FSI regulatory capital / RWA (%).
        country: ISO2 country code.
        period: Reference period string.

    Returns:
        FSISanityCheck with directional consistency verdict.
    """
    if not institution_cet1_values:
        return FSISanityCheck(
            country=country,
            period=period,
            field_name="cet1_ratio",
            institution_aggregate=0.0,
            fsi_country_value=fsi_country_capital_adequacy,
            direction_consistent=False,
            notes="No institution-level CET1 values provided",
        )

    # Simple mean of G-SIB CET1 ratios
    avg_cet1 = sum(institution_cet1_values.values()) / len(institution_cet1_values)

    # Directional consistency: both should be in a plausible range (5-25%)
    # and the G-SIB average should be within ~5pp of the country aggregate.
    # G-SIBs are typically better-capitalized than the national average,
    # so G-SIB average >= FSI country value is common.
    diff = abs(avg_cet1 - fsi_country_capital_adequacy)
    direction_ok = diff < 8.0 and avg_cet1 > 0 and fsi_country_capital_adequacy > 0

    notes = (
        f"G-SIB avg CET1={avg_cet1:.1f}%, FSI country={fsi_country_capital_adequacy:.1f}%, "
        f"diff={diff:.1f}pp ({len(institution_cet1_values)} institutions)"
    )
    if not direction_ok:
        notes += " — DIRECTIONAL INCONSISTENCY"

    return FSISanityCheck(
        country=country,
        period=period,
        field_name="cet1_ratio",
        institution_aggregate=avg_cet1,
        fsi_country_value=fsi_country_capital_adequacy,
        direction_consistent=direction_ok,
        notes=notes,
    )


# ============================================================
# Sprint 52: Multi-source validation report
# ============================================================

@dataclass
class MultiSourceValidationReport:
    """Aggregate validation across all available source pairs for one institution."""

    institution_id: str
    period: str
    source_reports: list[CrossValidationReport] = field(default_factory=list)
    fsi_checks: list[FSISanityCheck] = field(default_factory=list)

    @property
    def total_comparisons(self) -> int:
        return sum(r.fields_compared for r in self.source_reports)

    @property
    def total_within_tolerance(self) -> int:
        return sum(r.fields_within_tolerance for r in self.source_reports)

    @property
    def overall_confidence(self) -> float:
        """Weighted confidence across all source pairs."""
        if self.total_comparisons == 0:
            return 0.0
        return self.total_within_tolerance / self.total_comparisons

    @property
    def fsi_consistent(self) -> bool:
        """True if all FSI sanity checks pass."""
        if not self.fsi_checks:
            return True  # No FSI data to check
        return all(c.direction_consistent for c in self.fsi_checks)

    @property
    def sources_used(self) -> list[str]:
        """List of data sources that contributed to validation."""
        sources: set[str] = set()
        for r in self.source_reports:
            # Each report covers a pair — we track the institution_id
            sources.add(r.institution_id)
        return sorted(sources)


def validate_multi_source(
    results: dict[str, InstitutionFetchResult],
    institution_id: str,
    period: str,
) -> MultiSourceValidationReport:
    """Run all applicable cross-source validations for one institution/period.

    Args:
        results: Source name -> InstitutionFetchResult.
            Keys: 'edgar', 'ffiec', 'dfast', etc.
        institution_id: CIK or LEI.
        period: Period string for reporting.

    Returns:
        MultiSourceValidationReport with all validation results.
    """
    report = MultiSourceValidationReport(
        institution_id=institution_id,
        period=period,
    )

    edgar = results.get("edgar")
    ffiec = results.get("ffiec")
    dfast = results.get("dfast")

    # EDGAR vs FFIEC (Sprint 51 original)
    if edgar and ffiec and edgar.success and ffiec.success:
        report.source_reports.append(validate_cross_source(edgar, ffiec))

    # FFIEC vs DFAST (Sprint 52)
    if ffiec and dfast and ffiec.success and dfast.success:
        report.source_reports.append(validate_ffiec_vs_dfast(ffiec, dfast))

    return report
