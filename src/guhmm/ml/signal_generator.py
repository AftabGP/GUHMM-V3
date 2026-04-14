"""Trade Signal Generator — Kelly criterion position sizing.

Converts identified opportunities into sized trade signals using
the Kelly criterion (Kelly 1956, Thorp 2006).

Literature:
- Kelly (1956): Optimal bet fraction f* = (bp - q) / b
- Thorp (2006): Multi-asset Kelly for continuous distributions
- MacLean, Thorp & Ziemba (2011): Half-Kelly for practical use

Half-Kelly (f*/2) is the default — reduces variance dramatically
while sacrificing only ~25% of growth rate.

Zone 3 post-processing — zero SFC risk.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

import numpy as np

from guhmm.ml.opportunity import Opportunity


@dataclass(frozen=True)
class TradeSignal:
    """Sized trade signal from an opportunity.

    Attributes:
        opportunity: The underlying opportunity.
        kelly_fraction: Full Kelly optimal fraction.
        position_size: Actual position size (half-Kelly default).
        expected_return: Annualized expected return.
        expected_volatility: Annualized expected volatility.
        sharpe_ratio: Expected Sharpe ratio.
        max_position: Position cap applied.
        timestamp: Signal generation time (ISO 8601).
    """

    opportunity: Opportunity
    kelly_fraction: float
    position_size: float
    expected_return: float
    expected_volatility: float
    sharpe_ratio: float
    max_position: float
    timestamp: str


class SignalGenerator:
    """Kelly criterion position sizing for GUHMM opportunities.

    Converts model-vs-market divergences into sized positions.
    Uses half-Kelly by default (Thorp 2006 recommendation for
    unknown parameter uncertainty and fat-tailed distributions).

    Usage:
        generator = SignalGenerator(kelly_fraction=0.5)
        signals = generator.generate(opportunities)
    """

    def __init__(
        self,
        kelly_fraction: float = 0.5,
        max_position: float = 0.10,
        risk_free_rate: float = 0.04,
    ) -> None:
        """Initialize signal generator.

        Args:
            kelly_fraction: Fraction of full Kelly to use (0.5 = half-Kelly).
            max_position: Maximum position size per signal (10% default).
            risk_free_rate: Annualized risk-free rate for Sharpe calculation.
        """
        if not 0.0 < kelly_fraction <= 1.0:
            raise ValueError(f"kelly_fraction must be (0, 1], got {kelly_fraction}")
        if not 0.0 < max_position <= 1.0:
            raise ValueError(f"max_position must be (0, 1], got {max_position}")

        self.kelly_fraction = kelly_fraction
        self.max_position = max_position
        self.risk_free_rate = risk_free_rate

    def generate(
        self,
        opportunities: list[Opportunity],
        volatilities: dict[str, float] | None = None,
    ) -> list[TradeSignal]:
        """Generate sized trade signals from opportunities.

        Args:
            opportunities: List of identified opportunities.
            volatilities: Per-country annualized volatility estimates.
                         Uses default estimates if not provided.

        Returns:
            List of TradeSignal sorted by position size (descending).
        """
        vols = volatilities or {}
        signals: list[TradeSignal] = []
        timestamp = datetime.now(timezone.utc).isoformat()

        for opp in opportunities:
            vol = vols.get(
                opp.country_code,
                self._default_volatility(opp.asset_class),
            )

            expected_return = self._annualize_return(opp.divergence, opp.horizon_quarters)
            kelly = self._kelly_single(expected_return, vol)
            position = min(kelly * self.kelly_fraction, self.max_position)
            position = max(position, 0.0)  # No negative positions

            sharpe = (expected_return - self.risk_free_rate) / max(vol, 1e-10)

            signals.append(TradeSignal(
                opportunity=opp,
                kelly_fraction=kelly,
                position_size=position,
                expected_return=expected_return,
                expected_volatility=vol,
                sharpe_ratio=sharpe,
                max_position=self.max_position,
                timestamp=timestamp,
            ))

        signals.sort(key=lambda s: s.position_size, reverse=True)
        return signals

    def _kelly_single(self, expected_return: float, volatility: float) -> float:
        """Compute full Kelly fraction for single asset.

        For continuous log-normal returns:
            f* = mu / sigma^2

        where mu = expected excess return, sigma = volatility.
        """
        excess = expected_return - self.risk_free_rate
        if volatility < 1e-10 or excess <= 0:
            return 0.0
        return excess / (volatility ** 2)

    def kelly_multi(
        self, returns: np.ndarray, cov: np.ndarray
    ) -> np.ndarray:
        """Multi-asset Kelly allocation.

        f* = Sigma^{-1} * mu (Thorp 2006)

        Args:
            returns: (n_assets,) expected excess returns.
            cov: (n_assets, n_assets) covariance matrix.

        Returns:
            (n_assets,) optimal allocations.
        """
        try:
            f_star = np.linalg.solve(cov, returns)
            # Apply fraction and cap
            f_scaled = f_star * self.kelly_fraction
            f_capped = np.clip(f_scaled, -self.max_position, self.max_position)
            return f_capped
        except np.linalg.LinAlgError:
            n = len(returns)
            return np.full(n, 1.0 / max(n, 1) * self.kelly_fraction)

    def _annualize_return(self, quarterly_divergence: float, horizon_quarters: int) -> float:
        """Convert quarterly divergence to annualized expected return."""
        if horizon_quarters <= 0:
            return 0.0
        quarterly_rate = quarterly_divergence / horizon_quarters
        return quarterly_rate * 4  # annualize

    def _default_volatility(self, asset_class: str) -> float:
        """Default annualized volatility by asset class."""
        defaults = {
            "sovereign_bond": 0.08,   # 8% annual vol
            "equity": 0.18,           # 18% annual vol
            "fx": 0.10,               # 10% annual vol
            "commodity": 0.25,        # 25% annual vol
        }
        return defaults.get(asset_class, 0.15)

    def to_dict(self) -> dict[str, Any]:
        """Serialize generator configuration."""
        return {
            "kelly_fraction": self.kelly_fraction,
            "max_position": self.max_position,
            "risk_free_rate": self.risk_free_rate,
        }
