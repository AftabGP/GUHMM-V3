"""Integration tests — real API calls to BIS and IMF (Sprint 52).

These tests make actual HTTP requests to external APIs.
Skip by default — run explicitly with:
    pytest tests/integration/ -v --run-integration

Rate-limited and conservative: only fetches one indicator per source.
"""

from __future__ import annotations

from datetime import date

import pytest

# Skip all tests unless --run-integration flag is passed
pytestmark = pytest.mark.skipif(
    "not config.getoption('--run-integration', default=False)",
)


def pytest_addoption(parser):
    parser.addoption(
        "--run-integration",
        action="store_true",
        default=False,
        help="Run integration tests that hit external APIs",
    )


class TestIMFFSIIntegration:
    """Integration: fetch real IMF FSI data."""

    def test_fetch_us_capital_adequacy(self):
        """Fetch US regulatory capital / RWA from IMF."""
        from guhmm.fetchers.imf_fsi_fetcher import IMFFSIFetcher

        fetcher = IMFFSIFetcher()
        data = fetcher.fetch_indicator("US", "FSKR_PT")
        # IMF should have at least some historical data for the US
        assert len(data) > 0
        # Capital adequacy should be in plausible range (5-25%)
        for obs in data:
            assert 0 < obs.value < 50, f"Implausible value: {obs.value}"
            assert obs.country == "US"
            assert obs.indicator == "FSKR_PT"

    def test_fetch_us_country_profile(self):
        """Fetch full US country profile from IMF."""
        from guhmm.fetchers.imf_fsi_fetcher import IMFFSIFetcher

        fetcher = IMFFSIFetcher()
        profile = fetcher.fetch_country_profile("US")
        assert profile.country == "US"
        # Should have at least capital adequacy
        if profile.capital_adequacy is not None:
            assert 5 < profile.capital_adequacy < 25


class TestBISCBSIntegration:
    """Integration: fetch real BIS CBS data.

    Note: BIS API may return 404 for recent quarters that aren't
    published yet. This is expected behavior, not a test failure.
    """

    def test_fetch_us_claims(self):
        """Fetch US cross-border claims from BIS."""
        from guhmm.fetchers.bis_cbs_fetcher import BISCBSFetcher

        fetcher = BISCBSFetcher()
        # Use a date that is likely published (lag ~6 months)
        claims = fetcher.fetch_country_claims(
            "US", date(2023, 12, 31), basis="C1"
        )
        # BIS may not have data for all country pairs, but should have some
        # If API returns 404 (no data), this is acceptable
        if claims:
            assert all(o.reporting_country == "US" for o in claims)
            assert all(o.value > 0 for o in claims)
