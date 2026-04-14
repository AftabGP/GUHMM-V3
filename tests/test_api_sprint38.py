"""API tests for Sprint 38 — Live Monitoring + Early Warning System.

Tests all 10 monitoring endpoints: state, traffic lights, alerts,
forward projection, pattern match, ingestion, SSE stream.
"""

import pytest
from fastapi.testclient import TestClient

from guhmm.api.main import app

client = TestClient(app)


class TestMonitoringState:
    """Tests for monitoring state endpoints."""

    def test_get_all_state(self):
        resp = client.get("/api/v1/monitoring/state")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total_countries"] == 20
        assert "countries" in data
        assert len(data["countries"]) == 20
        assert "countries_red" in data
        assert "countries_amber" in data
        assert "countries_green" in data

    def test_get_all_state_has_required_fields(self):
        resp = client.get("/api/v1/monitoring/state")
        data = resp.json()
        country = data["countries"][0]
        assert "country_code" in country
        assert "country_name" in country
        assert "tier" in country
        assert "regime" in country
        assert "ews_indicators" in country
        assert "traffic_light" in country
        assert "pattern_matches" in country

    def test_get_country_state_us(self):
        resp = client.get("/api/v1/monitoring/state/US")
        assert resp.status_code == 200
        data = resp.json()
        assert data["country_code"] == "US"
        assert data["country_name"] == "United States"
        assert data["tier"] == "c6"

    def test_get_country_state_china(self):
        resp = client.get("/api/v1/monitoring/state/CN")
        assert resp.status_code == 200
        data = resp.json()
        assert data["country_code"] == "CN"
        assert data["tier"] == "em"

    def test_get_country_state_invalid(self):
        resp = client.get("/api/v1/monitoring/state/XX")
        assert resp.status_code == 200
        data = resp.json()
        assert data["country_name"] == "Unknown"

    def test_regime_fields(self):
        resp = client.get("/api/v1/monitoring/state/US")
        data = resp.json()
        regime = data["regime"]
        assert "gdp_regime" in regime
        assert "inflation_regime" in regime
        assert "credit_regime" in regime
        assert "composite_code" in regime
        assert "is_crisis" in regime

    def test_ews_indicator_fields(self):
        resp = client.get("/api/v1/monitoring/state/US")
        data = resp.json()
        ews = data["ews_indicators"]
        assert "credit_gap" in ews
        assert "dsr" in ews
        assert "hpi_deviation" in ews
        assert "srisk_share" in ews
        assert "minsky_stage" in ews
        assert "vix" in ews
        assert "gar_5th" in ews


class TestTrafficLights:
    """Tests for traffic light endpoints."""

    def test_traffic_light_grid(self):
        resp = client.get("/api/v1/monitoring/traffic-lights")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["countries"]) == 20
        assert len(data["indicators"]) == 6

    def test_traffic_light_grid_entries(self):
        resp = client.get("/api/v1/monitoring/traffic-lights")
        data = resp.json()
        entry = data["countries"][0]
        assert "country_code" in entry
        assert "composite" in entry
        assert entry["composite"] in ("green", "amber", "red")

    def test_traffic_light_detail_us(self):
        resp = client.get("/api/v1/monitoring/traffic-lights/US")
        assert resp.status_code == 200
        data = resp.json()
        assert data["country_code"] == "US"
        assert data["composite"] in ("green", "amber", "red")

    def test_traffic_light_detail_invalid(self):
        resp = client.get("/api/v1/monitoring/traffic-lights/XX")
        assert resp.status_code == 200
        data = resp.json()
        assert "error" in data


class TestAlerts:
    """Tests for alert endpoints."""

    def test_get_alerts(self):
        resp = client.get("/api/v1/monitoring/alerts")
        assert resp.status_code == 200
        data = resp.json()
        assert "alerts" in data
        assert "total" in data
        assert isinstance(data["alerts"], list)

    def test_get_alerts_with_limit(self):
        resp = client.get("/api/v1/monitoring/alerts?limit=5")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["alerts"]) <= 5

    def test_get_alerts_filter_country(self):
        resp = client.get("/api/v1/monitoring/alerts?country_code=US")
        assert resp.status_code == 200
        data = resp.json()
        for alert in data["alerts"]:
            assert alert["country_code"] == "US"

    def test_get_alerts_filter_level(self):
        resp = client.get("/api/v1/monitoring/alerts?level=critical")
        assert resp.status_code == 200


