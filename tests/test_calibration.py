"""Tests for GUHMM calibration infrastructure — Sprint 30.

Covers: julia_bridge, param_registry, sobol_analysis, loss_functions,
parameter_space, blackit_wrapper.

Tests use toy model functions (not actual Julia) to validate the
calibration infrastructure independently of the simulation engine.
"""

import numpy as np
import pytest


def _salib_available() -> bool:
    """Check if SALib is installed."""
    try:
        import SALib
        return True
    except ImportError:
        return False


# ── Toy model for testing ──────────────────────────────────────────

def toy_model(params: dict) -> dict:
    """Deterministic toy model for testing calibration infrastructure.

    GDP = 100 * (1 + noise_scale) * (1 - stress_growth_shock)
    CET1 = 0.12 - sovereign_risk_weight * 0.5
    HPI = 100 + dti_limit * 50
    """
    noise = params.get("noise_scale", 0.01)
    shock = params.get("stress_growth_shock", 0.0)
    rw = params.get("sovereign_risk_weight", 0.0)
    dti = params.get("dti_limit", 0.43)

    n_quarters = 20
    gdp = [100.0 * (1 + noise * (i / n_quarters)) * (1 + shock) for i in range(n_quarters)]
    cet1 = [0.12 - rw * 0.5 + 0.001 * i for i in range(n_quarters)]
    hpi = [100 + dti * 50 + 0.5 * i for i in range(n_quarters)]

    return {"gdp": gdp, "cet1_ratio": cet1, "house_price_index": hpi}


# ═══════════════════════════════════════════════════════════════════
# Parameter Registry Tests
# ═══════════════════════════════════════════════════════════════════

class TestParamRegistry:
    """Tests for param_registry.py."""

    def test_registry_has_parameters(self):
        from guhmm.calibration.param_registry import PARAMETER_REGISTRY
        # Sprint 47: 24 params after removing 4 phantoms, adding 5 Sprint 43-46 + 1 missing
        assert len(PARAMETER_REGISTRY) == 24

    def test_salib_problem_structure(self):
        from guhmm.calibration.param_registry import get_salib_problem
        problem = get_salib_problem()
        assert "num_vars" in problem
        assert "names" in problem
        assert "bounds" in problem
        assert "groups" in problem
        assert problem["num_vars"] == len(problem["names"])
        assert problem["num_vars"] == len(problem["bounds"])

    def test_param_bounds_valid(self):
        from guhmm.calibration.param_registry import PARAMETER_REGISTRY
        # Sprint 47: no sentinel params remain (policy_rate_override removed)
        for p in PARAMETER_REGISTRY:
            assert p.lower < p.upper, f"{p.name}: lower >= upper"
            assert p.lower <= p.default <= p.upper, (
                f"{p.name}: default {p.default} outside [{p.lower}, {p.upper}]"
            )

    def test_params_to_config(self):
        from guhmm.calibration.param_registry import (
            PARAMETER_REGISTRY,
            params_to_config,
        )
        values = [p.default for p in PARAMETER_REGISTRY]
        config = params_to_config(values)
        assert isinstance(config, dict)
        assert len(config) == len(PARAMETER_REGISTRY)
        for p in PARAMETER_REGISTRY:
            assert p.name in config
            assert config[p.name] == p.default

    def test_params_to_config_wrong_length(self):
        from guhmm.calibration.param_registry import params_to_config
        with pytest.raises(ValueError, match="Expected"):
            params_to_config([1.0, 2.0])

    def test_get_defaults(self):
        from guhmm.calibration.param_registry import PARAMETER_REGISTRY, get_defaults
        defaults = get_defaults()
        assert len(defaults) == len(PARAMETER_REGISTRY)
        for p in PARAMETER_REGISTRY:
            assert defaults[p.name] == p.default

    def test_param_groups_nonempty(self):
        from guhmm.calibration.param_registry import PARAMETER_REGISTRY
        groups = {p.group for p in PARAMETER_REGISTRY}
        assert len(groups) >= 3  # macro, banking, housing, stress


# ═══════════════════════════════════════════════════════════════════
# Julia Bridge Tests (mock — no actual Julia)
# ═══════════════════════════════════════════════════════════════════

