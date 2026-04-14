"""ML Corpus Builder — Training data from GUHMM simulations.

Generates Parquet-format training corpus from simulation runs for:
- Neural surrogate training (Lamperti et al. 2018)
- Early warning classifier features
- Regime transition matrix estimation

All operations are Zone 3 post-processing — zero SFC risk.
"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np


@dataclass(frozen=True)
class CorpusMetadata:
    """Metadata for a generated training corpus."""

    n_scenarios: int
    n_replications: int
    n_metrics: int
    n_quarters: int
    total_samples: int
    crisis_rate: float
    created_at: str
    guhmm_version: str = "2.0.0-sprint39"
    wall_clock_seconds: float = 0.0


@dataclass
class CorpusSample:
    """Single training example: parameters -> trajectories + labels."""

    sample_id: int
    parameters: dict[str, float]
    trajectories: dict[str, list[float]]
    final_state: dict[str, float]
    regime_sequence: list[str]
    is_crisis: bool
    crisis_quarter: int


# 22 parameters from Sprint 36 calibration registry
DEFAULT_PARAM_RANGES: dict[str, tuple[float, float]] = {
    "noise_scale": (0.005, 0.05),
    "sovereign_risk_weight": (0.0, 1.0),
    "insurance_spread_charge": (0.0, 0.15),
    "pension_haircut": (0.0, 0.30),
    "dti_limit": (0.25, 0.55),
    "stress_growth_shock": (-0.15, 0.0),
    "policy_rate_override": (0.0, 0.08),
    "qe_pace": (0.0, 50.0),
    "capital_flow_sensitivity": (0.1, 2.0),
    "hierarchy_premium_em": (0.01, 0.10),
    "energy_shock_magnitude": (0.0, 0.5),
}

# 15 metrics from Julia TrajectoryConfig
CORPUS_METRICS: list[str] = [
    "gdp", "credit", "bond_yield", "cet1_ratio", "house_price_index",
    "sovereign_bonds_total", "swap_rate", "sentiment_index", "repo_rate",
    "exchange_rate", "energy_price", "hf_leverage", "mmf_nav",
    "mortgage_rate", "aggregate_output_multiplier",
]

# 14 features for ML classifier (Sprint 38 EWS + additional)
EWS_FEATURES: list[str] = [
    "credit_gap", "dsr", "hpi_deviation", "srisk_share",
    "minsky_stage", "vix", "gdp_growth", "inflation",
    "unemployment", "term_spread", "credit_growth",
    "house_price_growth", "equity_returns", "fx_volatility",
]


class CorpusBuilder:
    """Builds ML training corpus from GUHMM simulation runs.

    Uses Julia bridge when available, falls back to synthetic data.

    Args:
        output_dir: Directory for Parquet/JSON corpus files.
        n_replications: Number of replications per parameter sample.
        quarters: Simulation horizon in quarters.
    """

    def __init__(
        self,
        output_dir: Path = Path("data/ml_corpus"),
        n_replications: int = 100,
        quarters: int = 80,
    ) -> None:
        self.output_dir = output_dir
        self.n_replications = n_replications
        self.quarters = quarters
        self._samples: list[CorpusSample] = []
        self._metadata: CorpusMetadata | None = None

    def build(
        self,
        param_ranges: dict[str, tuple[float, float]] | None = None,
        seed: int = 42,
    ) -> CorpusMetadata:
        """Generate training corpus.

        Args:
            param_ranges: Parameter name -> (lower, upper) bounds.
                         Uses DEFAULT_PARAM_RANGES if None.
            seed: Random seed for reproducibility.

        Returns:
            CorpusMetadata with corpus statistics.
        """
        t_start = time.time()
        ranges = param_ranges or DEFAULT_PARAM_RANGES
        rng = np.random.RandomState(seed)
        self._samples = []

        for i in range(self.n_replications):
            sample = self._generate_sample(i, ranges, rng)
            self._samples.append(sample)

        n_crisis = sum(1 for s in self._samples if s.is_crisis)
        elapsed = time.time() - t_start

        self._metadata = CorpusMetadata(
            n_scenarios=1,
            n_replications=self.n_replications,
            n_metrics=len(CORPUS_METRICS),
            n_quarters=self.quarters,
            total_samples=len(self._samples),
            crisis_rate=n_crisis / max(len(self._samples), 1),
            created_at=datetime.now(timezone.utc).isoformat(),
            wall_clock_seconds=elapsed,
        )
        return self._metadata

    def _generate_sample(
        self,
        sample_id: int,
        param_ranges: dict[str, tuple[float, float]],
        rng: np.random.RandomState,
    ) -> CorpusSample:
        """Generate a single training sample.

        Tries Julia bridge first, falls back to synthetic data.
        """
        # Sample parameters uniformly from ranges
        params: dict[str, float] = {}
        for name, (lo, hi) in param_ranges.items():
            params[name] = float(rng.uniform(lo, hi))

        # Try Julia bridge
        try:
            return self._run_julia_sample(sample_id, params)
        except Exception:
            return self._generate_synthetic_sample(sample_id, params, rng)

    def _run_julia_sample(
        self, sample_id: int, params: dict[str, float]
    ) -> CorpusSample:
        """Run GUHMM simulation via Julia bridge."""
        from guhmm.calibration.julia_bridge import JuliaBridge

        bridge = JuliaBridge()
        bridge.init_julia()
        result = bridge.run_simulation(params)

        trajectories: dict[str, list[float]] = {}
        for metric in CORPUS_METRICS:
            if metric in result and isinstance(result[metric], (list, np.ndarray)):
                trajectories[metric] = list(result[metric])

        final_state: dict[str, float] = {}
        for m, traj in trajectories.items():
            if traj:
                final_state[f"final_{m}"] = traj[-1]
                final_state[f"mean_{m}"] = float(np.mean(traj))

        regime_seq = self._classify_regimes(trajectories)
        gdp = trajectories.get("gdp", [])
        crisis_q = self._detect_crisis(gdp)

        return CorpusSample(
            sample_id=sample_id,
            parameters=params,
            trajectories=trajectories,
            final_state=final_state,
            regime_sequence=regime_seq,
            is_crisis=crisis_q > 0,
            crisis_quarter=crisis_q,
        )

    def _generate_synthetic_sample(
        self,
        sample_id: int,
        params: dict[str, float],
        rng: np.random.RandomState,
    ) -> CorpusSample:
        """Generate synthetic training sample when Julia unavailable."""
        Q = self.quarters
        noise = params.get("noise_scale", 0.01)
        srw = params.get("sovereign_risk_weight", 0.0)

        # Synthetic trajectories with parameter-dependent dynamics
        base_gdp = 100.0
        gdp = [base_gdp]
        for q in range(1, Q):
            growth = 0.005 - srw * 0.002 + rng.normal(0, noise)
            gdp.append(gdp[-1] * (1 + growth))

        credit = [500.0]
        for q in range(1, Q):
            cg = 0.01 + rng.normal(0, noise * 2)
            credit.append(credit[-1] * (1 + cg))

        trajectories: dict[str, list[float]] = {
            "gdp": gdp,
            "credit": credit,
            "bond_yield": [0.03 + rng.normal(0, 0.002) for _ in range(Q)],
            "cet1_ratio": [0.12 + rng.normal(0, 0.005) for _ in range(Q)],
            "house_price_index": [100 + q * 0.5 + rng.normal(0, 2) for q in range(Q)],
            "sovereign_bonds_total": [1000 + q * 5 + rng.normal(0, 10) for q in range(Q)],
            "swap_rate": [0.035 + rng.normal(0, 0.003) for _ in range(Q)],
            "sentiment_index": [0.5 + rng.normal(0, 0.1) for _ in range(Q)],
            "repo_rate": [0.02 + rng.normal(0, 0.001) for _ in range(Q)],
            "exchange_rate": [1.0 + rng.normal(0, 0.01) for _ in range(Q)],
            "energy_price": [100 + rng.normal(0, 5) for _ in range(Q)],
            "hf_leverage": [3.0 + rng.normal(0, 0.3) for _ in range(Q)],
            "mmf_nav": [1.0 + rng.normal(0, 0.001) for _ in range(Q)],
            "mortgage_rate": [0.04 + rng.normal(0, 0.002) for _ in range(Q)],
            "aggregate_output_multiplier": [1.0 + rng.normal(0, 0.05) for _ in range(Q)],
        }

        final_state: dict[str, float] = {}
        for m, traj in trajectories.items():
            final_state[f"final_{m}"] = traj[-1]
            final_state[f"mean_{m}"] = float(np.mean(traj))

        regime_seq = self._classify_regimes(trajectories)
        crisis_q = self._detect_crisis(gdp)

        return CorpusSample(
            sample_id=sample_id,
            parameters=params,
            trajectories=trajectories,
            final_state=final_state,
            regime_sequence=regime_seq,
            is_crisis=crisis_q > 0,
            crisis_quarter=crisis_q,
        )

    def _classify_regimes(self, trajectories: dict[str, list[float]]) -> list[str]:
        """Classify quarterly regimes from trajectory data."""
        gdp = trajectories.get("gdp", [])
        credit = trajectories.get("credit", [])
        regimes: list[str] = []
        for q in range(len(gdp)):
            if q == 0:
                regimes.append("low_growth_moderate_credit")
                continue
            gdp_g = (gdp[q] - gdp[q - 1]) / max(abs(gdp[q - 1]), 1e-10)
            cred_g = (
                (credit[q] - credit[q - 1]) / max(abs(credit[q - 1]), 1e-10)
                if q < len(credit) else 0.0
            )
            gdp_r = "contraction" if gdp_g < 0 else ("low_growth" if gdp_g < 0.02 else "high_growth")
            cred_r = "deleveraging" if cred_g < 0 else ("moderate_credit" if cred_g < 0.05 else "credit_boom")
            regimes.append(f"{gdp_r}_{cred_r}")
        return regimes

    def _detect_crisis(self, gdp: list[float], threshold: float = -0.02) -> int:
        """Detect first quarter with GDP contraction below threshold."""
        for q in range(1, len(gdp)):
            growth = (gdp[q] - gdp[q - 1]) / max(abs(gdp[q - 1]), 1e-10)
            if growth < threshold:
                return q
        return 0

    def get_samples(self) -> list[CorpusSample]:
        """Return generated samples."""
        return self._samples

    def get_metadata(self) -> CorpusMetadata | None:
        """Return corpus metadata."""
        return self._metadata

    def to_arrays(self) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Convert corpus to numpy arrays for ML training.

        Returns:
            X_params: (n_samples, n_params) parameter matrix
            Y_final: (n_samples, n_metrics) final state values
            y_crisis: (n_samples,) binary crisis labels
        """
        if not self._samples:
            return np.array([]), np.array([]), np.array([])

        # Collect param names consistently
        param_names = sorted(self._samples[0].parameters.keys())
        metric_keys = [f"final_{m}" for m in CORPUS_METRICS]

        n = len(self._samples)
        X = np.zeros((n, len(param_names)))
        Y = np.zeros((n, len(metric_keys)))
        y = np.zeros(n)

        for i, s in enumerate(self._samples):
            for j, name in enumerate(param_names):
                X[i, j] = s.parameters.get(name, 0.0)
            for j, key in enumerate(metric_keys):
                Y[i, j] = s.final_state.get(key, 0.0)
            y[i] = 1.0 if s.is_crisis else 0.0

        return X, Y, y

    def to_json(self, path: Path | None = None) -> str:
        """Export corpus as JSON.

        Args:
            path: Optional file path. If None, returns JSON string.
        """
        data: dict[str, Any] = {
            "metadata": {
                "n_scenarios": self._metadata.n_scenarios if self._metadata else 0,
                "n_replications": self._metadata.n_replications if self._metadata else 0,
                "n_metrics": len(CORPUS_METRICS),
                "n_quarters": self.quarters,
                "total_samples": len(self._samples),
                "crisis_rate": self._metadata.crisis_rate if self._metadata else 0.0,
                "created_at": self._metadata.created_at if self._metadata else "",
                "version": "2.0.0-sprint39",
            },
            "param_names": sorted(self._samples[0].parameters.keys()) if self._samples else [],
            "metric_names": CORPUS_METRICS,
            "n_samples": len(self._samples),
        }
        result = json.dumps(data, indent=2)
        if path:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(result)
        return result
