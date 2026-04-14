"""Neural Surrogate Model — Fast GUHMM approximation.

MLP surrogate for millisecond-inference scenario evaluation
(Lamperti, Roventini & Sani 2018; Platt 2022).

Architecture: MLP with configurable hidden layers.
Primary: scikit-learn MLPRegressor (always available).
Optional: PyTorch MLP for larger datasets.
Fallback: Linear regression (numpy only).

Zone 3 post-processing — zero SFC risk.
"""
from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any

import numpy as np


@dataclass(frozen=True)
class SurrogateConfig:
    """Configuration for neural surrogate training.

    Args:
        hidden_layers: MLP layer sizes (Lamperti: 256-256-128 sufficient).
        learning_rate: Adam optimizer learning rate.
        max_epochs: Maximum training epochs.
        train_split: Fraction of data for training (rest = test).
        random_state: Seed for reproducibility.
    """

    hidden_layers: tuple[int, ...] = (256, 256, 128)
    learning_rate: float = 1e-3
    max_epochs: int = 200
    train_split: float = 0.8
    random_state: int = 42


@dataclass(frozen=True)
class SurrogateMetrics:
    """Performance metrics for trained surrogate.

    Attributes:
        r_squared: Coefficient of determination (target > 0.95).
        rmse: Root mean squared error.
        mae: Mean absolute error.
        inference_time_ms: Time for single prediction in milliseconds.
        n_train: Number of training samples.
        n_test: Number of test samples.
        model_type: Which backend was used.
    """

    r_squared: float
    rmse: float
    mae: float
    inference_time_ms: float
    n_train: int
    n_test: int
    model_type: str