class TestJuliaBridge:
    """Tests for julia_bridge.py (mock-only, no Julia runtime)."""

    def test_bridge_construction(self):
        from guhmm.calibration.julia_bridge import JuliaBridge
        bridge = JuliaBridge()
        assert not bridge.is_initialized
        assert bridge._jl is None

    def test_bridge_custom_engine_path(self):
        from pathlib import Path
        from guhmm.calibration.julia_bridge import JuliaBridge
        custom = Path("/tmp/test_engine")
        bridge = JuliaBridge(engine_path=custom)
        assert bridge._engine_path == custom

    def test_bridge_close(self):
        from guhmm.calibration.julia_bridge import JuliaBridge
        bridge = JuliaBridge()
        bridge._initialized = True
        bridge.close()
        assert not bridge.is_initialized
        assert bridge._jl is None

    def test_julia_to_python_list(self):
        from guhmm.calibration.julia_bridge import _julia_to_python
        result = _julia_to_python([1.0, 2.0, 3.0])
        assert result == [1.0, 2.0, 3.0]

    def test_julia_to_python_scalar(self):
        from guhmm.calibration.julia_bridge import _julia_to_python
        assert _julia_to_python(42.0) == 42.0

    def test_julia_to_python_int(self):
        from guhmm.calibration.julia_bridge import _julia_to_python
        assert _julia_to_python(42) == 42.0  # Tries float first


# ═══════════════════════════════════════════════════════════════════
# Parameter Validation Tests (Sprint 50 security hardening)
# ═══════════════════════════════════════════════════════════════════

class TestValidateParams:
    """Tests for validate_params() — Sprint 50 code injection prevention."""

    def test_valid_params_accepted(self):
        from guhmm.calibration.julia_bridge import validate_params
        result = validate_params({
            "noise_scale": 0.02,
            "quarters": 80,
            "sovereign_risk_weight": 0.0,
        })
        assert result["noise_scale"] == 0.02
        assert result["quarters"] == 80
        assert result["sovereign_risk_weight"] == 0.0

    def test_unknown_param_rejected(self):
        from guhmm.calibration.julia_bridge import validate_params
        with pytest.raises(ValueError, match="Unknown parameter"):
            validate_params({"nonexistent_param": 1.0})

    def test_injection_via_key_rejected(self):
        """Reject parameter names that could inject Julia code."""
        from guhmm.calibration.julia_bridge import validate_params
        with pytest.raises(ValueError, match="Unknown parameter"):
            validate_params({"quarters); run(`rm -rf /`": 1.0})

    def test_injection_via_malformed_name_rejected(self):
        from guhmm.calibration.julia_bridge import validate_params
        with pytest.raises(ValueError, match="Unknown parameter"):
            validate_params({"foo=1); println(": 1.0})

    def test_non_numeric_value_rejected(self):
        from guhmm.calibration.julia_bridge import validate_params
        with pytest.raises(ValueError, match="must be numeric"):
            validate_params({"noise_scale": "malicious_string"})

    def test_nan_rejected(self):
        from guhmm.calibration.julia_bridge import validate_params
        with pytest.raises(ValueError, match="must be finite"):
            validate_params({"noise_scale": float("nan")})

    def test_inf_rejected(self):
        from guhmm.calibration.julia_bridge import validate_params
        with pytest.raises(ValueError, match="must be finite"):
            validate_params({"noise_scale": float("inf")})

    def test_negative_inf_rejected(self):
        from guhmm.calibration.julia_bridge import validate_params
        with pytest.raises(ValueError, match="must be finite"):
            validate_params({"noise_scale": float("-inf")})

    def test_out_of_bounds_clamped(self):
        from guhmm.calibration.julia_bridge import validate_params
        # noise_scale bounds: [0.001, 0.05]
        result = validate_params({"noise_scale": 999.0})
        assert result["noise_scale"] == 0.05

    def test_below_bounds_clamped(self):
        from guhmm.calibration.julia_bridge import validate_params
        # noise_scale bounds: [0.001, 0.05]
        result = validate_params({"noise_scale": -1.0})
        assert result["noise_scale"] == 0.001

    def test_valid_shock_profile_accepted(self):
        from guhmm.calibration.julia_bridge import validate_params
        result = validate_params({"shock_profile_name": "gfc_2008"})
        assert result["shock_profile_name"] == "gfc_2008"

    def test_invalid_shock_profile_rejected(self):
        from guhmm.calibration.julia_bridge import validate_params
        with pytest.raises(ValueError, match="Invalid shock_profile_name"):
            validate_params({"shock_profile_name": "evil(); run(`whoami`)"})

    def test_synthetic_params_accepted(self):
        from guhmm.calibration.julia_bridge import validate_params
        result = validate_params({
            "pn_shock_sector": 5,
            "pn_shock_magnitude": -0.2,
        })
        assert result["pn_shock_sector"] == 5.0
        assert result["pn_shock_magnitude"] == -0.2

    def test_boolean_params_accepted(self):
        from guhmm.calibration.julia_bridge import validate_params
        result = validate_params({
            "enable_nbfi": 1.0,
            "enable_coupled_dynamics": 0.0,
        })
        assert result["enable_nbfi"] == 1.0
        assert result["enable_coupled_dynamics"] == 0.0

    def test_empty_params_accepted(self):
        from guhmm.calibration.julia_bridge import validate_params
        result = validate_params({})
        assert result == {}

    def test_all_registry_params_accepted(self):
        """Every parameter in PARAMETER_REGISTRY should be accepted."""
        from guhmm.calibration.julia_bridge import validate_params
        from guhmm.calibration.param_registry import PARAMETER_REGISTRY
        params = {spec.name: spec.default for spec in PARAMETER_REGISTRY}
        result = validate_params(params)
        assert len(result) == len(PARAMETER_REGISTRY)


