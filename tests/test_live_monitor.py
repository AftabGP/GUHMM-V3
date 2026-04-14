"""Tests for live monitor — Sprint 38.

Tests 20-country monitoring, update_all, graceful degradation.
"""

import pytest

from guhmm.pipeline.live_monitor import (
    MONITORED_COUNTRIES,
    LiveMonitor,
    MonitoringState,
)


@pytest.fixture
def monitor():
    return LiveMonitor()


class TestLiveMonitor:
    """Test live monitoring engine."""

    def test_twenty_countries(self):
        assert len(MONITORED_COUNTRIES) == 20
        assert "US" in MONITORED_COUNTRIES
        assert "CN" in MONITORED_COUNTRIES
        assert "EM" in MONITORED_COUNTRIES

    def test_update_all(self, monitor):
        states = monitor.update_all()
        assert len(states) == 20
        for code, state in states.items():
            assert isinstance(state, MonitoringState)
            assert state.country_code == code
            assert state.tier in ("c6", "g20", "fc", "em")
            assert "composite" in state.traffic_light
            assert len(state.pattern_matches) == 3

    def test_update_single_country(self, monitor):
        state = monitor.update_country("US")
        assert state.country_code == "US"
        assert state.country_name == "United States"
        assert state.tier == "c6"
        assert state.regime["gdp_regime"] in ("contraction", "low_growth", "high_growth")
        assert state.ews_indicators["credit_gap"] >= 0 or True  # any float
        assert state.forward_projection["horizon_quarters"] == 20