class NeuralSurrogate:
    """MLP surrogate model for fast GUHMM evaluation.

    Provides ~1000x speedup over full simulation
    (Lamperti et al. 2018: savings of three orders of magnitude).

    Usage:
        surrogate = NeuralSurrogate()
        metrics = surrogate.train(X_params, Y_outputs)
        prediction = surrogate.predict(new_params)
    """

    def __init__(self, config: SurrogateConfig = SurrogateConfig()) -> None:
        self.config = config
        self._model: Any = None
        self._scaler_X: Any = None
        self._scaler_Y: Any = None
        self._metrics: SurrogateMetrics | None = None
        self._model_type: str = "none"
        self._n_features: int = 0
        self._n_outputs: int = 0

    @property
    def is_trained(self) -> bool:
        """Whether the surrogate has been trained."""
        return self._model is not None

    def train(self, X: np.ndarray, Y: np.ndarray) -> SurrogateMetrics:
        """Train surrogate on parameter-to-output mapping.

        Args:
            X: (n_samples, n_params) input parameter matrix.
            Y: (n_samples, n_outputs) output metric matrix.

        Returns:
            SurrogateMetrics with R-squared, RMSE, inference time.
        """
        if X.shape[0] < 10:
            raise ValueError(f"Need at least 10 samples, got {X.shape[0]}")

        self._n_features = X.shape[1]
        self._n_outputs = Y.shape[1]

        # Train/test split
        n = X.shape[0]
        n_train = int(n * self.config.train_split)
        rng = np.random.RandomState(self.config.random_state)
        idx = rng.permutation(n)
        train_idx, test_idx = idx[:n_train], idx[n_train:]

        X_train, X_test = X[train_idx], X[test_idx]
        Y_train, Y_test = Y[train_idx], Y[test_idx]

        # Standardize
        self._scaler_X = _SimpleScaler()
        self._scaler_Y = _SimpleScaler()
        X_train_s = self._scaler_X.fit_transform(X_train)
        X_test_s = self._scaler_X.transform(X_test)
        Y_train_s = self._scaler_Y.fit_transform(Y_train)

        # Try sklearn first, then fallback to linear
        try:
            metrics = self._train_sklearn(X_train_s, Y_train_s, X_test_s, Y_test, n_train, len(test_idx))
        except ImportError:
            metrics = self._train_linear(X_train_s, Y_train_s, X_test_s, Y_test, n_train, len(test_idx))

        self._metrics = metrics
        return metrics

    def _train_sklearn(
        self, X_train: np.ndarray, Y_train: np.ndarray,
        X_test: np.ndarray, Y_test: np.ndarray,
        n_train: int, n_test: int,
    ) -> SurrogateMetrics:
        """Train using scikit-learn MLPRegressor."""
        from sklearn.neural_network import MLPRegressor

        model = MLPRegressor(
            hidden_layer_sizes=self.config.hidden_layers,
            learning_rate_init=self.config.learning_rate,
            max_iter=self.config.max_epochs,
            random_state=self.config.random_state,
            early_stopping=True,
            validation_fraction=0.1,
            n_iter_no_change=15,
        )
        model.fit(X_train, Y_train)
        self._model = model
        self._model_type = "sklearn_mlp"

        return self._evaluate(X_test, Y_test, n_train, n_test)

    def _train_linear(
        self, X_train: np.ndarray, Y_train: np.ndarray,
        X_test: np.ndarray, Y_test: np.ndarray,
        n_train: int, n_test: int,
    ) -> SurrogateMetrics:
        """Fallback: ordinary least squares linear regression."""
        # Normal equations: beta = (X'X)^-1 X'Y
        XtX = X_train.T @ X_train
        reg = np.eye(XtX.shape[0]) * 1e-6  # Tikhonov regularization
        beta = np.linalg.solve(XtX + reg, X_train.T @ Y_train)
        self._model = beta
        self._model_type = "linear_regression"

        return self._evaluate(X_test, Y_test, n_train, n_test)

    def _evaluate(
        self, X_test: np.ndarray, Y_test: np.ndarray,
        n_train: int, n_test: int,
    ) -> SurrogateMetrics:
        """Evaluate model on test set."""
        Y_pred_s = self._predict_scaled(X_test)
        Y_pred = self._scaler_Y.inverse_transform(Y_pred_s)

        # R-squared (per-output, then mean)
        ss_res = np.sum((Y_test - Y_pred) ** 2, axis=0)
        ss_tot = np.sum((Y_test - Y_test.mean(axis=0)) ** 2, axis=0)
        r2_per_output = 1.0 - ss_res / np.maximum(ss_tot, 1e-10)
        r_squared = float(np.mean(r2_per_output))

        # RMSE and MAE
        rmse = float(np.sqrt(np.mean((Y_test - Y_pred) ** 2)))
        mae = float(np.mean(np.abs(Y_test - Y_pred)))

        # Inference time (average of 100 single predictions)
        t_start = time.perf_counter()
        for _ in range(100):
            self._predict_scaled(X_test[:1])
        inference_ms = (time.perf_counter() - t_start) / 100 * 1000

        return SurrogateMetrics(
            r_squared=r_squared,
            rmse=rmse,
            mae=mae,
            inference_time_ms=inference_ms,
            n_train=n_train,
            n_test=n_test,
            model_type=self._model_type,
        )

    def _predict_scaled(self, X_scaled: np.ndarray) -> np.ndarray:
        """Predict on standardized input."""
        if self._model_type == "sklearn_mlp":
            return self._model.predict(X_scaled)
        elif self._model_type == "linear_regression":
            return X_scaled @ self._model
        else:
            raise RuntimeError("Model not trained")

    def predict(self, params: np.ndarray) -> np.ndarray:
        """Predict output metrics from parameters.

        Args:
            params: (n_params,) or (n_samples, n_params) input.

        Returns:
            (n_outputs,) or (n_samples, n_outputs) predictions.
        """
        if not self.is_trained:
            raise RuntimeError("Surrogate not trained. Call train() first.")

        single = params.ndim == 1
        if single:
            params = params.reshape(1, -1)

        X_s = self._scaler_X.transform(params)
        Y_s = self._predict_scaled(X_s)
        Y = self._scaler_Y.inverse_transform(Y_s)

        return Y[0] if single else Y

    def get_metrics(self) -> SurrogateMetrics | None:
        """Return training metrics."""
        return self._metrics

    def to_dict(self) -> dict[str, Any]:
        """Serialize surrogate status to dict."""
        m = self._metrics
        return {
            "is_trained": self.is_trained,
            "model_type": self._model_type,
            "n_features": self._n_features,
            "n_outputs": self._n_outputs,
            "r_squared": m.r_squared if m else None,
            "rmse": m.rmse if m else None,
            "mae": m.mae if m else None,
            "inference_time_ms": m.inference_time_ms if m else None,
            "n_train": m.n_train if m else 0,
            "n_test": m.n_test if m else 0,
        }


class _SimpleScaler:
    """Z-score standardizer (numpy-only, no sklearn dependency)."""

    def __init__(self) -> None:
        self.mean_: np.ndarray | None = None
        self.std_: np.ndarray | None = None

    def fit_transform(self, X: np.ndarray) -> np.ndarray:
        self.mean_ = X.mean(axis=0)
        self.std_ = X.std(axis=0)
        self.std_[self.std_ < 1e-10] = 1.0  # avoid div by zero
        return (X - self.mean_) / self.std_

    def transform(self, X: np.ndarray) -> np.ndarray:
        assert self.mean_ is not None and self.std_ is not None
        std_safe = np.where(self.std_ < 1e-10, 1.0, self.std_)
        return (X - self.mean_) / std_safe

    def inverse_transform(self, X: np.ndarray) -> np.ndarray:
        assert self.mean_ is not None and self.std_ is not None
        return X * self.std_ + self.mean_
