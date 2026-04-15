"""Cross-source validation for institution data — Sprint 51.

Compares overlapping fields between EDGAR XBRL and FFIEC Call Report
extractions for the same institution and period. Detects discrepancies
that indicate extraction errors or accounting differences.

References:
  - Debreceny et al. (2010): XBRL data quality baseline
  - Den Haan (2006): Call Report data construction challenges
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
    edgar_value: Optional[float] = None
    ffiec_value: Optional[float] = None
    discrepancy_pct: Optional[float] = None
    within_tolerance: Optional[bool] = None
    tolerance_pct: float = _DEFAULT_TOLERANCE_PCT
    notes: str = ""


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
