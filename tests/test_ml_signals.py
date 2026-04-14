"""Tests for Opportunity Identifier + Signal Generator + Backtester (Sprint 39)."""
import numpy as np
import pytest

from guhmm.ml.opportunity import (
    MIN_CONVICTION,
    MIN_DIVERGENCE_ABS,
    Opportunity,
    OpportunityIdentifier,
)
from guhmm.ml.signal_generator import SignalGenerator, TradeSignal
from guhmm.ml.backtester import BacktestMetrics, SignalBacktester


class TestOpportunityIdentifier:
    def test_scan_default(self):
        identifier = OpportunityIdentifier()
        opps = identifier.scan()
        assert isinstance(opps, list)
        # Should find some divergences with default synthetic predictions
        for o in opps:
            assert isinstance(o, Opportunity)
            assert 0.0 <= o.conviction <= 1.0
            assert o.direction in ("long", "short")

    def test_scan_with_custom_benchmarks(self):
        benchmarks = {
            "US": {"bond_yield": 0.05, "equity_return": 0.10, "fx_rate": 1.0},
        }
        identifier = OpportunityIdentifier(market_benchmarks=benchmarks)
        opps = identifier.scan()
        for o in opps:
            assert o.country_code == "US"

    def test_conviction_threshold(self):
        identifier = OpportunityIdentifier(min_conviction=0.9)
        opps = identifier.scan()
        for o in opps:
            assert o.conviction >= 0.9

    def test_divergence_threshold(self):
        identifier = OpportunityIdentifier(min_divergence=0.10)
        opps = identifier.scan()
        for o in opps:
            assert abs(o.divergence) >= 0.10

    def test_rationale_generated(self):
        identifier = OpportunityIdentifier()
        opps = identifier.scan()
        for o in opps:
            assert len(o.rationale) > 0
            assert isinstance(o.rationale, str)

    def test_sorted_by_conviction(self):
        identifier = OpportunityIdentifier(min_conviction=0.0)
        opps = identifier.scan()
        if len(opps) > 1:
            for i in range(len(opps) - 1):
                assert opps[i].conviction >= opps[i + 1].conviction

    def test_asset_classes(self):
        identifier = OpportunityIdentifier()
        opps = identifier.scan()
        asset_classes = set(o.asset_class for o in opps)
        # Should find at least one type
        valid = {"sovereign_bond", "equity", "fx"}
        assert asset_classes.issubset(valid)

    def test_to_dict(self):
        identifier = OpportunityIdentifier()
        d = identifier.to_dict()
        assert d["n_countries"] > 0
        assert "countries" in d


class TestSignalGenerator:
    def _make_opportunities(self, n=3):
        return [
            Opportunity("US", "sovereign_bond", "long", 0.7, 0.035, 0.042,
                        -0.007, 8, "Test rationale"),
            Opportunity("TR", "equity", "short", 0.85, 0.05, 0.12,
                        -0.07, 8, "Test rationale"),
            Opportunity("JP", "fx", "long", 0.5, 0.0072, 0.0067,
                        0.0005, 8, "Test rationale"),
        ][:n]

    def test_invalid_kelly_fraction(self):
        with pytest.raises(ValueError):
            SignalGenerator(kelly_fraction=0.0)
        with pytest.raises(ValueError):
            SignalGenerator(kelly_fraction=1.5)

    def test_generate_basic(self):
        gen = SignalGenerator()
        opps = self._make_opportunities()
        signals = gen.generate(opps)
        assert len(signals) == len(opps)
        for s in signals:
            assert isinstance(s, TradeSignal)
            assert 0.0 <= s.position_size <= 0.10
            assert s.timestamp

    def test_half_kelly_default(self):
        gen = SignalGenerator(kelly_fraction=0.5)
        assert gen.kelly_fraction == 0.5

    def test_position_capped(self):
        gen = SignalGenerator(max_position=0.05)
        opps = self._make_opportunities()
        signals = gen.generate(opps)
        for s in signals:
            assert s.position_size <= 0.05

    def test_sorted_by_position_size(self):
        gen = SignalGenerator()
        opps = self._make_opportunities()
        signals = gen.generate(opps)
        if len(signals) > 1:
            for i in range(len(signals) - 1):
                assert signals[i].position_size >= signals[i + 1].position_size

    def test_kelly_multi(self):
        gen = SignalGenerator(kelly_fraction=0.5, max_position=0.20)
        returns = np.array([0.05, 0.03, 0.08])
        cov = np.array([
            [0.04, 0.01, 0.005],
            [0.01, 0.02, 0.003],
            [0.005, 0.003, 0.09],
        ])
        f = gen.kelly_multi(returns, cov)
        assert f.shape == (3,)
        assert all(abs(x) <= 0.20 for x in f)

    def test_to_dict(self):
        gen = SignalGenerator()
        d = gen.to_dict()
        assert d["kelly_fraction"] == 0.5
        assert d["max_position"] == 0.10


class TestSignalBacktester:
    def _make_signals(self):
        opps = [
            Opportunity("US", "sovereign_bond", "long", 0.7, 0.035, 0.042,
                        -0.007, 8, "Test"),
            Opportunity("TR", "equity", "short", 0.8, 0.05, 0.12,
                        -0.07, 8, "Test"),
        ]
        gen = SignalGenerator()
        return gen.generate(opps)

    def test_backtest_basic(self):
        bt = SignalBacktester()
        signals = self._make_signals()
        metrics = bt.backtest(signals)
        assert isinstance(metrics, BacktestMetrics)
        assert metrics.n_trades == 2
        assert 0.0 <= metrics.win_rate <= 1.0
        assert len(metrics.equity_curve) > 0

    def test_backtest_empty_signals(self):
        bt = SignalBacktester()
        metrics = bt.backtest([])
        assert metrics.n_trades == 0
        assert metrics.sharpe_ratio == 0.0
        assert metrics.pbo == 0.5

    def test_deflated_sharpe(self):
        bt = SignalBacktester()
        # Single trial, normal returns
        dsr = bt.compute_deflated_sharpe(
            sharpe=2.0, n_trials=1, skewness=0.0, kurtosis=3.0, n_obs=80,
        )
        assert isinstance(dsr, float)
        # With many trials, DSR should be lower (deflated)
        dsr_many = bt.compute_deflated_sharpe(
            sharpe=2.0, n_trials=100, skewness=0.0, kurtosis=3.0, n_obs=80,
        )
        assert dsr_many < dsr  # More trials → more deflation

    def test_pbo_range(self):
        bt = SignalBacktester()
        returns = list(np.random.RandomState(42).normal(0.01, 0.05, 100))
        pbo = bt.compute_pbo(returns)
        assert 0.0 <= pbo <= 1.0

    def test_max_drawdown(self):
        bt = SignalBacktester()
        signals = self._make_signals()
        metrics = bt.backtest(signals)
        assert 0.0 <= metrics.max_drawdown <= 1.0

    def test_equity_curve_starts_at_one(self):
        bt = SignalBacktester()
        signals = self._make_signals()
        metrics = bt.backtest(signals)
        assert metrics.equity_curve[0] == 1.0

    def test_calmar_ratio(self):
        bt = SignalBacktester()
        signals = self._make_signals()
        metrics = bt.backtest(signals)
        assert isinstance(metrics.calmar_ratio, float)

    def test_to_dict(self):
        bt = SignalBacktester()
        d = bt.to_dict()
        assert d["n_splits"] == 10
        assert d["purge_quarters"] == 4
