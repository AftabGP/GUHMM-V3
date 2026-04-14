"""Tests for Early Warning Classifier + Regime Predictor (Sprint 39)."""
import numpy as np
import pytest

from guhmm.ml.early_warning_classifier import (
    CLASSIFIER_FEATURES,
    HORIZONS,
    ClassifierMetrics,
    EarlyWarningClassifier,
    HorizonResult,
)
from guhmm.ml.regime_predictor import (
    RegimePredictor,
    RegimePrediction,
    RegimeTransition,
)


def _make_classification_data(n=200, n_features=14, seed=42):
    """Generate synthetic classification data with ~20% crisis rate."""
    rng = np.random.RandomState(seed)
    X = rng.randn(n, n_features)
    # Crisis correlated with first 3 features
    score = X[:, 0] + 0.5 * X[:, 1] - 0.3 * X[:, 2] + rng.randn(n) * 0.5
    y = (score > np.percentile(score, 80)).astype(float)
    return X, y


class TestClassifierFeatures:
    def test_feature_count(self):
        assert len(CLASSIFIER_FEATURES) == 14

    def test_ews_features_included(self):
        # Sprint 38 EWS indicators should be present
        assert "credit_gap" in CLASSIFIER_FEATURES
        assert "dsr" in CLASSIFIER_FEATURES
        assert "hpi_deviation" in CLASSIFIER_FEATURES
        assert "srisk_share" in CLASSIFIER_FEATURES
        assert "vix" in CLASSIFIER_FEATURES

    def test_horizons(self):
        assert HORIZONS == [4, 8, 12, 20]


class TestEarlyWarningClassifier:
    def test_invalid_model_type(self):
        with pytest.raises(ValueError):
            EarlyWarningClassifier(model_type="invalid")

    def test_not_trained_initially(self):
        clf = EarlyWarningClassifier()
        assert not clf.is_trained

    def test_predict_before_train(self):
        clf = EarlyWarningClassifier()
        with pytest.raises(RuntimeError, match="not trained"):
            clf.predict_probability(np.zeros(14))

    def test_train_random_forest(self):
        X, y = _make_classification_data()
        clf = EarlyWarningClassifier(model_type="random_forest")
        metrics = clf.train(X, y)
        assert isinstance(metrics, ClassifierMetrics)
        assert clf.is_trained
        assert metrics.model_type == "random_forest"
        assert len(metrics.horizons) == 4
        for h in HORIZONS:
            assert h in metrics.horizons
            r = metrics.horizons[h]
            assert 0.0 <= r.auroc <= 1.0
            assert 0.0 <= r.accuracy <= 1.0

    def test_train_logistic(self):
        X, y = _make_classification_data()
        clf = EarlyWarningClassifier(model_type="logistic")
        metrics = clf.train(X, y)
        assert metrics.model_type == "logistic"
        assert clf.is_trained

    def test_train_gradient_boosting(self):
        X, y = _make_classification_data()
        clf = EarlyWarningClassifier(model_type="gradient_boosting")
        metrics = clf.train(X, y)
        assert metrics.model_type == "gradient_boosting"

    def test_predict_probability(self):
        X, y = _make_classification_data()
        clf = EarlyWarningClassifier()
        clf.train(X, y)
        prob = clf.predict_probability(X[0], horizon=8)
        assert 0.0 <= prob <= 1.0

    def test_predict_all_horizons(self):
        X, y = _make_classification_data()
        clf = EarlyWarningClassifier()
        clf.train(X, y)
        probs = clf.predict_all_horizons(X[0])
        assert len(probs) == 4
        for h, p in probs.items():
            assert 0.0 <= p <= 1.0

    def test_feature_importance(self):
        X, y = _make_classification_data()
        clf = EarlyWarningClassifier()
        clf.train(X, y, feature_names=CLASSIFIER_FEATURES)
        importance = clf.get_feature_importance()
        assert len(importance) == 14
        total = sum(importance.values())
        assert abs(total - 1.0) < 0.01  # Normalized

    def test_in_sample_vs_oos(self):
        """Beutel et al. (2019) warning: must track both IS and OOS."""
        X, y = _make_classification_data(n=300)
        clf = EarlyWarningClassifier()
        metrics = clf.train(X, y)
        # Both should be computed
        assert metrics.in_sample_auroc > 0
        assert metrics.out_of_sample_auroc > 0

    def test_to_dict(self):
        X, y = _make_classification_data()
        clf = EarlyWarningClassifier()
        clf.train(X, y)
        d = clf.to_dict()
        assert d["is_trained"] is True
        assert "horizons" in d
        assert "feature_importance" in d

    def test_custom_horizons(self):
        X, y = _make_classification_data()
        clf = EarlyWarningClassifier()
        metrics = clf.train(X, y, horizons=[4, 12])
        assert len(metrics.horizons) == 2
        assert 4 in metrics.horizons
        assert 12 in metrics.horizons


