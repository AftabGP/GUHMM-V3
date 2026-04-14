"""Deterministic threshold-based regime classifier — Sprint 30.

Classifies each country-quarter into one of 27 regime states based on:
- Real GDP growth: contraction / low_growth / high_growth
- CPI inflation: deflation / low_inflation / high_inflation
- Credit-to-GDP gap: deleveraging / moderate_credit / credit_boom

Deterministic thresholds (auditable for publication, no ML black box):
- GDP: < 0% = contraction, 0-2% = low_growth, > 2% = high_growth
- CPI: < 1% = deflation, 1-3% = low_inflation, > 3% = high_inflation
- Credit gap: < 0% = deleveraging, 0-5% = moderate_credit, > 5% = credit_boom

These thresholds are standard in central bank and BIS literature:
- BIS credit gap > 2pp triggers countercyclical capital buffer (Basel III)
- ECB inflation target band 0-2% (Draghi era) / ~2% symmetric (Lagarde era)
- NBER recession: negative GDP growth for 2+ quarters

Feeds calibration parameter selection — different regimes use different
behavioral parameters in the GUHMM simulation engine.
"""

from dataclasses import dataclass
from datetime import date
from enum import Enum


class GDPRegime(str, Enum):
    CONTRACTION = "contraction"
    LOW_GROWTH = "low_growth"
    HIGH_GROWTH = "high_growth"


class InflationRegime(str, Enum):
    DEFLATION = "deflation"
    LOW_INFLATION = "low_inflation"
    HIGH_INFLATION = "high_inflation"


class CreditRegime(str, Enum):
    DELEVERAGING = "deleveraging"
    MODERATE_CREDIT = "moderate_credit"
    CREDIT_BOOM = "credit_boom"


@dataclass(frozen=True)
class RegimeThresholds:
    """Configurable thresholds for regime classification."""

    gdp_contraction: float = 0.0      # below this = contraction
    gdp_high_growth: float = 2.0      # above this = high growth
    cpi_deflation: float = 1.0        # below this = deflation
    cpi_high_inflation: float = 3.0   # above this = high inflation
    credit_deleveraging: float = 0.0  # below this = deleveraging
    credit_boom: float = 5.0          # above this = credit boom


DEFAULT_THRESHOLDS = RegimeThresholds()


@dataclass(frozen=True)
class RegimeClassification:
    """Classification result for a single country-quarter."""

    country: str
    date: date
    gdp_growth: float
    cpi_inflation: float
    credit_gap: float
    gdp_regime: GDPRegime
    inflation_regime: InflationRegime
    credit_regime: CreditRegime
    composite_code: str  # e.g., "contraction_high_inflation_credit_boom"

    @property
    def is_crisis(self) -> bool:
        """Heuristic: contraction + credit boom or deleveraging = crisis-like."""
        return (
            self.gdp_regime == GDPRegime.CONTRACTION
            and self.credit_regime != CreditRegime.MODERATE_CREDIT
        )


def classify_gdp(value: float, thresholds: RegimeThresholds = DEFAULT_THRESHOLDS) -> GDPRegime:
    """Classify real GDP growth rate (annualized %)."""
    if value < thresholds.gdp_contraction:
        return GDPRegime.CONTRACTION
    elif value > thresholds.gdp_high_growth:
        return GDPRegime.HIGH_GROWTH
    else:
        return GDPRegime.LOW_GROWTH


def classify_inflation(value: float, thresholds: RegimeThresholds = DEFAULT_THRESHOLDS) -> InflationRegime:
    """Classify CPI inflation rate (annualized %)."""
    if value < thresholds.cpi_deflation:
        return InflationRegime.DEFLATION
    elif value > thresholds.cpi_high_inflation:
        return InflationRegime.HIGH_INFLATION
    else:
        return InflationRegime.LOW_INFLATION


def classify_credit(value: float, thresholds: RegimeThresholds = DEFAULT_THRESHOLDS) -> CreditRegime:
    """Classify credit-to-GDP gap (percentage points above trend)."""
    if value < thresholds.credit_deleveraging:
        return CreditRegime.DELEVERAGING
    elif value > thresholds.credit_boom:
        return CreditRegime.CREDIT_BOOM
    else:
        return CreditRegime.MODERATE_CREDIT


def classify_regime(
    country: str,
    quarter_date: date,
    gdp_growth: float,
    cpi_inflation: float,
    credit_gap: float,
    thresholds: RegimeThresholds = DEFAULT_THRESHOLDS,
) -> RegimeClassification:
    """Classify a single country-quarter into a regime state.

    Args:
        country: ISO 3166-1 alpha-2 code.
        quarter_date: Date of the quarter (first day).
        gdp_growth: Real GDP growth rate (annualized %).
        cpi_inflation: CPI inflation rate (annualized %).
        credit_gap: Credit-to-GDP gap (pp above trend).
        thresholds: Classification thresholds.

    Returns:
        RegimeClassification with all three sub-regimes and composite code.
    """
    gdp_r = classify_gdp(gdp_growth, thresholds)
    inf_r = classify_inflation(cpi_inflation, thresholds)
    cred_r = classify_credit(credit_gap, thresholds)

    composite = f"{gdp_r.value}_{inf_r.value}_{cred_r.value}"

    return RegimeClassification(
        country=country,
        date=quarter_date,
        gdp_growth=gdp_growth,
        cpi_inflation=cpi_inflation,
        credit_gap=credit_gap,
        gdp_regime=gdp_r,
        inflation_regime=inf_r,
        credit_regime=cred_r,
        composite_code=composite,
    )


def classify_sequence(
    country: str,
    quarters: list[date],
    gdp_values: list[float],
    cpi_values: list[float],
    credit_values: list[float],
    thresholds: RegimeThresholds = DEFAULT_THRESHOLDS,
) -> list[RegimeClassification]:
    """Classify a sequence of quarters for a single country.

    Args:
        country: ISO 3166-1 alpha-2 code.
        quarters: List of quarter dates.
        gdp_values: GDP growth rates (same length as quarters).
        cpi_values: CPI inflation rates (same length).
        credit_values: Credit-to-GDP gaps (same length).
        thresholds: Classification thresholds.

    Returns:
        List of RegimeClassification for each quarter.
    """
    if not (len(quarters) == len(gdp_values) == len(cpi_values) == len(credit_values)):
        raise ValueError("All input lists must have the same length")

    return [
        classify_regime(country, q, g, c, cr, thresholds)
        for q, g, c, cr in zip(quarters, gdp_values, cpi_values, credit_values, strict=True)
    ]
