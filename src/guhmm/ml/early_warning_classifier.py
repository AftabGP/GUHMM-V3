"""Early Warning Classifier — ML crisis prediction.

Random Forest / Gradient Boosting / Logistic Regression classifiers
for crisis probability estimation at multiple horizons.

Literature:
- Holopainen & Sarlin (2017): RF outperforms logistic on AUROC
- Beutel, List & von Schweinitz (2019): CRITICAL — logistic can beat ML
  out-of-sample. Must include logistic baseline and proper recursive OOS.
- Alessi & Detken (2018): RF beats logit on same features OOS
- Liu, Chen & Wang (2022): SHAP values for interpretability
- Drehmann & Tsatsaronis (2014): credit gap + DSR are strongest indicators
- Lang, Peltonen & Sarlin (2019): multi-horizon evaluation essential

Zone 3 post-processing — zero SFC risk.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, NamedTuple

import numpy as np


# 14 features for classification (Sprint 38 EWS + additional macro)
CLASSIFIER_FEATURES: list[str] = [
    "credit_gap",         # BIS credit-to-GDP gap (Drehmann & Tsatsaronis 2014)
    "dsr",                # Debt service ratio (Lang et al. 2019)
    "hpi_deviation",      # House price deviation from trend
    "srisk_share",        # SRISK % of financial system (Brownlees & Engle 2017)
    "minsky_stage",       # Encoded: hedge=0, speculative=1, ponzi=2
    "vix",                # Market fear index
    "gdp_growth",         # Quarterly GDP growth rate
    "inflation",          # CPI inflation rate
    "unemployment",       # Unemployment rate
    "term_spread",        # 10Y - 2Y yield spread
    "credit_growth",      # Year-on-year credit growth
    "house_price_growth", # Year-on-year HPI growth
    "equity_returns",     # Quarterly equity market returns
    "fx_volatility",      # Exchange rate realized volatility
]

# Evaluation horizons (quarters ahead)
HORIZONS: list[int] = [4, 8, 12, 20]


class HorizonResult(NamedTuple):
    """Classification performance at a single horizon."""

    horizon_quarters: int
    auroc: float
    accuracy: float
    precision: float
    recall: float
    f1: float
    n_crises: int
    n_non_crises: int


@dataclass(frozen=True)
class ClassifierMetrics:
    """Full evaluation across all horizons and model types.

    Attributes:
        horizons: Performance per horizon.
        feature_importance: SHAP or impurity-based importance.
        best_horizon: Horizon with highest AUROC.
        model_type: Which classifier was used.
        in_sample_auroc: In-sample AUROC (for comparison with OOS).
        out_of_sample_auroc: OOS AUROC (the number that matters).
    """

    horizons: dict[int, HorizonResult]
    feature_importance: dict[str, float]
    best_horizon: int
    model_type: str
    in_sample_auroc: float = 0.0
    out_of_sample_auroc: float = 0.0


class EarlyWarningClassifier:
    """ML classifier for financial crisis early warning.

    Implements three model types for comparison (Beutel et al. 2019):
    - Random Forest (Holopainen & Sarlin 2017 — primary)
    - Gradient Boosting (Alessi & Detken 2018 — secondary)
    - Logistic Regression (Beutel et al. 2019 — baseline)

    Usage:
        clf = EarlyWarningClassifier(model_type="random_forest")
        metrics = clf.train(X_features, y_crisis_labels)
        prob = clf.predict_probability(current_features, horizon=8)
    """

    def __init__(self, model_type: str = "random_forest") -> None:
        if model_type not in ("random_forest", "gradient_boosting", "logistic"):
            raise ValueError(f"Unknown model_type: {model_type}")
        self.model_type = model_type
        self._models: dict[int, Any] = {}  # horizon -> fitted model
        self._metrics: ClassifierMetrics | None = None
        self._feature_names: list[str] = CLASSIFIER_FEATURES.copy()
        self._is_trained: bool = False

    @property
    def is_trained(self) -> bool:
        return self._is_trained

    def train(
        self,
        X: np.ndarray,
        y: np.ndarray,
        horizons: list[int] | None = None,
        feature_names: list[str] | None = None,
    ) -> ClassifierMetrics:
        """Train crisis classifier at multiple horizons.

        Args:
            X: (n_samples, n_features) feature matrix.
            y: (n_samples,) binary crisis labels (1=crisis, 0=no crisis).
            horizons: Prediction horizons in quarters [4, 8, 12, 20].
            feature_names: Feature names for importance reporting.

        Returns:
            ClassifierMetrics with AUROC at each horizon.
        """
        horizons = horizons or HORIZONS
        if feature_names:
            self._feature_names = feature_names

        horizon_results: dict[int, HorizonResult] = {}
        in_sample_aurocs: list[float] = []
        oos_aurocs: list[float] = []

        for h in horizons:
            # Shift labels for horizon prediction
            y_h = self._shift_labels(y, h)
            n_valid = min(len(X), len(y_h))
            X_h = X[:n_valid]
            y_h = y_h[:n_valid]

            # Train/test split (70/30 recursive OOS per Beutel et al.)
            n_train = int(n_valid * 0.7)
            X_train, X_test = X_h[:n_train], X_h[n_train:]
            y_train, y_test = y_h[:n_train], y_h[n_train:]

            model = self._build_model()
            model.fit(X_train, y_train)
            self._models[h] = model

            # In-sample and out-of-sample evaluation
            proba_train = self._predict_proba(model, X_train)
            proba_test = self._predict_proba(model, X_test)

            is_auroc = self._compute_auroc(y_train, proba_train)
            oos_auroc = self._compute_auroc(y_test, proba_test)
            in_sample_aurocs.append(is_auroc)
            oos_aurocs.append(oos_auroc)

            # Full metrics on test set
            y_pred = (proba_test >= 0.5).astype(int)
            tp = int(np.sum((y_pred == 1) & (y_test == 1)))
            fp = int(np.sum((y_pred == 1) & (y_test == 0)))
            fn = int(np.sum((y_pred == 0) & (y_test == 1)))
            tn = int(np.sum((y_pred == 0) & (y_test == 0)))

            precision = tp / max(tp + fp, 1)
            recall = tp / max(tp + fn, 1)
            f1 = 2 * precision * recall / max(precision + recall, 1e-10)
            accuracy = (tp + tn) / max(n_valid - n_train, 1)

            horizon_results[h] = HorizonResult(
                horizon_quarters=h,
                auroc=oos_auroc,
                accuracy=accuracy,
                precision=precision,
                recall=recall,
                f1=f1,
                n_crises=int(np.sum(y_test == 1)),
                n_non_crises=int(np.sum(y_test == 0)),
            )

        # Feature importance (from best horizon model)
        best_h = max(horizon_results, key=lambda h: horizon_results[h].auroc)
        importance = self._get_feature_importance(self._models[best_h])

        self._metrics = ClassifierMetrics(
            horizons=horizon_results,
            feature_importance=importance,
            best_horizon=best_h,
            model_type=self.model_type,
            in_sample_auroc=float(np.mean(in_sample_aurocs)),
            out_of_sample_auroc=float(np.mean(oos_aurocs)),
        )
        self._is_trained = True
        return self._metrics

    def predict_probability(
        self, features: np.ndarray, horizon: int = 8
    ) -> float:
        """Predict crisis probability for a single observation.

        Args:
            features: (n_features,) feature vector.
            horizon: Prediction horizon in quarters.

        Returns:
            Crisis probability between 0 and 1.
        """
        if not self._is_trained:
            raise RuntimeError("Classifier not trained")
        model = self._models.get(horizon)
        if model is None:
            # Use closest trained horizon
            trained = sorted(self._models.keys())
            horizon = min(trained, key=lambda h: abs(h - horizon))
            model = self._models[horizon]

        X = features.reshape(1, -1) if features.ndim == 1 else features
        proba = self._predict_proba(model, X)
        return float(proba[0])

    def predict_all_horizons(self, features: np.ndarray) -> dict[int, float]:
        """Predict crisis probability at all trained horizons."""
        if not self._is_trained:
            raise RuntimeError("Classifier not trained")
        result: dict[int, float] = {}
        X = features.reshape(1, -1) if features.ndim == 1 else features
        for h, model in self._models.items():
            proba = self._predict_proba(model, X)
            result[h] = float(proba[0])
        return result

    def get_feature_importance(self) -> dict[str, float]:
        """Return feature importance from best horizon model."""
        if self._metrics:
            return self._metrics.feature_importance
        return {}

    def get_metrics(self) -> ClassifierMetrics | None:
        return self._metrics

    def _build_model(self) -> Any:
        """Construct classifier instance."""
        try:
            if self.model_type == "random_forest":
                from sklearn.ensemble import RandomForestClassifier
                return RandomForestClassifier(
                    n_estimators=200, max_depth=10,
                    min_samples_leaf=5, random_state=42, n_jobs=-1,
                )
            elif self.model_type == "gradient_boosting":
                from sklearn.ensemble import GradientBoostingClassifier
                return GradientBoostingClassifier(
                    n_estimators=200, max_depth=5, learning_rate=0.1,
                    min_samples_leaf=5, random_state=42,
                )
            else:
                from sklearn.linear_model import LogisticRegression
                return LogisticRegression(
                    max_iter=1000, random_state=42, C=1.0,
                )
        except ImportError:
            return _FallbackClassifier()

    def _predict_proba(self, model: Any, X: np.ndarray) -> np.ndarray:
        """Get probability predictions from model.

        Returns array of crisis probabilities in [0, 1].
        Falls back to binary predictions if predict_proba unavailable.
        """
        if hasattr(model, "predict_proba"):
            proba = model.predict_proba(X)
            if proba.ndim == 2:
                return proba[:, 1]  # P(crisis)
            return proba
        # Fallback: predict() returns class labels (0/1), not probabilities
        preds = model.predict(X).astype(float)
        return np.clip(preds, 0.0, 1.0)

    def _compute_auroc(self, y_true: np.ndarray, y_score: np.ndarray) -> float:
        """Compute AUROC via Mann-Whitney U statistic."""
        pos = y_score[y_true == 1]
        neg = y_score[y_true == 0]
        if len(pos) == 0 or len(neg) == 0:
            return 0.5
        # Mann-Whitney U
        u = 0.0
        for p in pos:
            u += np.sum(p > neg) + 0.5 * np.sum(p == neg)
        return u / (len(pos) * len(neg))

    def _shift_labels(self, y: np.ndarray, horizon: int) -> np.ndarray:
        """Shift crisis labels backward by horizon quarters.

        If crisis at quarter Q, the label at quarter Q-horizon is 1.
        """
        n = len(y)
        y_shifted = np.zeros(n)
        for i in range(n):
            window_end = min(i + horizon, n)
            if np.any(y[i:window_end] == 1):
                y_shifted[i] = 1.0
        return y_shifted

    def _get_feature_importance(self, model: Any) -> dict[str, float]:
        """Extract feature importance from trained model."""
        names = self._feature_names

        if hasattr(model, "feature_importances_"):
            imp = model.feature_importances_
        elif hasattr(model, "coef_"):
            imp = np.abs(model.coef_).flatten()
        else:
            imp = np.ones(len(names)) / len(names)

        # Normalize to sum to 1
        total = imp.sum()
        if total > 0:
            imp = imp / total

        return {names[i]: float(imp[i]) for i in range(min(len(names), len(imp)))}

    def to_dict(self) -> dict[str, Any]:
        """Serialize classifier state."""
        m = self._metrics
        return {
            "is_trained": self._is_trained,
            "model_type": self.model_type,
            "horizons": {
                h: {
                    "auroc": r.auroc,
                    "accuracy": r.accuracy,
                    "precision": r.precision,
                    "recall": r.recall,
                    "f1": r.f1,
                    "n_crises": r.n_crises,
                    "n_non_crises": r.n_non_crises,
                }
                for h, r in m.horizons.items()
            } if m else {},
            "feature_importance": m.feature_importance if m else {},
            "best_horizon": m.best_horizon if m else None,
            "in_sample_auroc": m.in_sample_auroc if m else None,
            "out_of_sample_auroc": m.out_of_sample_auroc if m else None,
        }


class _FallbackClassifier:
    """Logistic regression fallback when sklearn unavailable."""

    def __init__(self) -> None:
        self._weights: np.ndarray | None = None
        self._bias: float = 0.0

    def fit(self, X: np.ndarray, y: np.ndarray) -> None:
        # Simple logistic regression via gradient descent
        n_features = X.shape[1]
        self._weights = np.zeros(n_features)
        self._bias = 0.0
        lr = 0.01

        for _ in range(500):
            z = X @ self._weights + self._bias
            pred = 1.0 / (1.0 + np.exp(-np.clip(z, -500, 500)))
            error = pred - y
            self._weights -= lr * (X.T @ error) / len(y)
            self._bias -= lr * error.mean()

    def predict_proba(self, X: np.ndarray) -> np.ndarray:
        assert self._weights is not None
        z = X @ self._weights + self._bias
        p = 1.0 / (1.0 + np.exp(-np.clip(z, -500, 500)))
        return np.column_stack([1 - p, p])

    def predict(self, X: np.ndarray) -> np.ndarray:
        proba = self.predict_proba(X)
        return (proba[:, 1] >= 0.5).astype(int)

    @property
    def coef_(self) -> np.ndarray:
        return self._weights.reshape(1, -1) if self._weights is not None else np.array([[]])
