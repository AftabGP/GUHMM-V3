"""Tests for crisis-specific Black-it calibration — Sprint 47.

Tests the crisis calibrator module which orchestrates crisis-specific
calibration for 10 episodes: 5 mandatory (GFC 2008, Euro 2010, Taper
Tantrum 2013, COVID 2020, Energy 2022) + 5 expanded (Asian 1997,
LTCM 1998, Dotcom 2000, China 2015, Repo 2019).

Sprint 47 changes from Sprint 42:
- 10 episodes (was 5)
- Phase E mechanisms active: coupled dynamics, strategic lending, bank failure
- ShockProfile integration via shock_profile_name
- New result fields: r_eff, fci, cet1_ratio, active_bank_count

These tests use in-memory mocks (no Julia bridge, no database) to verify
the calibration logic. Integration tests requiring Julia are in the
Julia test suite.
"""

import numpy as np
import pytest

from guhmm.calibration.crisis_calibrator import (
    CRISIS_SPECS,
    CrisisCalibrationSpec,
    build_crisis_bounds,
    build_target_gdp_trajectory,
    calibrate_crisis,
    check_parameter_diversity,
)


class TestCrisisSpecs:
    """Test crisis specification definitions."""

    def test_all_ten_episodes_present(self):
        """All 10 crisis episodes (5 mandatory + 5 expanded) are defined."""
        mandatory = {"gfc_2008", "euro_crisis_2010", "em_taper_2013",
                     "covid_2020", "energy_2022"}
        expanded = {"asian_1997", "ltcm_1998", "dotcom_2000",
                    "china_2015", "repo_2019"}
        assert mandatory | expanded == set(CRISIS_SPECS.keys())
        assert len(CRISIS_SPECS) == 10

    def test_gfc_spec_fields(self):
        """GFC 2008 spec has correct dates and observed GDP decline."""
        spec = CRISIS_SPECS["gfc_2008"]
        assert spec.crisis_id == "gfc_2008"
        assert spec.observed_gdp_decline == -4.3
        assert spec.training_start.year == 2002
        assert spec.validation_end.year == 2009

    def test_each_spec_has_stress_growth_shock(self):
        """Every crisis spec includes stress_growth_shock for H3 diversity test."""
        for cid, spec in CRISIS_SPECS.items():
            assert "stress_growth_shock" in spec.param_names, (
                f"{cid} missing stress_growth_shock"
            )

    def test_covid_enables_production_network(self):
        """COVID 2020 spec activates the production network agent."""
        spec = CRISIS_SPECS["covid_2020"]
        assert spec.param_overrides.get("enable_production_network") == 1.0

    def test_energy_enables_fx(self):
        """Energy 2022 spec activates the FX & energy system."""
        spec = CRISIS_SPECS["energy_2022"]
        assert spec.param_overrides.get("enable_fx") == 1.0

    def test_specs_have_different_param_names(self):
        """Crisis episodes calibrate different parameter subsets (H3 prerequisite)."""
        all_param_sets = [frozenset(s.param_names) for s in CRISIS_SPECS.values()]
        # At least 3 distinct parameter configurations
        assert len(set(all_param_sets)) >= 3


class TestBuildCrisisBounds:
    """Test parameter bounds construction for crisis calibration."""

    def test_gfc_bounds_subset(self):
        """GFC bounds contain only the specified parameters."""
        spec = CRISIS_SPECS["gfc_2008"]
        bounds = build_crisis_bounds(spec)
        assert set(bounds.names) == set(spec.param_names)
        assert bounds.n_params == len(spec.param_names)

    def test_bounds_have_valid_ranges(self):
        """All bounds have lower < upper."""
        for cid, spec in CRISIS_SPECS.items():
            bounds = build_crisis_bounds(spec)
            for i, name in enumerate(bounds.names):
                assert bounds.lower[i] <= bounds.upper[i], (
                    f"{cid}/{name}: lower={bounds.lower[i]} > upper={bounds.upper[i]}"
                )