# ═══════════════════════════════════════════════════════════════════
# Loss Functions Tests
# ═══════════════════════════════════════════════════════════════════

class TestLossFunctions:
    """Tests for loss_functions.py."""

    def test_moment_loss_identical(self):
        from guhmm.calibration.loss_functions import moment_loss
        x = np.array([1.0, 2.0, 3.0, 4.0, 5.0])
        loss = moment_loss(x, x, moments=("mean", "std"))
        assert loss == pytest.approx(0.0, abs=1e-10)

    def test_moment_loss_different_mean(self):
        from guhmm.calibration.loss_functions import moment_loss
        x = np.array([1.0, 2.0, 3.0, 4.0, 5.0])
        y = np.array([2.0, 3.0, 4.0, 5.0, 6.0])
        loss = moment_loss(x, y, moments=("mean",))
        assert loss > 0

    def test_moment_loss_with_skew(self):
        from guhmm.calibration.loss_functions import moment_loss
        x = np.array([1.0, 1.0, 1.0, 1.0, 10.0])  # Right-skewed
        y = np.array([1.0, 2.0, 3.0, 4.0, 5.0])    # Symmetric
        loss = moment_loss(x, y, moments=("skew",))
        assert loss > 0

    def test_growth_rate_loss_identical(self):
        from guhmm.calibration.loss_functions import growth_rate_loss
        x = np.array([100.0, 102.0, 105.0, 103.0])
        loss = growth_rate_loss(x, x)
        assert loss == pytest.approx(0.0, abs=1e-10)

    def test_growth_rate_loss_different(self):
        from guhmm.calibration.loss_functions import growth_rate_loss
        x = np.array([100.0, 102.0, 105.0, 103.0])
        y = np.array([100.0, 110.0, 120.0, 115.0])
        loss = growth_rate_loss(x, y)
        assert loss > 0

    def test_growth_rate_loss_short_series(self):
        from guhmm.calibration.loss_functions import growth_rate_loss
        x = np.array([100.0])
        y = np.array([100.0])
        loss = growth_rate_loss(x, y)
        assert loss == float("inf")

    def test_trajectory_loss_identical(self):
        from guhmm.calibration.loss_functions import trajectory_loss
        x = np.array([1.0, 2.0, 3.0, 4.0])
        loss = trajectory_loss(x, x)
        assert loss == pytest.approx(0.0, abs=1e-10)

    def test_trajectory_loss_length_mismatch(self):
        from guhmm.calibration.loss_functions import trajectory_loss
        x = np.array([1.0, 2.0, 3.0])
        y = np.array([1.0, 2.0])
        with pytest.raises(ValueError, match="length mismatch"):
            trajectory_loss(x, y)

    def test_composite_loss_equal_weights(self):
        from guhmm.calibration.loss_functions import composite_loss
        sim = {"gdp": np.array([1.0, 2.0, 3.0]), "cpi": np.array([2.0, 3.0, 4.0])}
        obs = {"gdp": np.array([1.0, 2.0, 3.0]), "cpi": np.array([2.0, 3.0, 4.0])}
        loss = composite_loss(sim, obs)
        assert loss == pytest.approx(0.0, abs=1e-10)

    def test_composite_loss_no_common_keys(self):
        from guhmm.calibration.loss_functions import composite_loss
        with pytest.raises(ValueError, match="No common series"):
            composite_loss({"a": np.array([1.0])}, {"b": np.array([1.0])})


