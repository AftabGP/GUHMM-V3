"""Opportunity Identifier — Model-vs-market divergence detection.

Identifies where GUHMM's predictions differ significantly from current
market pricing, generating investment opportunity signals.

Zone 3 post-processing — zero SFC risk.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

import numpy as np


@dataclass(frozen=True)
class Opportunity:
    """Single identified investment opportunity.

    Attributes:
        country_code: ISO 2-letter country code.
        asset_class: Type of financial instrument.
        direction: Buy (long) or sell (short).
        conviction: Model confidence score (0-1).
        model_view: GUHMM's predicted value/return.
        market_implied: Current market-implied value/return.
        divergence: model_view - market_implied.
        horizon_quarters: Prediction time horizon.
        rationale: Plain-language explanation.
    """

    country_code: str
    asset_class: str
    direction: str
    conviction: float
    model_view: float
    market_implied: float
    divergence: float
    horizon_quarters: int
    rationale: str


# Market benchmark values for divergence computation
DEFAULT_MARKET_BENCHMARKS: dict[str, dict[str, float]] = {
    "US": {"bond_yield": 0.042, "equity_return": 0.08, "fx_rate": 1.0},
    "GB": {"bond_yield": 0.040, "equity_return": 0.07, "fx_rate": 1.27},
    "EU": {"bond_yield": 0.035, "equity_return": 0.06, "fx_rate": 1.08},
    "JP": {"bond_yield": 0.008, "equity_return": 0.05, "fx_rate": 0.0067},
    "CN": {"bond_yield": 0.028, "equity_return": 0.04, "fx_rate": 0.14},
    "BR": {"bond_yield": 0.105, "equity_return": 0.10, "fx_rate": 0.18},
    "TR": {"bond_yield": 0.250, "equity_return": 0.12, "fx_rate": 0.031},
    "IN": {"bond_yield": 0.070, "equity_return": 0.09, "fx_rate": 0.012},
    "MX": {"bond_yield": 0.095, "equity_return": 0.08, "fx_rate": 0.058},
    "ZA": {"bond_yield": 0.090, "equity_return": 0.09, "fx_rate": 0.055},
}

# Minimum divergence to qualify as an opportunity
MIN_DIVERGENCE_ABS = 0.005  # 50 bps
MIN_CONVICTION = 0.3


class OpportunityIdentifier:
    """Identifies model-vs-market divergences across countries.

    Compares GUHMM forward projections against current market pricing
    to find potential mispricings. Each opportunity includes a
    plain-language rationale for non-expert users.

    Usage:
        identifier = OpportunityIdentifier()
        opportunities = identifier.scan(monitoring_states)
    """

    def __init__(
        self,
        market_benchmarks: dict[str, dict[str, float]] | None = None,
        min_divergence: float = MIN_DIVERGENCE_ABS,
        min_conviction: float = MIN_CONVICTION,
    ) -> None:
        self.benchmarks = market_benchmarks or DEFAULT_MARKET_BENCHMARKS
        self.min_divergence = min_divergence
        self.min_conviction = min_conviction

    def scan(
        self,
        monitoring_states: dict[str, Any] | None = None,
        surrogate_predictions: dict[str, dict[str, float]] | None = None,
    ) -> list[Opportunity]:
        """Scan all countries for divergences.

        Args:
            monitoring_states: Per-country MonitoringState dicts from Sprint 38.
            surrogate_predictions: Per-country model predictions (from surrogate).

        Returns:
            List of Opportunity sorted by conviction (descending).
        """
        opportunities: list[Opportunity] = []

        for country, benchmark in self.benchmarks.items():
            # Get model predictions
            model_preds = {}
            if surrogate_predictions and country in surrogate_predictions:
                model_preds = surrogate_predictions[country]
            elif monitoring_states and country in monitoring_states:
                state = monitoring_states[country]
                model_preds = self._extract_predictions(state)
            else:
                model_preds = self._default_predictions(country)

            # Check each asset class for divergence
            for asset_class, metric_key in [
                ("sovereign_bond", "bond_yield"),
                ("equity", "equity_return"),
                ("fx", "fx_rate"),
            ]:
                market_val = benchmark.get(metric_key, 0.0)
                model_val = model_preds.get(metric_key, market_val)

                divergence = model_val - market_val
                abs_div = abs(divergence)

                if abs_div < self.min_divergence:
                    continue

                # Score conviction based on divergence magnitude and model confidence
                confidence = model_preds.get("model_confidence", 0.5)
                conviction = self._score_conviction(abs_div, confidence)

                if conviction < self.min_conviction:
                    continue

                # Determine direction
                if asset_class == "sovereign_bond":
                    # Higher yield = lower bond price
                    direction = "short" if divergence > 0 else "long"
                else:
                    direction = "long" if divergence > 0 else "short"

                rationale = self._generate_rationale(
                    country, asset_class, direction, divergence, market_val, model_val,
                )

                opportunities.append(Opportunity(
                    country_code=country,
                    asset_class=asset_class,
                    direction=direction,
                    conviction=conviction,
                    model_view=model_val,
                    market_implied=market_val,
                    divergence=divergence,
                    horizon_quarters=8,
                    rationale=rationale,
                ))

        opportunities.sort(key=lambda o: o.conviction, reverse=True)
        return opportunities

    def _extract_predictions(self, state: dict) -> dict[str, float]:
        """Extract model predictions from monitoring state."""
        preds: dict[str, float] = {}
        if isinstance(state, dict):
            fp = state.get("forward_projection", {})
            metrics = fp.get("metrics", {})
            if "bond_yield" in metrics:
                p50 = metrics["bond_yield"].get("p50", [])
                if p50:
                    preds["bond_yield"] = p50[-1] if isinstance(p50, list) else p50
            ews = state.get("ews_indicators", {})
            preds["model_confidence"] = 1.0 - ews.get("vix", 15.0) / 100.0
        return preds

    def _default_predictions(self, country: str) -> dict[str, float]:
        """Default synthetic predictions for testing."""
        rng = np.random.RandomState(hash(country) % 2**31)
        benchmark = self.benchmarks.get(country, {})
        return {
            "bond_yield": benchmark.get("bond_yield", 0.04) + rng.normal(0, 0.01),
            "equity_return": benchmark.get("equity_return", 0.07) + rng.normal(0, 0.02),
            "fx_rate": benchmark.get("fx_rate", 1.0) * (1 + rng.normal(0, 0.02)),
            "model_confidence": 0.5 + rng.uniform(0, 0.3),
        }

    def _score_conviction(
        self, abs_divergence: float, model_confidence: float
    ) -> float:
        """Score opportunity conviction from 0 to 1.

        Combines divergence magnitude with model confidence.
        """
        # Divergence component: sigmoid scaling
        div_score = 1.0 - np.exp(-abs_divergence * 50)
        # Weighted average
        return float(0.6 * div_score + 0.4 * model_confidence)

    def _generate_rationale(
        self,
        country: str,
        asset_class: str,
        direction: str,
        divergence: float,
        market_val: float,
        model_val: float,
    ) -> str:
        """Generate plain-language explanation for non-experts."""
        asset_names = {
            "sovereign_bond": "government bonds",
            "equity": "stock market",
            "fx": "currency",
        }
        asset_name = asset_names.get(asset_class, asset_class)
        div_bps = abs(divergence) * 10000

        if asset_class == "sovereign_bond":
            if direction == "short":
                return (
                    f"Our model predicts {country} government bond yields will rise "
                    f"by about {div_bps:.0f} basis points above current market levels. "
                    f"This means bond prices are likely to fall."
                )
            else:
                return (
                    f"Our model predicts {country} government bond yields will fall "
                    f"by about {div_bps:.0f} basis points below current levels. "
                    f"This means bond prices are likely to rise."
                )
        elif asset_class == "equity":
            pct = abs(divergence) * 100
            return (
                f"Our model predicts {country}'s {asset_name} will "
                f"{'outperform' if direction == 'long' else 'underperform'} "
                f"current expectations by about {pct:.1f}%."
            )
        else:
            pct = abs(divergence / max(market_val, 1e-10)) * 100
            return (
                f"Our model predicts {country}'s currency will "
                f"{'strengthen' if direction == 'long' else 'weaken'} "
                f"by about {pct:.1f}% versus current market pricing."
            )

    def to_dict(self) -> dict[str, Any]:
        """Serialize identifier state."""
        return {
            "n_countries": len(self.benchmarks),
            "countries": list(self.benchmarks.keys()),
            "min_divergence": self.min_divergence,
            "min_conviction": self.min_conviction,
        }