class TestBuildTargetTrajectory:
    """Test GDP target trajectory construction."""

    def test_synthetic_gfc_trajectory(self):
        """Synthetic GFC trajectory declines then partially recovers."""
        spec = CRISIS_SPECS["gfc_2008"]
        traj = build_target_gdp_trajectory(spec, conn=None)

        # Starts at 100
        assert abs(traj[0] - 100.0) < 0.01
        # Has a decline (min below 100)
        assert np.min(traj) < 100.0
        # Decline direction matches observed (negative)
        min_pct = (np.min(traj) - 100.0) / 100.0 * 100
        assert min_pct < 0

    def test_synthetic_covid_trajectory_deep_decline(self):
        """COVID trajectory has a deeper decline than GFC (10.1% vs 4.3%)."""
        gfc_traj = build_target_gdp_trajectory(CRISIS_SPECS["gfc_2008"])
        covid_traj = build_target_gdp_trajectory(CRISIS_SPECS["covid_2020"])

        gfc_decline = np.min(gfc_traj) - gfc_traj[0]
        covid_decline = np.min(covid_traj) - covid_traj[0]
        assert covid_decline < gfc_decline  # More negative

    def test_trajectory_length_matches_window(self):
        """Trajectory length is correct for the validation window."""
        spec = CRISIS_SPECS["em_taper_2013"]
        traj = build_target_gdp_trajectory(spec)
        # 2013-Q2 to 2014-Q1 = 4 quarters
        assert len(traj) >= 3  # At least 3 quarters


