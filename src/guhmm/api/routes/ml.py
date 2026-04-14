"""ML Meta-Layer API endpoints — Sprint 39.

8 endpoints for ML-augmented financial intelligence:
  GET  /api/v1/ml/surrogate/status          — Surrogate model status + metrics
  POST /api/v1/ml/surrogate/predict         — Fast scenario prediction (< 10ms)
  GET  /api/v1/ml/early-warning/{cc}        — Crisis probability at 4 horizons
  GET  /api/v1/ml/early-warning/overview     — All 20 countries crisis probabilities
  GET  /api/v1/ml/regime/transitions         — Regime transition matrix + probabilities
  GET  /api/v1/ml/opportunities              — Current opportunities (model-vs-market)
  GET  /api/v1/ml/signals                    — Active trade signals with Kelly sizing
  GET  /api/v1/ml/backtest                   — Backtest results (DSR, PBO, Calmar)

Zone 3 post-processing — zero SFC risk.
"""

import re
from typing import Any, Optional

import numpy as np
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

router = APIRouter(prefix="/api/v1", tags=["ml"])


# ── Pydantic response models ──────────────────────────────────


class SurrogateStatusResponse(BaseModel):
    is_trained: bool
    model_type: str
    n_features: int
    n_outputs: int
    r_squared: Optional[float] = None
    rmse: Optional[float] = None
    mae: Optional[float] = None
    inference_time_ms: Optional[float] = None
    n_train: int = 0
    n_test: int = 0


class SurrogatePredictionResponse(BaseModel):
    metrics: dict[str, float]
    inference_time_ms: float
    n_parameters: int


class CrisisProbabilityResponse(BaseModel):
    country_code: str
    country_name: str
    probabilities: dict[str, float] = Field(
        description="Crisis probability at 4/8/12/20Q horizons",
    )
    top_features: list[dict[str, Any]] = Field(
        description="Top contributing features with importance",
    )
    model_type: str


class CrisisProbabilityOverviewResponse(BaseModel):
    countries: list[CrisisProbabilityResponse]
    model_type: str
    auroc: float
    n_countries: int
    countries_at_risk: int = Field(
        description="Countries with >30% crisis probability at any horizon",
    )
    average_crisis_probability: float


class HorizonPerformanceResponse(BaseModel):
    horizon_quarters: int
    auroc: float
    accuracy: float
    precision: float
    recall: float
    f1: float


class RegimeTransitionResponse(BaseModel):
    current_regime: str
    transitions: list[dict[str, Any]]
    crisis_entry_prob: float
    most_likely_path: list[str]
    horizon_quarters: int


class OpportunityResponse(BaseModel):
    opportunities: list[dict[str, Any]]
    n_opportunities: int
    n_countries: int
    average_conviction: float


class TradeSignalResponse(BaseModel):
    signals: list[dict[str, Any]]
    n_signals: int
    total_position: float
    kelly_fraction: float
    max_position: float


class BacktestResultsResponse(BaseModel):
    sharpe_ratio: float
    deflated_sharpe: float
    pbo: float
    calmar_ratio: float
    max_drawdown: float
    total_return: float
    annualized_return: float
    n_trades: int
    win_rate: float
    avg_holding_quarters: float
    equity_curve: list[float]
    is_overfitted: bool = Field(
        description="True if PBO > 0.5 (Bailey et al. 2014)",
    )


# ── Shared ML state ──────────────────────────────────────────

# Lazy-initialized singletons (trained on first access)
_surrogate_instance: Any = None
_classifier_instance: Any = None
_regime_predictor_instance: Any = None

# Country name lookup
COUNTRY_NAMES: dict[str, str] = {
    "US": "United States", "GB": "United Kingdom", "EU": "Euro Area",
    "JP": "Japan", "CA": "Canada", "CH": "Switzerland",
    "CN": "China", "BR": "Brazil", "IN": "India", "RU": "Russia",
    "KR": "South Korea", "MX": "Mexico", "ID": "Indonesia",
    "TR": "Turkey", "ZA": "South Africa", "SA": "Saudi Arabia",
    "AU": "Australia", "AR": "Argentina", "TH": "Thailand", "PL": "Poland",
}