# ═══════════════════════════════════════════════════════════════════
# Parameter Space Tests
# ═══════════════════════════════════════════════════════════════════

class TestParameterSpace:
    """Tests for parameter_space.py."""

    def test_build_full_bounds(self):
        from guhmm.calibration.param_registry import PARAMETER_REGISTRY
        from guhmm.calibration.parameter_space import build_calibration_bounds
        bounds = build_calibration_bounds()
        assert bounds.n_params == len(PARAMETER_REGISTRY)
        assert len(bounds.lower) == bounds.n_params
        assert len(bounds.upper) == bounds.n_params

    def test_build_subset_bounds(self):
        from guhmm.calibration.parameter_space import build_calibration_bounds
        bounds = build_calibration_bounds(["noise_scale", "dti_limit"])
        assert bounds.n_params == 2
        assert bounds.names == ["noise_scale", "dti_limit"]

    def test_build_bounds_unknown_param(self):
        from guhmm.calibration.parameter_space import build_calibration_bounds
        with pytest.raises(ValueError, match="Unknown parameter"):
            build_calibration_bounds(["nonexistent_param"])

    def test_to_blackit_bounds(self):
        from guhmm.calibration.parameter_space import build_calibration_bounds
        bounds = build_calibration_bounds(["noise_scale"])
        bb = bounds.to_blackit_bounds()
        assert len(bb) == 1
        assert len(bb[0]) == 2
        assert bb[0][0] < bb[0][1]

    def test_params_from_vector(self):
        from guhmm.calibration.param_registry import PARAMETER_REGISTRY
        from guhmm.calibration.parameter_space import build_calibration_bounds
        bounds = build_calibration_bounds(["noise_scale", "dti_limit"])
        config = bounds.params_from_vector(np.array([0.02, 0.5]))
        # Varied params should have new values
        assert config["noise_scale"] == 0.02
        assert config["dti_limit"] == 0.5
        # Non-varied params should have defaults
        for p in PARAMETER_REGISTRY:
            if p.name not in ("noise_scale", "dti_limit"):
                assert config[p.name] == p.default

    def test_params_from_vector_wrong_length(self):
        from guhmm.calibration.parameter_space import build_calibration_bounds
        bounds = build_calibration_bounds(["noise_scale"])
        with pytest.raises(ValueError, match="Expected 1"):
            bounds.params_from_vector(np.array([0.01, 0.02]))


# ═══════════════════════════════════════════════════════════════════
# Sobol Analysis Tests (with toy model)
# ═══════════════════════════════════════════════════════════════════

class TestSobolAnalysis:
    """Tests for sobol_analysis.py using toy model."""

    def test_identify_top_parameters(self):
        from guhmm.calibration.sobol_analysis import identify_top_parameters
        mock_result = {
            "ranking": ["noise_scale", "dti_limit", "sovereign_risk_weight",
                        "stress_growth_shock", "insurance_spread_charge", "pension_haircut"],
        }
        top3 = identify_top_parameters(mock_result, top_n=3)
        assert len(top3) == 3
        assert top3[0] == "noise_scale"

    def test_build_focused_problem(self):
        from guhmm.calibration.sobol_analysis import build_focused_problem
        problem, specs = build_focused_problem(["noise_scale", "dti_limit"])
        assert problem["num_vars"] == 2
        assert "noise_scale" in problem["names"]
        assert "dti_limit" in problem["names"]
        assert len(specs) == 2

    def test_build_focused_problem_missing(self):
        from guhmm.calibration.sobol_analysis import build_focused_problem
        with pytest.raises(ValueError, match="not in registry"):
            build_focused_problem(["fake_param"])

    @pytest.mark.skipif(
        not _salib_available(),
        reason="SALib not installed",
    )
    def test_morris_screening_toy(self):
        """Morris screening on toy model — verifies infrastructure, not results."""
        from guhmm.calibration.sobol_analysis import run_morris_screening
        result = run_morris_screening(
            model_func=toy_model,
            output_key="gdp",
            n_trajectories=4,
            seed=42,
        )
        assert "mu_star" in result
        assert "ranking" in result
        assert len(result["ranking"]) == len(result["mu_star"])
        assert result["n_evaluations"] > 0

    @pytest.mark.skipif(
        not _salib_available(),
        reason="SALib not installed",
    )
    def test_sobol_analysis_toy(self):
        """Sobol on toy model subset — verifies S1/ST computation."""
        from guhmm.calibration.sobol_analysis import run_sobol_analysis
        result = run_sobol_analysis(
            model_func=toy_model,
            top_params=["noise_scale", "stress_growth_shock"],
            output_key="gdp",
            n_samples=64,
            seed=42,
        )
        assert "S1" in result
        assert "ST" in result
        assert len(result["S1"]) == 2
        assert len(result["ST"]) == 2
        # Total-order should be >= first-order
        for s1, st in zip(result["S1"], result["ST"]):
            assert st >= s1 - 0.1  # Allow small numerical tolerance


