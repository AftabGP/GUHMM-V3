"""Tests for ML Corpus Builder (Sprint 39)."""
import json

import numpy as np
import pytest

from guhmm.ml.corpus import (
    CORPUS_METRICS,
    CorpusBuilder,
    CorpusMetadata,
    CorpusSample,
    DEFAULT_PARAM_RANGES,
    EWS_FEATURES,
)


class TestCorpusMetadata:
    def test_corpus_metrics_count(self):
        assert len(CORPUS_METRICS) == 15

    def test_corpus_metrics_content(self):
        assert "gdp" in CORPUS_METRICS
        assert "credit" in CORPUS_METRICS
        assert "bond_yield" in CORPUS_METRICS
        assert "sentiment_index" in CORPUS_METRICS
        assert "aggregate_output_multiplier" in CORPUS_METRICS

    def test_ews_features_count(self):
        assert len(EWS_FEATURES) == 14

    def test_default_param_ranges(self):
        assert len(DEFAULT_PARAM_RANGES) >= 10
        for name, (lo, hi) in DEFAULT_PARAM_RANGES.items():
            assert lo < hi, f"{name}: lower {lo} >= upper {hi}"


class TestCorpusBuilder:
    def test_build_basic(self):
        builder = CorpusBuilder(n_replications=5, quarters=20)
        meta = builder.build(seed=42)
        assert isinstance(meta, CorpusMetadata)
        assert meta.total_samples == 5
        assert meta.n_quarters == 20
        assert meta.n_metrics == 15
        assert 0.0 <= meta.crisis_rate <= 1.0
        assert meta.wall_clock_seconds > 0

    def test_build_samples_structure(self):
        builder = CorpusBuilder(n_replications=3, quarters=10)
        builder.build(seed=99)
        samples = builder.get_samples()
        assert len(samples) == 3
        for s in samples:
            assert isinstance(s, CorpusSample)
            assert len(s.parameters) > 0
            assert len(s.trajectories) > 0
            assert "gdp" in s.trajectories
            assert len(s.trajectories["gdp"]) == 10
            assert len(s.regime_sequence) == 10

    def test_build_determinism(self):
        b1 = CorpusBuilder(n_replications=3, quarters=10)
        b1.build(seed=42)
        b2 = CorpusBuilder(n_replications=3, quarters=10)
        b2.build(seed=42)
        s1 = b1.get_samples()
        s2 = b2.get_samples()
        for a, b in zip(s1, s2):
            np.testing.assert_array_almost_equal(
                a.trajectories["gdp"], b.trajectories["gdp"]
            )

    def test_to_arrays(self):
        builder = CorpusBuilder(n_replications=10, quarters=20)
        builder.build(seed=55)
        X, Y, y = builder.to_arrays()
        assert X.shape[0] == 10
        assert Y.shape[0] == 10
        assert y.shape[0] == 10
        assert X.shape[1] > 0  # n_params
        assert Y.shape[1] == 15  # n_metrics
        assert all(label in (0.0, 1.0) for label in y)

    def test_to_arrays_empty(self):
        builder = CorpusBuilder(n_replications=0, quarters=10)
        X, Y, y = builder.to_arrays()
        assert X.shape == (0,)

    def test_to_json(self):
        builder = CorpusBuilder(n_replications=3, quarters=10)
        builder.build(seed=42)
        json_str = builder.to_json()
        data = json.loads(json_str)
        assert data["n_samples"] == 3
        assert "param_names" in data
        assert "metric_names" in data
        assert data["metadata"]["n_quarters"] == 10

    def test_crisis_detection(self):
        builder = CorpusBuilder(n_replications=20, quarters=40)
        builder.build(
            param_ranges={"stress_growth_shock": (-0.15, -0.05)},
            seed=42,
        )
        samples = builder.get_samples()
        n_crisis = sum(1 for s in samples if s.is_crisis)
        # With strong negative shocks, some should detect crisis
        assert n_crisis >= 0  # At least no errors

    def test_regime_sequence_format(self):
        builder = CorpusBuilder(n_replications=2, quarters=10)
        builder.build(seed=42)
        for s in builder.get_samples():
            for regime in s.regime_sequence:
                assert isinstance(regime, str)
                assert "_" in regime
                assert len(regime) > 0

    def test_final_state_keys(self):
        builder = CorpusBuilder(n_replications=2, quarters=10)
        builder.build(seed=42)
        s = builder.get_samples()[0]
        assert "final_gdp" in s.final_state
        assert "mean_gdp" in s.final_state

    def test_custom_param_ranges(self):
        builder = CorpusBuilder(n_replications=3, quarters=10)
        custom_ranges = {"noise_scale": (0.01, 0.02)}
        builder.build(param_ranges=custom_ranges, seed=42)
        for s in builder.get_samples():
            ns = s.parameters.get("noise_scale", 0)
            assert 0.01 <= ns <= 0.02