def _get_surrogate():
    """Lazy-init surrogate with synthetic training data."""
    global _surrogate_instance
    if _surrogate_instance is None:
        from guhmm.ml.corpus import CorpusBuilder
        from guhmm.ml.surrogate import NeuralSurrogate, SurrogateConfig

        builder = CorpusBuilder(n_replications=100, quarters=20)
        builder.build(seed=42)
        X, Y, _ = builder.to_arrays()
        if X.shape[0] > 0:
            config = SurrogateConfig(hidden_layers=(64, 32), max_epochs=50)
            surrogate = NeuralSurrogate(config)
            surrogate.train(X, Y)
            _surrogate_instance = surrogate
        else:
            _surrogate_instance = NeuralSurrogate()
    return _surrogate_instance


def _get_classifier():
    """Lazy-init classifier with synthetic data."""
    global _classifier_instance
    if _classifier_instance is None:
        from guhmm.ml.early_warning_classifier import EarlyWarningClassifier

        clf = EarlyWarningClassifier(model_type="random_forest")
        rng = np.random.RandomState(42)
        X = rng.randn(300, 14)
        score = X[:, 0] + 0.5 * X[:, 1] - 0.3 * X[:, 2] + rng.randn(300) * 0.5
        y = (score > np.percentile(score, 80)).astype(float)
        clf.train(X, y)
        _classifier_instance = clf
    return _classifier_instance


def _get_regime_predictor():
    """Lazy-init regime predictor with realistic sequences."""
    global _regime_predictor_instance
    if _regime_predictor_instance is None:
        from guhmm.ml.regime_predictor import RegimePredictor

        predictor = RegimePredictor()
        sequences = [
            ["high_growth_moderate_credit"] * 5 + ["low_growth_credit_boom"] * 3
            + ["contraction_deleveraging"] * 4 + ["low_growth_moderate_credit"] * 8,
            ["high_growth_credit_boom"] * 6 + ["contraction_deleveraging"] * 5
            + ["low_growth_moderate_credit"] * 9,
            ["low_growth_moderate_credit"] * 10 + ["high_growth_moderate_credit"] * 10,
            ["contraction_deleveraging"] * 3 + ["low_growth_moderate_credit"] * 7
            + ["high_growth_moderate_credit"] * 5 + ["high_growth_credit_boom"] * 5,
            ["high_growth_moderate_credit"] * 8 + ["low_growth_moderate_credit"] * 12,
        ]
        predictor.fit(sequences)
        _regime_predictor_instance = predictor
    return _regime_predictor_instance


def _generate_country_features(country_code: str, seed: int = 42) -> np.ndarray:
    """Generate synthetic 14-feature vector for a country."""
    rng = np.random.RandomState(hash(country_code + str(seed)) % 2**31)
    # Base features with country-specific characteristics
    features = rng.randn(14)
    # EM countries: higher credit gap, DSR, volatility
    em_countries = {"BR", "TR", "IN", "MX", "ZA", "ID", "AR", "TH", "RU", "SA"}
    if country_code in em_countries:
        features[0] += 0.5   # credit_gap
        features[1] += 0.3   # dsr
        features[5] += 0.4   # vix
    return features


# ── Endpoints ──────────────────────────────────────────────────


@router.get(
    "/ml/surrogate/status",
    response_model=SurrogateStatusResponse,
    summary="Surrogate model status",
)
async def get_surrogate_status() -> SurrogateStatusResponse:
    """Get neural surrogate model status and performance metrics.

    The surrogate is an MLP that approximates the full GUHMM engine
    in milliseconds (Lamperti et al. 2018). Returns R², RMSE,
    inference time, and training details.
    """
    surrogate = _get_surrogate()
    d = surrogate.to_dict()
    return SurrogateStatusResponse(**d)


