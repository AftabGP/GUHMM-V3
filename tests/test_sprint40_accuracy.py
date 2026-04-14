"""Sprint 40 — Accuracy Engine + API tests.

Tests for:
- Crisis dates catalog (23 episodes)
- Contagion data (exposure/trade matrices, 20 countries)
- Accuracy engine (AUROC, DeLong, Forbes-Rigobon, channel ablation)
- 6 accuracy API endpoints
"""

import numpy as np
import pytest
from fastapi.testclient import TestClient

from guhmm.api.main import app
from guhmm.pipeline.accuracy_engine import (
    AccuracyEngine,
    bootstrap_auroc,
    compute_auroc_from_scores,
    compute_global_cycle_pc1,
    delong_test,
    forbes_rigobon_test,
    hierarchy_tax_embi_correlation,
)
from guhmm.pipeline.contagion_data import (
    COUNTRY_CODES,
    C6_CODES,
    N_COUNTRIES,
    build_default_contagion_data,
    build_default_exposure_matrix,
    build_default_fx_passthrough,
    build_default_trade_matrix,
)
from guhmm.pipeline.crisis_dates import (
    CrisisType,
    get_bis_banking_crises,
    get_contagion_crises,
    get_crisis_binary_labels,
    get_crisis_by_id,
    get_crises_chronological,
)


client = TestClient(app)


# ── Crisis dates ──────────────────────────────────────────────


class TestCrisisDates:
    def test_crisis_count(self):
        crises = get_crises_chronological()
        assert len(crises) == 23

    def test_chronological_order(self):
        crises = get_crises_chronological()
        for i in range(1, len(crises)):
            assert crises[i].onset_year >= crises[i - 1].onset_year

    def test_crisis_lookup(self):
        gfc = get_crisis_by_id("gfc_2008")
        assert gfc is not None
        assert gfc.onset_year == 2007
        assert CrisisType.BANKING in gfc.crisis_types

    def test_bis_banking_crises(self):
        bis = get_bis_banking_crises()
        assert len(bis) >= 5
        assert all(c.is_bis_banking_crisis for c in bis)

    def test_binary_labels(self):
        # get_crisis_binary_labels requires a country_code
        labels = get_crisis_binary_labels("US")
        assert len(labels) > 0
        assert all(isinstance(v, int) for v in labels.values())

    def test_contagion_crises(self):
        cc = get_contagion_crises()
        assert len(cc) >= 3
        for c in cc:
            assert len(c.contagion_channels) > 0


# ── Contagion data ────────────────────────────────────────────


class TestContagionData:
    def test_country_codes(self):
        assert N_COUNTRIES == 20
        assert len(COUNTRY_CODES) == 20
        assert "US" in C6_CODES
        assert "BR" not in C6_CODES

    def test_exposure_matrix(self):
        em = build_default_exposure_matrix()
        assert em.matrix.shape == (20, 20)
        for i in range(20):
            assert em.matrix[i, i] == 0.0
        for i in range(20):
            assert em.matrix[i, :].sum() <= 1.0

    def test_trade_matrix(self):
        tm = build_default_trade_matrix()
        assert tm.matrix.shape == (20, 20)
        for i in range(20):
            assert tm.matrix[i, i] == 0.0

    def test_fx_passthrough(self):
        fp = build_default_fx_passthrough()
        assert len(fp) == 20
        # EM countries have higher passthrough than C6
        assert fp["BR"] > fp["US"]

    def test_full_bundle(self):
        cd = build_default_contagion_data()
        assert cd.exposure_matrix.matrix.shape == (20, 20)
        assert cd.trade_matrix.matrix.shape == (20, 20)
        assert len(cd.fx_passthrough) == 20


# ── Accuracy engine statistics ────────────────────────────────