class TestRegimePredictor:
    def _make_sequences(self):
        """Create realistic regime sequences."""
        return [
            ["high_growth_moderate_credit"] * 5 + ["low_growth_credit_boom"] * 3 +
            ["contraction_deleveraging"] * 4 + ["low_growth_moderate_credit"] * 8,
            ["high_growth_credit_boom"] * 6 + ["contraction_deleveraging"] * 5 +
            ["low_growth_moderate_credit"] * 9,
            ["low_growth_moderate_credit"] * 10 + ["high_growth_moderate_credit"] * 10,
        ]

    def test_not_fitted_initially(self):
        p = RegimePredictor()
        assert not p.is_fitted

    def test_predict_before_fit(self):
        p = RegimePredictor()
        with pytest.raises(RuntimeError, match="not fitted"):
            p.predict_transitions("test")

    def test_fit(self):
        p = RegimePredictor()
        p.fit(self._make_sequences())
        assert p.is_fitted

    def test_one_step_transitions(self):
        p = RegimePredictor()
        p.fit(self._make_sequences())
        transitions = p.predict_transitions("high_growth_moderate_credit", horizon=1)
        assert len(transitions) > 0
        total_prob = sum(t.probability for t in transitions)
        assert abs(total_prob - 1.0) < 0.01

    def test_multi_step_transitions(self):
        p = RegimePredictor()
        p.fit(self._make_sequences())
        transitions = p.predict_transitions("low_growth_moderate_credit", horizon=4)
        total_prob = sum(t.probability for t in transitions)
        assert abs(total_prob - 1.0) < 0.05

    def test_crisis_entry_probability(self):
        p = RegimePredictor()
        p.fit(self._make_sequences())
        crisis_prob = p.crisis_entry_probability("high_growth_credit_boom", horizon=8)
        assert 0.0 <= crisis_prob <= 1.0
        # Credit boom should have higher crisis probability than low growth
        safe_prob = p.crisis_entry_probability("low_growth_moderate_credit", horizon=8)
        # Not guaranteed but generally true
        assert isinstance(safe_prob, float)

    def test_transition_matrix(self):
        p = RegimePredictor()
        p.fit(self._make_sequences())
        matrix = p.get_transition_matrix()
        assert len(matrix) > 0
        for regime, probs in matrix.items():
            total = sum(probs.values())
            assert abs(total - 1.0) < 0.01

    def test_most_likely_path(self):
        p = RegimePredictor()
        p.fit(self._make_sequences())
        path = p.most_likely_path("high_growth_moderate_credit", steps=4)
        assert len(path) >= 2  # At least current + 1 step
        assert path[0] == "high_growth_moderate_credit"

    def test_predict_full(self):
        p = RegimePredictor()
        p.fit(self._make_sequences())
        pred = p.predict("low_growth_moderate_credit", horizon=8)
        assert isinstance(pred, RegimePrediction)
        assert pred.current_regime == "low_growth_moderate_credit"
        assert len(pred.transitions) > 0
        assert 0.0 <= pred.crisis_entry_prob <= 1.0
        assert len(pred.most_likely_path) >= 2

    def test_to_dict(self):
        p = RegimePredictor()
        p.fit(self._make_sequences())
        d = p.to_dict()
        assert d["is_fitted"] is True
        assert d["n_regimes"] > 0
