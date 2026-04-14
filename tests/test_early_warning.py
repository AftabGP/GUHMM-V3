"""Tests for early warning system — Sprint 38.

Tests traffic light classification, composite logic, alert generation.
Literature references: Drehmann & Tsatsaronis (2014), Lang et al. (2019),
Brownlees & Engle (2017), IMF/FSB/BIS (2016).
"""

import pytest

from guhmm.pipeline.early_warning import (
    Alert,
    EWSIndicators,
    EWSThresholds,
    EarlyWarningSystem,
    TrafficLight,
    TrafficLightState,
)


@pytest.fixture
def ews():
    return EarlyWarningSystem()


class TestTrafficLightClassification:
    """Test individual indicator classification."""

    def test_credit_gap_green(self, ews):
        assert ews.classify_traffic_light("credit_gap", 1.0) == TrafficLight.GREEN

    def test_credit_gap_amber(self, ews):
        # BIS CCyB trigger: >2pp (Drehmann & Tsatsaronis 2014)
        assert ews.classify_traffic_light("credit_gap", 5.0) == TrafficLight.AMBER

    def test_credit_gap_red(self, ews):
        assert ews.classify_traffic_light("credit_gap", 12.0) == TrafficLight.RED

    def test_dsr_green(self, ews):
        assert ews.classify_traffic_light("dsr", 15.0) == TrafficLight.GREEN

    def test_dsr_amber(self, ews):
        assert ews.classify_traffic_light("dsr", 22.0) == TrafficLight.AMBER

    def test_dsr_red(self, ews):
        assert ews.classify_traffic_light("dsr", 28.0) == TrafficLight.RED

    def test_vix_green(self, ews):
        assert ews.classify_traffic_light("vix", 15.0) == TrafficLight.GREEN

    def test_vix_red(self, ews):
        assert ews.classify_traffic_light("vix", 35.0) == TrafficLight.RED


class TestCompositeLogic:
    """Test composite traffic light aggregation."""

    def test_all_green(self, ews):
        indicators = EWSIndicators(credit_gap=1.0, dsr=15.0, hpi_deviation=2.0,
                                   srisk_share=3.0, minsky_stage="hedge", vix=15.0)
        state = ews.compute_traffic_lights("US", indicators)
        assert state.composite_light == "green"
        assert state.n_green == 6

    def test_one_red_gives_amber_composite(self, ews):
        # 1 Red → Amber composite (IMF/FSB/BIS 2016)
        indicators = EWSIndicators(credit_gap=12.0, dsr=15.0, hpi_deviation=2.0,
                                   srisk_share=3.0, minsky_stage="hedge", vix=15.0)
        state = ews.compute_traffic_lights("US", indicators)
        assert state.composite_light == "amber"
        assert state.n_red == 1

    def test_two_red_gives_red_composite(self, ews):
        # >=2 Red → Red composite
        indicators = EWSIndicators(credit_gap=12.0, dsr=28.0, hpi_deviation=2.0,
                                   srisk_share=3.0, minsky_stage="hedge", vix=15.0)
        state = ews.compute_traffic_lights("US", indicators)
        assert state.composite_light == "red"
        assert state.n_red == 2

    def test_two_amber_gives_amber_composite(self, ews):
        indicators = EWSIndicators(credit_gap=5.0, dsr=22.0, hpi_deviation=2.0,
                                   srisk_share=3.0, minsky_stage="hedge", vix=15.0)
        state = ews.compute_traffic_lights("US", indicators)
        assert state.composite_light == "amber"


class TestAlertGeneration:
    """Test alert generation on traffic light transitions."""

    def test_no_alert_on_same_state(self, ews):
        indicators = EWSIndicators()
        ews.compute_traffic_lights("US", indicators)
        # Second call with same indicators → no new alerts
        ews.compute_traffic_lights("US", indicators)
        alerts = ews.get_alerts(country_code="US")
        assert len(alerts) == 0  # no transitions

    def test_alert_on_escalation(self, ews):
        # First: green state
        green = EWSIndicators(credit_gap=1.0, dsr=15.0, vix=15.0)
        ews.compute_traffic_lights("US", green)

        # Second: red credit gap → should generate alert
        red = EWSIndicators(credit_gap=12.0, dsr=15.0, vix=15.0)
        ews.compute_traffic_lights("US", red)

        alerts = ews.get_alerts(country_code="US")
        assert len(alerts) >= 1
        # Should have critical alert for credit_gap escalation
        critical_alerts = [a for a in alerts if a.level == "critical"]
        assert len(critical_alerts) >= 1

    def test_alert_fields(self, ews):
        green = EWSIndicators(credit_gap=1.0)
        ews.compute_traffic_lights("GB", green)
        red = EWSIndicators(credit_gap=12.0)
        ews.compute_traffic_lights("GB", red)

        alerts = ews.get_alerts(country_code="GB")
        assert len(alerts) >= 1
        a = alerts[0]
        assert a.country_code == "GB"
        assert a.alert_id  # non-empty
        assert a.timestamp  # non-empty
        assert a.indicator in ("credit_gap", "composite")

    def test_minsky_ponzi_red(self, ews):
        indicators = EWSIndicators(minsky_stage="ponzi")
        state = ews.compute_traffic_lights("TR", indicators)
        assert state.minsky_light == "red"