class TestAUROCComputation:
    def test_perfect_separation(self):
        scores = [0.9, 0.8, 0.7, 0.1, 0.2, 0.3]
        labels = [True, True, True, False, False, False]
        auroc = compute_auroc_from_scores(scores, labels)
        assert auroc == 1.0

    def test_random_auroc(self):
        scores = [0.5] * 10
        labels = [True] * 5 + [False] * 5
        auroc = compute_auroc_from_scores(scores, labels)
        assert abs(auroc - 0.5) < 0.01

    def test_bootstrap_auroc(self):
        scores = [0.9, 0.8, 0.7, 0.1, 0.2, 0.3]
        labels = [True, True, True, False, False, False]
        result = bootstrap_auroc(scores, labels, n_bootstrap=100, seed=42)
        assert result.auroc == 1.0
        assert result.ci_lower >= 0.8
        assert result.ci_upper <= 1.0
        assert result.n_positive == 3
        assert result.n_negative == 3

    def test_delong_test_different(self):
        scores_a = [0.9, 0.8, 0.7, 0.1, 0.2, 0.3]
        scores_b = [0.6, 0.5, 0.4, 0.4, 0.5, 0.6]
        labels = [True, True, True, False, False, False]
        result = delong_test(scores_a, scores_b, labels)
        assert result.auroc_a == 1.0
        assert result.auroc_b < 1.0
        assert result.p_value < 1.0

    def test_forbes_rigobon(self):
        rng = np.random.RandomState(42)
        n = 100
        # Generate correlated returns, stronger in crisis period
        returns_i = list(rng.randn(n) * 0.02)
        returns_j = list(rng.randn(n) * 0.02)
        # Make crisis period highly correlated
        for t in range(40, 60):
            returns_j[t] = returns_i[t] * 0.9 + rng.randn() * 0.01

        result = forbes_rigobon_test(returns_i, returns_j, crisis_start=40, crisis_end=60)
        assert hasattr(result, "raw_correlation")
        assert hasattr(result, "adjusted_correlation")
        assert hasattr(result, "is_contagion")
        assert -1 <= result.raw_correlation <= 1

    def test_global_cycle_pc1(self):
        rng = np.random.RandomState(42)
        # Create data with one dominant factor
        factor = rng.randn(50)
        returns = np.column_stack(
            [factor + rng.randn(50) * 0.3 for _ in range(10)]
        )
        pc1_pct = compute_global_cycle_pc1(returns)
        # Returns fraction 0-1, strong factor should give > 0.5
        assert pc1_pct > 0.5
        assert pc1_pct <= 1.0

    def test_hierarchy_tax_correlation(self):
        model_tax = [100, 200, 300, 400, 500]
        embi_spread = [120, 180, 320, 380, 520]
        r, p = hierarchy_tax_embi_correlation(model_tax, embi_spread)
        assert r > 0.9
        assert p < 0.05


# ── Full accuracy engine ──────────────────────────────────────


class TestAccuracyEngine:
    def test_engine_runs(self):
        engine = AccuracyEngine(n_bootstrap=50, seed=42)
        report = engine.run_evaluation()
        assert report.auroc_4q.auroc > 0.0
        assert report.auroc_8q.auroc > 0.0
        assert len(report.per_crisis) == 23
        assert report.n_crises == 23
        assert report.n_countries == 20

    def test_channel_ablation(self):
        engine = AccuracyEngine(n_bootstrap=50, seed=42)
        report = engine.run_evaluation()
        assert len(report.channel_ablation) == 4
        channels = {ca.channel.lower() for ca in report.channel_ablation}
        assert channels == {"financial", "trade", "portfolio", "fx"}

    def test_model_evolution(self):
        engine = AccuracyEngine(n_bootstrap=50, seed=42)
        report = engine.run_evaluation()
        assert len(report.model_evolution) >= 3
        for ms in report.model_evolution:
            assert ms.auroc_4q > 0.0
            assert ms.sprint > 0

    def test_forbes_rigobon_results(self):
        engine = AccuracyEngine(n_bootstrap=50, seed=42)
        report = engine.run_evaluation()
        assert len(report.forbes_rigobon_results) >= 1
        for fr in report.forbes_rigobon_results:
            assert hasattr(fr, "crisis_pair")
            assert hasattr(fr, "is_contagion")

    def test_verdicts(self):
        engine = AccuracyEngine(n_bootstrap=50, seed=42)
        report = engine.run_evaluation()
        assert report.auroc_4q_verdict in ["STRONG PASS", "PASS", "MARGINAL", "FAIL"]
        assert report.overall_verdict in [
            "STRONG PASS",
            "PASS",
            "MARGINAL",
            "FAIL",
        ]


# ── API endpoints ─────────────────────────────────────────────


class TestAccuracyAPI:
    def test_accuracy_report(self):
        resp = client.get("/api/v1/accuracy/report")
        assert resp.status_code == 200
        data = resp.json()
        assert "auroc_4q" in data
        assert "auroc_8q" in data
        assert "overall_verdict" in data
        assert data["n_crises"] == 23

    def test_per_crisis(self):
        resp = client.get("/api/v1/accuracy/per-crisis")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 23
        assert "episode_id" in data[0]
        assert "pass_verdict" in data[0]

    def test_auroc_comparison(self):
        resp = client.get("/api/v1/accuracy/auroc-comparison")
        assert resp.status_code == 200
        data = resp.json()
        assert "models" in data
        assert len(data["models"]) >= 4
        assert "guhmm_beats_bis" in data
        model_names = [m["model"] for m in data["models"]]
        assert any("GUHMM" in n for n in model_names)
        assert any("BIS" in n for n in model_names)

    def test_channel_decomposition(self):
        resp = client.get("/api/v1/accuracy/channel-decomposition")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 4
        channels = {d["channel"].lower() for d in data}
        assert "financial" in channels
        assert "trade" in channels

    def test_model_evolution(self):
        resp = client.get("/api/v1/accuracy/model-evolution")
        assert resp.status_code == 200
        data = resp.json()
        assert "snapshots" in data
        assert "trend" in data
        assert len(data["snapshots"]) >= 3

    def test_contagion_diagnostics(self):
        resp = client.get("/api/v1/accuracy/contagion-diagnostics")
        assert resp.status_code == 200
        data = resp.json()
        assert "forbes_rigobon" in data
        assert "global_cycle_pc1_pct" in data
        assert "hierarchy_tax_embi_r" in data
        assert data["global_cycle_pc1_pct"] >= 0