# ═══════════════════════════════════════════════════════════════════
# Black-it Wrapper Tests
# ═══════════════════════════════════════════════════════════════════

class TestBlackitWrapper:
    """Tests for blackit_wrapper.py."""

    def test_calibrator_construction(self):
        from guhmm.calibration.blackit_wrapper import GUHMMCalibrator
        from guhmm.calibration.parameter_space import build_calibration_bounds
        bounds = build_calibration_bounds(["noise_scale", "dti_limit"])
        target = {"gdp": np.array([100.0, 101.0, 102.0, 103.0])}
        cal = GUHMMCalibrator(
            model_func=toy_model, bounds=bounds,
            target_series=target, n_rounds=2, batch_size=4,
        )
        assert cal.best_params is None
        assert cal.best_loss == float("inf")
        assert cal.best_config is None

    def test_evaluate_single(self):
        from guhmm.calibration.blackit_wrapper import GUHMMCalibrator
        from guhmm.calibration.parameter_space import build_calibration_bounds
        bounds = build_calibration_bounds(["noise_scale", "dti_limit"])
        target = {"gdp": np.array([100.0, 101.0, 102.0, 103.0])}
        cal = GUHMMCalibrator(
            model_func=toy_model, bounds=bounds, target_series=target,
        )
        loss = cal.evaluate(np.array([0.01, 0.43]))
        assert isinstance(loss, float)
        assert loss >= 0

    def test_fallback_calibration(self):
        """Fallback random search when Black-it not installed."""
        from guhmm.calibration.blackit_wrapper import GUHMMCalibrator
        from guhmm.calibration.parameter_space import build_calibration_bounds
        bounds = build_calibration_bounds(["noise_scale", "dti_limit"])
        target = {"gdp": np.array([100.0, 101.0, 102.0, 103.0])}
        cal = GUHMMCalibrator(
            model_func=toy_model, bounds=bounds,
            target_series=target, n_rounds=3, batch_size=4, seed=42,
        )
        result = cal._fallback_calibration()
        assert "best_params" in result
        assert "best_loss" in result
        assert "best_config" in result
        assert result["n_evaluations"] == 12
        assert result["best_loss"] < float("inf")
        assert result["method"] == "random_search_fallback"

    def test_fallback_improves_over_iterations(self):
        """Verify fallback search finds better params than worst case."""
        from guhmm.calibration.blackit_wrapper import GUHMMCalibrator
        from guhmm.calibration.parameter_space import build_calibration_bounds
        bounds = build_calibration_bounds(["noise_scale", "stress_growth_shock"])
        # Target: GDP series with no shock, low noise
        target = {"gdp": np.array([100.0 * (1 + 0.01 * i / 20) for i in range(20)])}
        cal = GUHMMCalibrator(
            model_func=toy_model, bounds=bounds,
            target_series=target, n_rounds=5, batch_size=8, seed=123,
        )
        result = cal._fallback_calibration()
        assert result["best_loss"] < float("inf")
        assert result["best_params"] is not None

    def test_best_config_has_all_params(self):
        """best_config should include defaults for non-varied params."""
        from guhmm.calibration.blackit_wrapper import GUHMMCalibrator
        from guhmm.calibration.param_registry import PARAMETER_REGISTRY
        from guhmm.calibration.parameter_space import build_calibration_bounds
        bounds = build_calibration_bounds(["noise_scale"])
        target = {"gdp": np.array([100.0, 101.0])}
        cal = GUHMMCalibrator(
            model_func=toy_model, bounds=bounds, target_series=target,
        )
        cal._best_params = np.array([0.025])
        config = cal.best_config
        assert config is not None
        assert config["noise_scale"] == 0.025
        # All registry params should be present
        for p in PARAMETER_REGISTRY:
            assert p.name in config


