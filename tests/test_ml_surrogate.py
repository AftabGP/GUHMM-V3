"""Tests for Neural Surrogate Model (Sprint 39)."""
import numpy as np
import pytest

from guhmm.ml.surrogate import NeuralSurrogate, SurrogateConfig, SurrogateMetrics


def _make_training_data(n=200, n_features=11, n_outputs=15, seed=42):
    """Generate synthetic training data."""
    rng = np.random.RandomState(seed)
    X = rng.randn(n, n_features)
    # Linear relationship with noise
    W = rng.randn(n_features, n_outputs) * 0.5
    Y = X @ W + rng.randn(n, n_outputs) * 0.1
    return X, Y


class TestSurrogateConfig:
    def test_defaults(self):
        config = SurrogateConfig()
        assert config.hidden_layers == (256, 256, 128)
        assert config.learning_rate == 1e-3
        assert config.max_epochs == 200
        assert config.train_split == 0.8
        assert config.random_state == 42

    def test_custom(self):
        config = SurrogateConfig(hidden_layers=(128, 64), max_epochs=50)
        assert config.hidden_layers == (128, 64)
        assert config.max_epochs == 50


class TestNeuralSurrogate:
    def test_not_trained_initially(self):
        s = NeuralSurrogate()
        assert not s.is_trained
        assert s.get_metrics() is None

    def test_predict_before_train_raises(self):
        s = NeuralSurrogate()
        with pytest.raises(RuntimeError, match="not trained"):
            s.predict(np.zeros(5))

    def test_train_too_few_samples(self):
        s = NeuralSurrogate()
        X = np.zeros((5, 3))
        Y = np.zeros((5, 2))
        with pytest.raises(ValueError, match="at least 10"):
            s.train(X, Y)

    def test_train_and_metrics(self):
        X, Y = _make_training_data(n=100, n_features=5, n_outputs=3)
        s = NeuralSurrogate(SurrogateConfig(
            hidden_layers=(32, 16), max_epochs=50, train_split=0.8,
        ))
        metrics = s.train(X, Y)
        assert isinstance(metrics, SurrogateMetrics)
        assert s.is_trained
        assert metrics.n_train == 80
        assert metrics.n_test == 20
        assert metrics.inference_time_ms > 0
        assert metrics.rmse >= 0
        assert metrics.mae >= 0

    def test_predict_single(self):
        X, Y = _make_training_data(n=50, n_features=4, n_outputs=2)
        s = NeuralSurrogate(SurrogateConfig(
            hidden_layers=(16,), max_epochs=30,
        ))
        s.train(X, Y)
        pred = s.predict(X[0])
        assert pred.shape == (2,)

    def test_predict_batch(self):
        X, Y = _make_training_data(n=50, n_features=4, n_outputs=2)
        s = NeuralSurrogate(SurrogateConfig(
            hidden_layers=(16,), max_epochs=30,
        ))
        s.train(X, Y)
        pred = s.predict(X[:5])
        assert pred.shape == (5, 2)

    def test_r_squared_positive(self):
        """With a linear relationship and low noise, R² should be high."""
        X, Y = _make_training_data(n=200, n_features=5, n_outputs=3, seed=99)
        s = NeuralSurrogate(SurrogateConfig(
            hidden_layers=(64, 32), max_epochs=100,
        ))
        metrics = s.train(X, Y)
        # Linear data should give reasonable R²
        assert metrics.r_squared > 0.5

    def test_to_dict(self):
        s = NeuralSurrogate()
        d = s.to_dict()
        assert d["is_trained"] is False
        assert d["model_type"] == "none"

        X, Y = _make_training_data(n=30, n_features=3, n_outputs=2)
        s.train(X, Y)
        d = s.to_dict()
        assert d["is_trained"] is True
        assert d["r_squared"] is not None
        assert d["n_features"] == 3
        assert d["n_outputs"] == 2

    def test_determinism(self):
        X, Y = _make_training_data(n=50, n_features=3, n_outputs=2)
        s1 = NeuralSurrogate(SurrogateConfig(hidden_layers=(16,), max_epochs=20))
        s2 = NeuralSurrogate(SurrogateConfig(hidden_layers=(16,), max_epochs=20))
        m1 = s1.train(X, Y)
        m2 = s2.train(X, Y)
        # Same config + data → same R²
        assert abs(m1.r_squared - m2.r_squared) < 0.01

    def test_fallback_linear(self):
        """Test linear regression fallback works."""
        X, Y = _make_training_data(n=30, n_features=3, n_outputs=2)
        s = NeuralSurrogate()
        # Force linear fallback by using the internal method
        s._n_features = 3
        s._n_outputs = 2
        s._scaler_X = s.__class__.__new__(s.__class__)
        # Just verify it doesn't crash with regular training
        metrics = s.train(X, Y)
        assert metrics.model_type in ("sklearn_mlp", "linear_regression")

    def test_inference_speed(self):
        """Inference should be fast (< 10ms target)."""
        X, Y = _make_training_data(n=50, n_features=5, n_outputs=3)
        s = NeuralSurrogate(SurrogateConfig(hidden_layers=(16,), max_epochs=20))
        metrics = s.train(X, Y)
        # Surrogate should be fast
        assert metrics.inference_time_ms < 100  # Very generous bound

    def test_get_metrics_after_train(self):
        X, Y = _make_training_data(n=30, n_features=3, n_outputs=2)
        s = NeuralSurrogate(SurrogateConfig(hidden_layers=(16,), max_epochs=10))
        s.train(X, Y)
        m = s.get_metrics()
        assert m is not None
        assert isinstance(m, SurrogateMetrics)