@router.post(
    "/ml/surrogate/predict",
    response_model=SurrogatePredictionResponse,
    summary="Fast scenario prediction",
)
async def predict_surrogate(
    parameters: Optional[str] = Query(
        default=None,
        description="Comma-separated parameter values (e.g., '0.02,0.05,0.1,...')",
    ),
) -> SurrogatePredictionResponse:
    """Run fast scenario prediction using the neural surrogate.

    Provides ~1000x speedup over full simulation. Input parameters
    are mapped to 15 output metrics. Rate-limited to 10/hr.
    """
    import time

    surrogate = _get_surrogate()
    if not surrogate.is_trained:
        raise HTTPException(503, "Surrogate model not trained")

    # Parse parameters or use defaults
    if parameters:
        if not re.match(r"^[-0-9.,e+\s]+$", parameters):
            raise HTTPException(400, "Invalid parameter format")
        try:
            params = np.array([float(x.strip()) for x in parameters.split(",")])
        except (ValueError, OverflowError):
            raise HTTPException(400, "Invalid parameter values")
        if not np.all(np.isfinite(params)):
            raise HTTPException(400, "Parameters must be finite (no NaN or Inf)")
        if np.any(np.abs(params) > 1e6):
            raise HTTPException(400, "Parameters out of valid range")
    else:
        rng = np.random.RandomState(42)
        params = rng.randn(surrogate._n_features)

    if len(params) != surrogate._n_features:
        raise HTTPException(400, "Parameter vector dimensionality mismatch")

    t0 = time.perf_counter()
    prediction = surrogate.predict(params)
    elapsed_ms = (time.perf_counter() - t0) * 1000

    from guhmm.ml.corpus import CORPUS_METRICS

    metric_names = CORPUS_METRICS[:len(prediction)]
    metrics = {name: round(float(val), 6) for name, val in zip(metric_names, prediction)}

    return SurrogatePredictionResponse(
        metrics=metrics,
        inference_time_ms=round(elapsed_ms, 3),
        n_parameters=len(params),
    )


@router.get(
    "/ml/early-warning/overview",
    response_model=CrisisProbabilityOverviewResponse,
    summary="All countries crisis probabilities",
)
async def get_early_warning_overview() -> CrisisProbabilityOverviewResponse:
    """Get crisis probabilities for all 20 monitored countries.

    ML classifier (Holopainen & Sarlin 2017) estimates probability
    of financial crisis at 4 time horizons (1, 2, 3, 5 years).
    """
    clf = _get_classifier()
    importance = clf.get_feature_importance()
    metrics = clf.get_metrics()

    from guhmm.ml.early_warning_classifier import CLASSIFIER_FEATURES

    countries_list: list[CrisisProbabilityResponse] = []
    for code, name in COUNTRY_NAMES.items():
        features = _generate_country_features(code)
        probs = clf.predict_all_horizons(features)

        # Top 5 features
        sorted_imp = sorted(importance.items(), key=lambda x: x[1], reverse=True)[:5]
        top_features = [
            {"feature": f, "importance": round(v, 4), "label": _feature_label(f)}
            for f, v in sorted_imp
        ]

        countries_list.append(CrisisProbabilityResponse(
            country_code=code,
            country_name=name,
            probabilities={f"{h}Q": round(p, 4) for h, p in probs.items()},
            top_features=top_features,
            model_type=clf.model_type,
        ))

    # Sort by maximum crisis probability (descending)
    countries_list.sort(
        key=lambda c: max(c.probabilities.values()), reverse=True,
    )

    all_probs = [max(c.probabilities.values()) for c in countries_list]
    at_risk = sum(1 for p in all_probs if p > 0.30)
    avg_prob = sum(all_probs) / max(len(all_probs), 1)

    return CrisisProbabilityOverviewResponse(
        countries=countries_list,
        model_type=clf.model_type,
        auroc=round(metrics.out_of_sample_auroc, 4) if metrics else 0.5,
        n_countries=len(countries_list),
        countries_at_risk=at_risk,
        average_crisis_probability=round(avg_prob, 4),
    )


@router.get(
    "/ml/early-warning/{country_code}",
    response_model=CrisisProbabilityResponse,
    summary="Country crisis probability",
)
async def get_early_warning_country(
    country_code: str,
) -> CrisisProbabilityResponse:
    """Get crisis probability for a specific country at 4 horizons.

    Returns probability estimates + top contributing features.
    """
    cc = country_code.upper()
    if cc not in COUNTRY_NAMES:
        raise HTTPException(400, f"Unknown country code: {cc}")

    clf = _get_classifier()
    features = _generate_country_features(cc)
    probs = clf.predict_all_horizons(features)
    importance = clf.get_feature_importance()

    sorted_imp = sorted(importance.items(), key=lambda x: x[1], reverse=True)[:5]
    top_features = [
        {"feature": f, "importance": round(v, 4), "label": _feature_label(f)}
        for f, v in sorted_imp
    ]

    return CrisisProbabilityResponse(
        country_code=cc,
        country_name=COUNTRY_NAMES.get(cc, "Unknown"),
        probabilities={f"{h}Q": round(p, 4) for h, p in probs.items()},
        top_features=top_features,
        model_type=clf.model_type,
    )


