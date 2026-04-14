"""Tests for regime classifier — Sprint 30.

Deterministic threshold-based classification (auditable for publication).
Tests cover known regimes, boundary conditions, US 2005-2008 sequence, transitions.
"""

from datetime import date

import pytest

from guhmm.calibration.regime_classifier import (
    CreditRegime,
    GDPRegime,
    InflationRegime,
    RegimeClassification,
    RegimeThresholds,
    classify_credit,
    classify_gdp,
    classify_inflation,
    classify_regime,
    classify_sequence,
)


class TestIndividualClassifiers:
    """T-PY06: Individual regime classifiers."""

    def test_gdp_contraction(self) -> None:
        assert classify_gdp(-2.0) == GDPRegime.CONTRACTION
        assert classify_gdp(-0.1) == GDPRegime.CONTRACTION

    def test_gdp_low_growth(self) -> None:
        assert classify_gdp(0.0) == GDPRegime.LOW_GROWTH
        assert classify_gdp(1.5) == GDPRegime.LOW_GROWTH
        assert classify_gdp(2.0) == GDPRegime.LOW_GROWTH

    def test_gdp_high_growth(self) -> None:
        assert classify_gdp(2.1) == GDPRegime.HIGH_GROWTH
        assert classify_gdp(5.0) == GDPRegime.HIGH_GROWTH

    def test_inflation_deflation(self) -> None:
        assert classify_inflation(-0.5) == InflationRegime.DEFLATION
        assert classify_inflation(0.5) == InflationRegime.DEFLATION

    def test_inflation_low(self) -> None:
        assert classify_inflation(1.0) == InflationRegime.LOW_INFLATION
        assert classify_inflation(2.5) == InflationRegime.LOW_INFLATION
        assert classify_inflation(3.0) == InflationRegime.LOW_INFLATION

    def test_inflation_high(self) -> None:
        assert classify_inflation(3.1) == InflationRegime.HIGH_INFLATION
        assert classify_inflation(8.0) == InflationRegime.HIGH_INFLATION

    def test_credit_deleveraging(self) -> None:
        assert classify_credit(-5.0) == CreditRegime.DELEVERAGING
        assert classify_credit(-0.1) == CreditRegime.DELEVERAGING

    def test_credit_moderate(self) -> None:
        assert classify_credit(0.0) == CreditRegime.MODERATE_CREDIT
        assert classify_credit(3.0) == CreditRegime.MODERATE_CREDIT
        assert classify_credit(5.0) == CreditRegime.MODERATE_CREDIT

    def test_credit_boom(self) -> None:
        assert classify_credit(5.1) == CreditRegime.CREDIT_BOOM
        assert classify_credit(15.0) == CreditRegime.CREDIT_BOOM


class TestCompositeClassification:
    """T-PY07: Composite regime classification."""

    def test_known_regime_expansion(self) -> None:
        """US ~2006: high growth, moderate inflation, credit boom."""
        rc = classify_regime("US", date(2006, 1, 1), 2.7, 2.5, 8.0)
        assert rc.gdp_regime == GDPRegime.HIGH_GROWTH
        assert rc.inflation_regime == InflationRegime.LOW_INFLATION
        assert rc.credit_regime == CreditRegime.CREDIT_BOOM
        assert rc.country == "US"
        assert not rc.is_crisis

    def test_known_regime_crisis(self) -> None:
        """US Q4 2008: contraction, deflation risk, deleveraging."""
        rc = classify_regime("US", date(2008, 10, 1), -4.0, 0.5, -2.0)
        assert rc.gdp_regime == GDPRegime.CONTRACTION
        assert rc.inflation_regime == InflationRegime.DEFLATION
        assert rc.credit_regime == CreditRegime.DELEVERAGING
        assert rc.is_crisis

    def test_known_regime_stagflation(self) -> None:
        """Stylized 2022: low growth, high inflation, moderate credit."""
        rc = classify_regime("US", date(2022, 7, 1), 0.5, 8.5, 2.0)
        assert rc.gdp_regime == GDPRegime.LOW_GROWTH
        assert rc.inflation_regime == InflationRegime.HIGH_INFLATION
        assert rc.credit_regime == CreditRegime.MODERATE_CREDIT
        assert not rc.is_crisis

    def test_composite_code_format(self) -> None:
        rc = classify_regime("US", date(2020, 1, 1), -3.0, 0.5, -1.0)
        assert rc.composite_code == "contraction_deflation_deleveraging"

    def test_custom_thresholds(self) -> None:
        """Custom thresholds shift regime boundaries."""
        strict = RegimeThresholds(gdp_contraction=1.0, gdp_high_growth=3.0)
        # 0.5% growth is contraction under strict thresholds
        assert classify_gdp(0.5, strict) == GDPRegime.CONTRACTION
        assert classify_gdp(0.5) == GDPRegime.LOW_GROWTH  # default: low growth


class TestSequenceClassification:
    """T-PY08: US 2005-2008 quarterly sequence."""

    def test_us_2005_2008_sequence(self) -> None:
        """Verify regime transitions through the credit cycle."""
        quarters = [
            date(2005, 1, 1),   # Q1 2005: expansion
            date(2006, 1, 1),   # Q1 2006: boom peak
            date(2007, 7, 1),   # Q3 2007: cracks appearing
            date(2008, 1, 1),   # Q1 2008: recession starts
            date(2008, 10, 1),  # Q4 2008: crisis
        ]
        gdp_values = [3.0, 2.7, 1.5, -0.5, -4.0]
        cpi_values = [2.5, 2.8, 2.5, 3.5, 0.5]
        credit_values = [6.0, 8.0, 4.0, 1.0, -3.0]

        results = classify_sequence("US", quarters, gdp_values, cpi_values, credit_values)

        assert len(results) == 5
        # 2005 Q1: expansion with credit boom
        assert results[0].gdp_regime == GDPRegime.HIGH_GROWTH
        assert results[0].credit_regime == CreditRegime.CREDIT_BOOM
        # 2008 Q4: crisis
        assert results[4].gdp_regime == GDPRegime.CONTRACTION
        assert results[4].credit_regime == CreditRegime.DELEVERAGING
        assert results[4].is_crisis

    def test_regime_transitions_detected(self) -> None:
        """Verify that transitions between regimes are captured."""
        quarters = [date(2020, 1, 1), date(2020, 4, 1)]
        gdp = [2.5, -5.0]      # high growth -> contraction
        cpi = [2.0, 1.5]       # low inflation -> low inflation
        credit = [3.0, -2.0]   # moderate -> deleveraging

        results = classify_sequence("US", quarters, gdp, cpi, credit)
        assert results[0].gdp_regime == GDPRegime.HIGH_GROWTH
        assert results[1].gdp_regime == GDPRegime.CONTRACTION
        assert results[0].credit_regime == CreditRegime.MODERATE_CREDIT
        assert results[1].credit_regime == CreditRegime.DELEVERAGING

    def test_mismatched_lengths_raise(self) -> None:
        """Mismatched input lengths should raise ValueError."""
        with pytest.raises(ValueError, match="same length"):
            classify_sequence(
                "US",
                [date(2020, 1, 1)],
                [1.0, 2.0],  # wrong length
                [1.0],
                [1.0],
            )