class TestForwardProjection:
    """Tests for forward projection endpoint."""

    def test_forward_projection_us(self):
        resp = client.get("/api/v1/monitoring/forward/US")
        assert resp.status_code == 200
        data = resp.json()
        assert data["country_code"] == "US"
        assert data["horizon_quarters"] == 20
        assert "metrics" in data

    def test_forward_projection_with_horizon(self):
        resp = client.get("/api/v1/monitoring/forward/GB?horizon=8")
        assert resp.status_code == 200
        data = resp.json()
        assert data["country_code"] == "GB"

    def test_forward_projection_invalid_country(self):
        resp = client.get("/api/v1/monitoring/forward/XX")
        assert resp.status_code == 200
        data = resp.json()
        assert data["metrics"] == {}

    def test_forward_projection_has_gdp_bands(self):
        resp = client.get("/api/v1/monitoring/forward/US")
        data = resp.json()
        if data["metrics"]:
            assert "gdp" in data["metrics"]
            gdp = data["metrics"]["gdp"]
            assert "p5" in gdp
            assert "p50" in gdp
            assert "p95" in gdp


class TestPatternMatch:
    """Tests for pattern matching endpoint."""

    def test_pattern_match_us(self):
        resp = client.get("/api/v1/monitoring/pattern-match/US")
        assert resp.status_code == 200
        data = resp.json()
        assert data["country_code"] == "US"
        assert len(data["matches"]) == 3

    def test_pattern_match_em(self):
        resp = client.get("/api/v1/monitoring/pattern-match/BR")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["matches"]) == 3
        # EM should match different crises than C6
        crisis_ids = [m["crisis_id"] for m in data["matches"]]
        assert "tequila_1994" in crisis_ids or "asian_1997" in crisis_ids

    def test_pattern_match_fields(self):
        resp = client.get("/api/v1/monitoring/pattern-match/US")
        data = resp.json()
        match = data["matches"][0]
        assert "crisis_id" in match
        assert "crisis_name" in match
        assert "similarity" in match
        assert "rank" in match
        assert match["rank"] == 1

    def test_pattern_match_invalid(self):
        resp = client.get("/api/v1/monitoring/pattern-match/XX")
        assert resp.status_code == 200
        data = resp.json()
        assert data["matches"] == []


class TestIngestion:
    """Tests for ingestion status and trigger endpoints."""

    def test_ingestion_status(self):
        resp = client.get("/api/v1/monitoring/ingestion/status")
        assert resp.status_code == 200
        data = resp.json()
        assert "running" in data
        assert "sources" in data
        assert len(data["sources"]) == 5

    def test_ingestion_sources(self):
        resp = client.get("/api/v1/monitoring/ingestion/status")
        data = resp.json()
        sources = data["sources"]
        assert "fred" in sources
        assert "yahoo" in sources
        assert "bis" in sources

    def test_ingestion_trigger(self):
        resp = client.post("/api/v1/monitoring/ingestion/trigger")
        assert resp.status_code == 200
        data = resp.json()
        assert data["triggered"] is True
        assert data["sources_fetched"] == 5

    def test_ingestion_trigger_single_source(self):
        resp = client.post("/api/v1/monitoring/ingestion/trigger?source=fred")
        assert resp.status_code == 200
        data = resp.json()
        assert data["sources_fetched"] == 1
        assert data["results"][0]["source"] == "fred"


class TestSSEStream:
    """Tests for SSE streaming endpoint."""

    def test_stream_content_type(self):
        # SSE with max_events=1 to avoid infinite stream
        resp = client.get("/api/v1/monitoring/stream?interval=5&max_events=1")
        assert resp.status_code == 200
        assert "text/event-stream" in resp.headers.get("content-type", "")

    def test_stream_returns_data(self):
        resp = client.get("/api/v1/monitoring/stream?interval=5&max_events=1")
        body = resp.text
        # Should contain at least one SSE data line
        assert "data:" in body
        # Parse first data payload
        import json
        for line in body.split("\n"):
            if line.startswith("data:"):
                payload = json.loads(line[5:].strip())
                assert "type" in payload
                assert payload["type"] == "overview"
                assert "total" in payload
                break