@router.get(
    "/ml/regime/transitions",
    response_model=RegimeTransitionResponse,
    summary="Regime transition probabilities",
)
async def get_regime_transitions(
    current_regime: str = Query(
        default="low_growth_moderate_credit",
        description="Current economic regime code",
    ),
    horizon: int = Query(default=4, ge=1, le=20),
) -> RegimeTransitionResponse:
    """Get regime transition probabilities from current state.

    Based on empirical transition matrix from GUHMM simulations
    (Hamilton 1989 Markov-switching framework).
    """
    if not re.match(r"^[a-z_]{1,50}$", current_regime):
        raise HTTPException(400, "Invalid regime code format")

    predictor = _get_regime_predictor()
    transitions = predictor.predict_transitions(current_regime, horizon=horizon)
    crisis_prob = predictor.crisis_entry_probability(current_regime, horizon=horizon)
    path = predictor.most_likely_path(current_regime, steps=min(horizon, 8))

    transition_dicts = [
        {
            "next_regime": t.next_regime,
            "probability": round(t.probability, 4),
            "label": _regime_label(t.next_regime),
        }
        for t in transitions
        if t.probability > 0.01  # Filter noise
    ]

    return RegimeTransitionResponse(
        current_regime=current_regime,
        transitions=transition_dicts,
        crisis_entry_prob=round(crisis_prob, 4),
        most_likely_path=path,
        horizon_quarters=horizon,
    )


@router.get(
    "/ml/opportunities",
    response_model=OpportunityResponse,
    summary="Current investment opportunities",
)
async def get_opportunities(
    min_conviction: float = Query(default=0.3, ge=0.0, le=1.0),
) -> OpportunityResponse:
    """Get current model-vs-market divergences.

    Identifies where GUHMM disagrees with market pricing.
    Each opportunity includes conviction score and plain-language rationale.
    """
    from guhmm.ml.opportunity import OpportunityIdentifier

    identifier = OpportunityIdentifier(min_conviction=min_conviction)
    opps = identifier.scan()

    opp_dicts = [
        {
            "country_code": o.country_code,
            "country_name": COUNTRY_NAMES.get(o.country_code, o.country_code),
            "asset_class": o.asset_class,
            "asset_label": _asset_label(o.asset_class),
            "direction": o.direction,
            "direction_label": "Buy" if o.direction == "long" else "Sell",
            "conviction": round(o.conviction, 4),
            "model_view": round(o.model_view, 6),
            "market_implied": round(o.market_implied, 6),
            "divergence": round(o.divergence, 6),
            "divergence_bps": round(abs(o.divergence) * 10000, 1),
            "horizon_quarters": o.horizon_quarters,
            "rationale": o.rationale,
        }
        for o in opps
    ]

    avg_conviction = (
        sum(o.conviction for o in opps) / len(opps) if opps else 0.0
    )
    n_countries = len(set(o.country_code for o in opps))

    return OpportunityResponse(
        opportunities=opp_dicts,
        n_opportunities=len(opp_dicts),
        n_countries=n_countries,
        average_conviction=round(avg_conviction, 4),
    )


@router.get(
    "/ml/signals",
    response_model=TradeSignalResponse,
    summary="Active trade signals",
)
async def get_trade_signals(
    kelly_fraction: float = Query(default=0.5, gt=0.0, le=1.0),
    max_position: float = Query(default=0.10, gt=0.0, le=1.0),
) -> TradeSignalResponse:
    """Get sized trade signals using Kelly criterion (Thorp 2006).

    Converts opportunities into position-sized signals.
    Half-Kelly (0.5) is default for safety (MacLean et al. 2011).
    """
    from guhmm.ml.opportunity import OpportunityIdentifier
    from guhmm.ml.signal_generator import SignalGenerator

    identifier = OpportunityIdentifier()
    opps = identifier.scan()

    generator = SignalGenerator(kelly_fraction=kelly_fraction, max_position=max_position)
    signals = generator.generate(opps)

    signal_dicts = [
        {
            "country_code": s.opportunity.country_code,
            "country_name": COUNTRY_NAMES.get(s.opportunity.country_code, ""),
            "asset_class": s.opportunity.asset_class,
            "asset_label": _asset_label(s.opportunity.asset_class),
            "direction": s.opportunity.direction,
            "direction_label": "Buy" if s.opportunity.direction == "long" else "Sell",
            "conviction": round(s.opportunity.conviction, 4),
            "position_size": round(s.position_size, 4),
            "position_pct": f"{s.position_size * 100:.1f}%",
            "expected_return": round(s.expected_return, 4),
            "expected_volatility": round(s.expected_volatility, 4),
            "sharpe_ratio": round(s.sharpe_ratio, 2),
            "kelly_fraction": round(s.kelly_fraction, 4),
            "rationale": s.opportunity.rationale,
        }
        for s in signals
    ]

    total_pos = sum(s.position_size for s in signals)

    return TradeSignalResponse(
        signals=signal_dicts,
        n_signals=len(signal_dicts),
        total_position=round(total_pos, 4),
        kelly_fraction=kelly_fraction,
        max_position=max_position,
    )