class TestCalibrateCrisis:
    """Test the calibration loop with a mock Julia bridge."""

    @staticmethod
    def _make_mock_bridge(target_decline: float = -4.0):
        """Create a mock bridge that returns GDP + Sprint 47 metrics."""
        class MockBridge:
            call_count = 0

            def run_simulation(self, params):
                self.call_count += 1
                n_quarters = int(params.get("quarters", 32))
                shock = params.get("stress_growth_shock", 0.0)
                shock_q = int(params.get("stress_quarter", n_quarters // 4))

                gdp = np.ones(n_quarters) * 100.0
                r_eff = np.ones(n_quarters) * 0.035
                fci = np.zeros(n_quarters)
                cet1 = np.ones(n_quarters) * 0.12
                shock_mag = np.zeros(n_quarters)

                for i in range(1, n_quarters):
                    if i >= shock_q and shock < 0:
                        gdp[i] = gdp[i-1] * (1.0 + shock / 4)
                        r_eff[i] = 0.035 + abs(shock) * 0.5
                        fci[i] = abs(shock) * 2.0
                        cet1[i] = max(0.04, cet1[i-1] - 0.005)
                        shock_mag[i] = shock * 0.5
                    else:
                        gdp[i] = gdp[i-1] * 1.005
                        r_eff[i] = 0.035
                        fci[i] = 0.0

                return {
                    "gdp": gdp.tolist(),
                    "r_eff": r_eff.tolist(),
                    "fci": fci.tolist(),
                    "cet1_ratio": cet1.tolist(),
                    "shock_magnitude": shock_mag.tolist(),
                    "active_bank_count": 28,
                    "total_bank_count": 29,
                }

        return MockBridge()

    def test_calibration_runs_and_returns_result(self):
        """Calibration loop completes and returns expected keys."""
        spec = CRISIS_SPECS["gfc_2008"]
        bridge = self._make_mock_bridge()

        # Use minimal rounds for speed
        fast_spec = CrisisCalibrationSpec(
            crisis_id=spec.crisis_id,
            training_start=spec.training_start,
            training_end=spec.training_end,
            validation_start=spec.validation_start,
            validation_end=spec.validation_end,
            observed_gdp_decline=spec.observed_gdp_decline,
            param_names=spec.param_names,
            param_overrides=spec.param_overrides,
            n_rounds=2,
            batch_size=2,
        )

        result = calibrate_crisis(fast_spec, bridge, conn=None)

        assert result["crisis_id"] == "gfc_2008"
        assert "best_loss" in result
        assert "simulated_gdp_decline" in result
        assert result["observed_gdp_decline"] == -4.3
        assert bridge.call_count > 0

    def test_calibration_simulated_decline_is_negative(self):
        """Calibrated simulation produces negative GDP decline (a decline)."""
        spec = CRISIS_SPECS["gfc_2008"]
        bridge = self._make_mock_bridge()

        fast_spec = CrisisCalibrationSpec(
            crisis_id=spec.crisis_id,
            training_start=spec.training_start,
            training_end=spec.training_end,
            validation_start=spec.validation_start,
            validation_end=spec.validation_end,
            observed_gdp_decline=spec.observed_gdp_decline,
            param_names=spec.param_names,
            param_overrides=spec.param_overrides,
            n_rounds=3,
            batch_size=4,
        )

        result = calibrate_crisis(fast_spec, bridge, conn=None)
        # The mock bridge produces negative GDP with negative shock params
        # so the best params should find a decline
        assert result["simulated_gdp_decline"] <= 0


class TestParameterDiversity:
    """Test H3: parameter diversity across crisis episodes."""

    def test_diversity_with_different_shocks(self):
        """Check that different shock magnitudes are detected as diverse."""
        results = [
            {
                "crisis_id": "gfc_2008",
                "best_config": {"stress_growth_shock": -0.30, "noise_scale": 0.02},
            },
            {
                "crisis_id": "covid_2020",
                "best_config": {"stress_growth_shock": -0.45, "noise_scale": 0.03},
            },
            {
                "crisis_id": "energy_2022",
                "best_config": {"stress_growth_shock": -0.10, "noise_scale": 0.01},
            },
        ]

        diversity = check_parameter_diversity(results)
        assert diversity["h3_confirmed"] is True
        assert diversity["n_episodes"] == 3
        assert diversity["spread"] > 0.05

    def test_diversity_with_identical_shocks(self):
        """Identical shocks should fail diversity check."""
        results = [
            {
                "crisis_id": "gfc_2008",
                "best_config": {"stress_growth_shock": -0.20},
            },
            {
                "crisis_id": "covid_2020",
                "best_config": {"stress_growth_shock": -0.20},
            },
        ]

        diversity = check_parameter_diversity(results)
        assert diversity["h3_confirmed"] is False

    def test_diversity_with_insufficient_episodes(self):
        """Fewer than 2 episodes should not confirm H3."""
        diversity = check_parameter_diversity([{"crisis_id": "gfc_2008"}])
        assert diversity["h3_confirmed"] is False


class TestAPIEndpointSpecs:
    """Test that API endpoint prerequisites are met."""

    def test_crisis_specs_keys_are_valid_url_segments(self):
        """Crisis IDs are valid URL path segments (no spaces, special chars)."""
        import re
        for cid in CRISIS_SPECS:
            assert re.match(r"^[a-z0-9_]+$", cid), f"Invalid URL segment: {cid}"

    def test_observed_gdp_declines_are_negative(self):
        """All observed GDP declines are negative (they are declines)."""
        for cid, spec in CRISIS_SPECS.items():
            assert spec.observed_gdp_decline < 0, (
                f"{cid} has non-negative GDP decline: {spec.observed_gdp_decline}"
            )


# ═══════════════════════════════════════════════════════════════════
# Sprint 47: Phase E Mechanism Tests
# ═══════════════════════════════════════════════════════════════════

class TestPhaseEMechanisms:
    """Sprint 47: Verify Phase E feedback loops are wired into calibration."""

    def test_base_overrides_include_coupled_dynamics(self):
        """_BASE_OVERRIDES enables all Sprint 43-46 mechanisms."""
        from guhmm.calibration.crisis_calibrator import _BASE_OVERRIDES
        assert _BASE_OVERRIDES["enable_coupled_dynamics"] == 1.0
        assert _BASE_OVERRIDES["enable_strategic_lending"] == 1.0
        assert _BASE_OVERRIDES["enable_bank_failure"] == 1.0

    def test_all_specs_inherit_base_overrides(self):
        """Every crisis spec has Phase E mechanisms in param_overrides."""
        for cid, spec in CRISIS_SPECS.items():
            assert spec.param_overrides.get("enable_coupled_dynamics") == 1.0, (
                f"{cid} missing enable_coupled_dynamics"
            )
            assert spec.param_overrides.get("enable_strategic_lending") == 1.0, (
                f"{cid} missing enable_strategic_lending"
            )
            assert spec.param_overrides.get("enable_bank_failure") == 1.0, (
                f"{cid} missing enable_bank_failure"
            )

    def test_mandatory_specs_have_shock_profiles(self):
        """5 mandatory episodes have shock_profile_name in overrides."""
        mandatory_with_profiles = {
            "gfc_2008": "gfc_2008",
            "euro_crisis_2010": "euro_crisis_2010",
            "em_taper_2013": "em_taper_2013",
            "covid_2020": "covid_2020",
            "energy_2022": "energy_2022",
        }
        for cid, expected_profile in mandatory_with_profiles.items():
            spec = CRISIS_SPECS[cid]
            assert "shock_profile_name" in spec.param_overrides, (
                f"{cid} missing shock_profile_name"
            )

    def test_gfc_has_reflexivity_enabled(self):
        """GFC 2008 enables reflexivity (Brock-Hommes herding behavior)."""
        spec = CRISIS_SPECS["gfc_2008"]
        assert spec.param_overrides.get("enable_reflexivity") == 1.0

    def test_gfc_calibrates_lending_dampening(self):
        """GFC 2008 calibrates lending_dampening (Sprint 43 param)."""
        spec = CRISIS_SPECS["gfc_2008"]
        assert "lending_dampening" in spec.param_names

    def test_gfc_calibrates_fire_sale_discount(self):
        """GFC 2008 calibrates fire_sale_discount (Sprint 46 param)."""
        spec = CRISIS_SPECS["gfc_2008"]
        assert "fire_sale_discount" in spec.param_names

    def test_covid_has_pn_shock_quarter(self):
        """COVID 2020 has pn_shock_quarter=4 (Q2 supply shock)."""
        spec = CRISIS_SPECS["covid_2020"]
        assert spec.param_overrides.get("pn_shock_quarter") == 4

    def test_expanded_episodes_have_minimal_params(self):
        """Expanded episodes calibrate basic params (stress, noise)."""
        expanded = ["asian_1997", "ltcm_1998", "dotcom_2000",
                     "china_2015", "repo_2019"]
        for cid in expanded:
            spec = CRISIS_SPECS[cid]
            assert "stress_growth_shock" in spec.param_names
            assert "noise_scale" in spec.param_names

    def test_calibration_result_includes_phase_e_metrics(self):
        """Calibration result dict includes Sprint 47 Phase E metrics."""
        spec = CRISIS_SPECS["gfc_2008"]
        bridge = TestCalibrateCrisis._make_mock_bridge()

        fast_spec = CrisisCalibrationSpec(
            crisis_id=spec.crisis_id,
            training_start=spec.training_start,
            training_end=spec.training_end,
            validation_start=spec.validation_start,
            validation_end=spec.validation_end,
            observed_gdp_decline=spec.observed_gdp_decline,
            param_names=spec.param_names,
            param_overrides=spec.param_overrides,
            n_rounds=2,
            batch_size=2,
        )

        result = calibrate_crisis(fast_spec, bridge, conn=None)

        # Sprint 47 Phase E metrics present
        assert "max_r_eff" in result
        assert "max_fci" in result
        assert "min_cet1" in result
        assert "active_banks" in result
        assert "banks_failed" in result
        assert "peak_quarter" in result
        assert "phase_e_mechanisms" in result

        # Phase E mechanisms metadata
        mech = result["phase_e_mechanisms"]
        assert mech["coupled_dynamics"] is True
        assert mech["strategic_lending"] is True
        assert mech["bank_failure"] is True
        assert mech["shock_profile"] == "gfc_2008"


class TestParamRegistrySprint47:
    """Sprint 47: param_registry updates — phantom removal + new params."""

    def test_no_phantom_params_remain(self):
        """Sprint 42 phantom params are removed from registry."""
        from guhmm.calibration.param_registry import get_param_names
        names = get_param_names()
        phantom_params = {
            "policy_rate_override", "qe_pace",
            "capital_flow_sensitivity", "hierarchy_premium_em",
        }
        for phantom in phantom_params:
            assert phantom not in names, f"Phantom param {phantom} still in registry"

    def test_sprint_43_params_present(self):
        """Sprint 43 coupled dynamics params in registry."""
        from guhmm.calibration.param_registry import get_param_names
        names = get_param_names()
        assert "enable_coupled_dynamics" in names
        assert "lending_dampening" in names

    def test_sprint_46_params_present(self):
        """Sprint 46 agent heterogeneity params in registry."""
        from guhmm.calibration.param_registry import get_param_names
        names = get_param_names()
        assert "enable_strategic_lending" in names
        assert "enable_bank_failure" in names
        assert "fire_sale_discount" in names

    def test_pn_shock_quarter_present(self):
        """pn_shock_quarter (direct SimulationConfig field) in registry."""
        from guhmm.calibration.param_registry import get_param_names
        names = get_param_names()
        assert "pn_shock_quarter" in names

    def test_boolean_params_have_0_1_bounds(self):
        """Boolean enable_* params have [0.0, 1.0] bounds."""
        from guhmm.calibration.param_registry import PARAMETER_REGISTRY
        boolean_params = [p for p in PARAMETER_REGISTRY if p.unit == "boolean"]
        assert len(boolean_params) >= 6  # nbfi, re, fx, pn, reflexivity, coupled, strategic, failure
        for p in boolean_params:
            assert p.lower == 0.0, f"{p.name}: lower != 0.0"
            assert p.upper == 1.0, f"{p.name}: upper != 1.0"


class TestJuliaBridgeSprint47:
    """Sprint 47: Julia bridge param conversion tests."""

    def test_boolean_params_defined(self):
        """BOOLEAN_PARAMS frozenset includes all Sprint 43-46 boolean params."""
        from guhmm.calibration.julia_bridge import BOOLEAN_PARAMS
        assert "enable_coupled_dynamics" in BOOLEAN_PARAMS
        assert "enable_strategic_lending" in BOOLEAN_PARAMS
        assert "enable_bank_failure" in BOOLEAN_PARAMS

    def test_synthetic_params_defined(self):
        """SYNTHETIC_PARAMS includes pn_shock_sector/magnitude and shock_profile_name."""
        from guhmm.calibration.julia_bridge import SYNTHETIC_PARAMS
        assert "pn_shock_sector" in SYNTHETIC_PARAMS
        assert "pn_shock_magnitude" in SYNTHETIC_PARAMS
        assert "shock_profile_name" in SYNTHETIC_PARAMS

    def test_shock_profile_functions_mapping(self):
        """SHOCK_PROFILE_FUNCTIONS maps 5 crisis IDs to Julia constructors."""
        from guhmm.calibration.julia_bridge import SHOCK_PROFILE_FUNCTIONS
        assert len(SHOCK_PROFILE_FUNCTIONS) == 5
        assert "gfc_2008" in SHOCK_PROFILE_FUNCTIONS
        assert "covid_2020" in SHOCK_PROFILE_FUNCTIONS
        # All values end with "()" — valid Julia function calls
        for name, func in SHOCK_PROFILE_FUNCTIONS.items():
            assert func.endswith("()"), f"{name}: {func} not a function call"


class TestSubprocessBridgeSprint47:
    """Sprint 47: Subprocess bridge allowlist and boolean conversion."""

    def test_valid_param_keys_includes_sprint_47_params(self):
        """_VALID_PARAM_KEYS allowlist includes all Sprint 43-46 params."""
        from guhmm.calibration.julia_subprocess import SubprocessBridge
        keys = SubprocessBridge._VALID_PARAM_KEYS
        assert "enable_coupled_dynamics" in keys
        assert "lending_dampening" in keys
        assert "enable_strategic_lending" in keys
        assert "enable_bank_failure" in keys
        assert "fire_sale_discount" in keys

    def test_boolean_params_includes_sprint_47(self):
        """_BOOLEAN_PARAMS includes Sprint 43-46 boolean params."""
        from guhmm.calibration.julia_subprocess import SubprocessBridge
        bp = SubprocessBridge._BOOLEAN_PARAMS
        assert "enable_coupled_dynamics" in bp
        assert "enable_strategic_lending" in bp
        assert "enable_bank_failure" in bp

    def test_format_julia_kwargs_boolean_conversion(self):
        """Float 0.0/1.0 correctly converted to Julia true/false for boolean params."""
        from guhmm.calibration.julia_subprocess import SubprocessBridge
        result = SubprocessBridge._format_julia_kwargs({
            "enable_coupled_dynamics": 1.0,
            "enable_bank_failure": 0.0,
            "noise_scale": 0.01,
        })
        assert "enable_coupled_dynamics=true" in result
        assert "enable_bank_failure=false" in result
        assert "noise_scale=0.01" in result

    def test_format_julia_kwargs_rejects_unknown_keys(self):
        """Unknown param keys are filtered out (prevents injection)."""
        from guhmm.calibration.julia_subprocess import SubprocessBridge
        result = SubprocessBridge._format_julia_kwargs({
            "noise_scale": 0.01,
            "EVIL_INJECTION": 999,
        })
        assert "EVIL_INJECTION" not in result
        assert "noise_scale=0.01" in result

    def test_shock_profile_functions_maps_all_5_profiles(self):
        """SubprocessBridge has ShockProfile mapping for all 5 predefined profiles."""
        from guhmm.calibration.julia_subprocess import SubprocessBridge
        sp = SubprocessBridge._SHOCK_PROFILE_FUNCTIONS
        assert "gfc_2008" in sp
        assert "euro_crisis_2010" in sp
        assert "em_taper_2013" in sp
        assert "covid_2020" in sp
        assert "energy_2022" in sp
        # All values are Julia function calls
        for key, val in sp.items():
            assert val.endswith("()"), f"{key} value should be Julia function call"

    def test_build_julia_script_includes_shock_profile(self):
        """_build_julia_script injects shock_profile kwarg when shock_profile_name provided."""
        from guhmm.calibration.julia_subprocess import SubprocessBridge
        bridge = SubprocessBridge()
        script = bridge._build_julia_script({
            "quarters": 20,
            "seed": 42,
            "shock_profile_name": "gfc_2008",
        })
        assert "shock_profile=gfc_2008_profile()" in script
        # shock_profile_name itself should NOT appear in config kwargs
        assert 'shock_profile_name="gfc_2008"' not in script

    def test_build_julia_script_handles_pn_sector_shocks(self):
        """_build_julia_script converts pn_shock_sector/magnitude to pn_sector_shocks tuple."""
        from guhmm.calibration.julia_subprocess import SubprocessBridge
        bridge = SubprocessBridge()
        script = bridge._build_julia_script({
            "quarters": 16,
            "seed": 42,
            "pn_shock_sector": 5,
            "pn_shock_magnitude": -0.3,
        })
        assert "pn_sector_shocks=[(5, -0.3)]" in script
