"""Regime Transition Predictor — Hamilton (1989) style.

Estimates regime transition probabilities from GUHMM simulation corpus.
Extends Sprint 30's deterministic 27-state classifier with probabilistic
transition forecasting.

Literature:
- Hamilton (1989): Markov-switching model for business cycles.
- Ang & Bekaert (2002): Regime-conditional asset allocation.
- Guidolin & Timmermann (2007): Multivariate regime switching.

Zone 3 post-processing — zero SFC risk.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Any

import numpy as np


@dataclass(frozen=True)
class RegimeTransition:
    """Single regime transition with probability.

    Attributes:
        current_regime: Starting regime code.
        next_regime: Target regime code.
        probability: Transition probability (0-1).
        horizon_quarters: How far ahead this applies.
        n_observations: Count supporting this estimate.
    """

    current_regime: str
    next_regime: str
    probability: float
    horizon_quarters: int
    n_observations: int = 0


@dataclass(frozen=True)
class RegimePrediction:
    """Full prediction from current state.

    Attributes:
        current_regime: Current economic regime.
        transitions: Ranked possible transitions.
        crisis_entry_prob: Probability of entering crisis within horizon.
        most_likely_path: Most probable regime sequence.
    """

    current_regime: str
    transitions: list[RegimeTransition]
    crisis_entry_prob: float
    most_likely_path: list[str]


class RegimePredictor:
    """Empirical regime transition model.

    Estimates transition probabilities from simulation corpus regime
    sequences. No external ML dependency needed — pure counting
    with Laplace smoothing (auditable for publication).

    Usage:
        predictor = RegimePredictor()
        predictor.fit(regime_sequences)
        prediction = predictor.predict(current_regime="low_growth_moderate_credit")
    """

    def __init__(self, smoothing: float = 1.0) -> None:
        """Initialize predictor.

        Args:
            smoothing: Laplace smoothing parameter (1.0 = add-one).
        """
        self.smoothing = smoothing
        self._transition_counts: dict[str, Counter] = defaultdict(Counter)
        self._regime_counts: Counter = Counter()
        self._all_regimes: list[str] = []
        self._is_fitted: bool = False

    @property
    def is_fitted(self) -> bool:
        return self._is_fitted

    def fit(self, regime_sequences: list[list[str]]) -> None:
        """Estimate transition matrix from regime sequences.

        Args:
            regime_sequences: List of quarterly regime label sequences
                            (one per simulation replication).
        """
        self._transition_counts = defaultdict(Counter)
        self._regime_counts = Counter()
        all_regimes_set: set[str] = set()

        for seq in regime_sequences:
            for i in range(len(seq) - 1):
                current = seq[i]
                next_r = seq[i + 1]
                self._transition_counts[current][next_r] += 1
                self._regime_counts[current] += 1
                all_regimes_set.add(current)
                all_regimes_set.add(next_r)

        self._all_regimes = sorted(all_regimes_set)
        self._is_fitted = True

    def predict_transitions(
        self, current_regime: str, horizon: int = 4
    ) -> list[RegimeTransition]:
        """Predict regime transitions from current state.

        For horizon > 1, computes multi-step transition probability
        by matrix exponentiation.

        Args:
            current_regime: Current regime code.
            horizon: Quarters ahead to predict.

        Returns:
            List of RegimeTransition sorted by probability (descending).
        """
        if not self._is_fitted:
            raise RuntimeError("Predictor not fitted. Call fit() first.")

        if horizon == 1:
            return self._one_step_transitions(current_regime)

        # Multi-step: P^h where P is transition matrix
        P = self._transition_matrix()
        regimes = self._all_regimes
        n = len(regimes)
        idx = {r: i for i, r in enumerate(regimes)}

        if current_regime not in idx:
            # Unknown regime — return uniform
            prob = 1.0 / max(n, 1)
            return [
                RegimeTransition(current_regime, r, prob, horizon)
                for r in regimes
            ]

        # Matrix power
        Ph = np.linalg.matrix_power(P, horizon)
        row = Ph[idx[current_regime]]

        transitions = [
            RegimeTransition(
                current_regime=current_regime,
                next_regime=regimes[j],
                probability=float(row[j]),
                horizon_quarters=horizon,
                n_observations=int(self._regime_counts.get(current_regime, 0)),
            )
            for j in range(n)
        ]
        transitions.sort(key=lambda t: t.probability, reverse=True)
        return transitions

    def crisis_entry_probability(
        self, current_regime: str, horizon: int = 8
    ) -> float:
        """Probability of entering a crisis regime within horizon.

        Crisis regimes: those containing 'contraction' in the label
        (matching Sprint 30 RegimeClassifier.is_crisis logic).
        """
        transitions = self.predict_transitions(current_regime, horizon)
        crisis_prob = sum(
            t.probability
            for t in transitions
            if "contraction" in t.next_regime
        )
        return min(crisis_prob, 1.0)

    def get_transition_matrix(self) -> dict[str, dict[str, float]]:
        """Return full transition matrix as nested dict."""
        if not self._is_fitted:
            return {}

        result: dict[str, dict[str, float]] = {}
        for regime in self._all_regimes:
            probs: dict[str, float] = {}
            total = self._regime_counts[regime] + self.smoothing * len(self._all_regimes)
            for target in self._all_regimes:
                count = self._transition_counts[regime][target] + self.smoothing
                probs[target] = count / max(total, 1e-10)
            result[regime] = probs
        return result

    def most_likely_path(
        self, current_regime: str, steps: int = 4
    ) -> list[str]:
        """Find most likely regime path via greedy forward selection."""
        path = [current_regime]
        current = current_regime
        for _ in range(steps):
            transitions = self._one_step_transitions(current)
            if not transitions:
                break
            best = transitions[0]  # highest probability
            path.append(best.next_regime)
            current = best.next_regime
        return path

    def predict(
        self, current_regime: str, horizon: int = 8
    ) -> RegimePrediction:
        """Full prediction from current regime.

        Args:
            current_regime: Current economic regime code.
            horizon: Prediction horizon in quarters.

        Returns:
            RegimePrediction with transitions, crisis probability, path.
        """
        transitions = self.predict_transitions(current_regime, horizon)
        crisis_prob = self.crisis_entry_probability(current_regime, horizon)
        path = self.most_likely_path(current_regime, steps=min(horizon, 8))

        return RegimePrediction(
            current_regime=current_regime,
            transitions=transitions,
            crisis_entry_prob=crisis_prob,
            most_likely_path=path,
        )

    def _one_step_transitions(self, current_regime: str) -> list[RegimeTransition]:
        """Single-step transitions with Laplace smoothing."""
        n_regimes = len(self._all_regimes)
        total = self._regime_counts.get(current_regime, 0) + self.smoothing * n_regimes

        transitions: list[RegimeTransition] = []
        for target in self._all_regimes:
            count = self._transition_counts[current_regime][target] + self.smoothing
            prob = count / max(total, 1e-10)
            transitions.append(RegimeTransition(
                current_regime=current_regime,
                next_regime=target,
                probability=prob,
                horizon_quarters=1,
                n_observations=int(self._transition_counts[current_regime][target]),
            ))
        transitions.sort(key=lambda t: t.probability, reverse=True)
        return transitions

    def _transition_matrix(self) -> np.ndarray:
        """Build n×n transition probability matrix."""
        n = len(self._all_regimes)
        P = np.zeros((n, n))
        idx = {r: i for i, r in enumerate(self._all_regimes)}

        for regime in self._all_regimes:
            i = idx[regime]
            total = self._regime_counts[regime] + self.smoothing * n
            for target in self._all_regimes:
                j = idx[target]
                count = self._transition_counts[regime][target] + self.smoothing
                P[i, j] = count / max(total, 1e-10)

        return P

    def to_dict(self) -> dict[str, Any]:
        """Serialize predictor state."""
        return {
            "is_fitted": self._is_fitted,
            "n_regimes": len(self._all_regimes),
            "regimes": self._all_regimes,
            "total_observations": sum(self._regime_counts.values()),
            "smoothing": self.smoothing,
        }