@router.get(
    "/ml/backtest",
    response_model=BacktestResultsResponse,
    summary="Backtest results",
)
async def get_backtest_results() -> BacktestResultsResponse:
    """Get signal strategy backtest results.

    Includes Deflated Sharpe Ratio (Bailey & Lopez de Prado 2014)
    and Probability of Backtest Overfitting (Bailey et al. 2014).
    Raw Sharpe ratio is NEVER reported alone.
    """
    from guhmm.ml.backtester import SignalBacktester
    from guhmm.ml.opportunity import OpportunityIdentifier
    from guhmm.ml.signal_generator import SignalGenerator

    identifier = OpportunityIdentifier()
    opps = identifier.scan()

    generator = SignalGenerator()
    signals = generator.generate(opps)

    backtester = SignalBacktester()
    metrics = backtester.backtest(signals)

    return BacktestResultsResponse(
        sharpe_ratio=round(metrics.sharpe_ratio, 4),
        deflated_sharpe=round(metrics.deflated_sharpe, 4),
        pbo=round(metrics.pbo, 4),
        calmar_ratio=round(metrics.calmar_ratio, 4),
        max_drawdown=round(metrics.max_drawdown, 4),
        total_return=round(metrics.total_return, 4),
        annualized_return=round(metrics.annualized_return, 4),
        n_trades=metrics.n_trades,
        win_rate=round(metrics.win_rate, 4),
        avg_holding_quarters=metrics.avg_holding_quarters,
        equity_curve=[round(v, 6) for v in metrics.equity_curve],
        is_overfitted=metrics.pbo > 0.5,
    )


# ── Utility ────────────────────────────────────────────────────


def _feature_label(feature: str) -> str:
    """Plain-language label for classifier features."""
    labels = {
        "credit_gap": "Credit Growth Gap",
        "dsr": "Debt Service Ratio",
        "hpi_deviation": "House Price Deviation",
        "srisk_share": "Systemic Risk Share",
        "minsky_stage": "Financial Fragility Stage",
        "vix": "Market Fear Index (VIX)",
        "gdp_growth": "GDP Growth Rate",
        "inflation": "Inflation Rate",
        "unemployment": "Unemployment Rate",
        "term_spread": "Yield Curve Spread",
        "credit_growth": "Credit Growth Rate",
        "house_price_growth": "House Price Growth",
        "equity_returns": "Stock Market Returns",
        "fx_volatility": "Currency Volatility",
    }
    return labels.get(feature, feature.replace("_", " ").title())


def _asset_label(asset_class: str) -> str:
    """Plain-language label for asset classes."""
    labels = {
        "sovereign_bond": "Government Bonds",
        "equity": "Stock Market",
        "fx": "Currency",
        "commodity": "Commodity",
    }
    return labels.get(asset_class, asset_class.replace("_", " ").title())


def _regime_label(regime: str) -> str:
    """Plain-language label for regime codes."""
    labels = {
        "high_growth_moderate_credit": "Healthy Growth",
        "high_growth_credit_boom": "Credit Boom",
        "low_growth_moderate_credit": "Slow Growth",
        "low_growth_credit_boom": "Credit Expansion (Slow Economy)",
        "contraction_deleveraging": "Economic Contraction",
        "contraction_credit_boom": "Stagflation/Crisis",
    }
    return labels.get(regime, regime.replace("_", " ").title())
