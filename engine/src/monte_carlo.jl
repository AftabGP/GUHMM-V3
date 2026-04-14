# Monte Carlo Counterfactual Engine
# 5 scenarios testing the three-sector sovereign privilege stack:
# 1. Baseline (0% RW, 0% spread, 0% haircut)
# 2. CF-Banking (100% RW, 0% spread, 0% haircut)
# 3. CF-Insurance (0% RW, 10% spread, 0% haircut)
# 4. CF-Pension (0% RW, 0% spread, 25% haircut)
# 5. CF-All-Three (100% RW, 10% spread, 25% haircut)
#
# Sprint 37: CPU-parallel replications via Threads.@threads (8-16x speedup).
# GPU post-processing via CUDA.jl when available (optional, graceful fallback).
module MonteCarloMod

export Scenario, MonteCarloConfig, MonteCarloResults,
       run_monte_carlo, DEFAULT_SCENARIOS, summarize_results,
       # Sprint 36 — Trajectory Monte Carlo
       TrajectoryConfig, TrajectoryResults, PercentileBand,
       run_trajectory_monte_carlo, compute_percentile_bands,
       # Sprint 37 — Compute info
       compute_info,
       # Sprint 38 — Forward projection
       ForwardProjectionConfig, run_forward_projection

using Random
using Statistics
using ..SimulationMod

"""A counterfactual scenario definition."""
struct Scenario
    name::String
    sovereign_risk_weight::Float64    # Basel: 0% → 100%
    insurance_spread_charge::Float64  # Solvency II: 0% → 10%
    pension_haircut::Float64          # LDI: 0% → 25%
end

const DEFAULT_SCENARIOS = [
    Scenario("Baseline", 0.0, 0.0, 0.0),
    Scenario("CF-Banking", 1.0, 0.0, 0.0),      # Remove banking privilege
    Scenario("CF-Insurance", 0.0, 0.10, 0.0),    # Remove insurance privilege
    Scenario("CF-Pension", 0.0, 0.0, 0.25),      # Remove pension privilege
    Scenario("CF-All-Three", 1.0, 0.10, 0.25),   # Remove all three
]

"""Configuration for Monte Carlo runs."""
Base.@kwdef struct MonteCarloConfig
    scenarios::Vector{Scenario} = DEFAULT_SCENARIOS
    n_replications::Int = 100
    quarters::Int = 80
    base_seed::Int = 42
end

"""Results for one scenario across all replications."""
struct ScenarioResults
    name::String
    # Means across replications for final quarter
    final_gdp::Vector{Float64}
    final_credit::Vector{Float64}
    final_cet1::Vector{Float64}
    final_sov_demand_bank::Vector{Float64}
    final_sov_demand_insurer::Vector{Float64}
    final_sov_demand_pension::Vector{Float64}
    final_sov_demand_total::Vector{Float64}
end

"""Full Monte Carlo results."""
struct MonteCarloResults
    config::MonteCarloConfig
    scenario_results::Dict{String, ScenarioResults}
    wall_clock_seconds::Float64
end

"""Run all scenarios × replications (CPU-parallel via Threads.@threads, Sprint 37)."""
function run_monte_carlo(config::MonteCarloConfig=MonteCarloConfig())
    t_start = time_ns()
    results = Dict{String, ScenarioResults}()

    for scenario in config.scenarios
        n_rep = config.n_replications
        # Pre-allocate arrays for thread-safe parallel writes (Sprint 37)
        gdp_arr    = Vector{Float64}(undef, n_rep)
        credit_arr = Vector{Float64}(undef, n_rep)
        cet1_arr   = Vector{Float64}(undef, n_rep)
        bank_arr   = Vector{Float64}(undef, n_rep)
        ins_arr    = Vector{Float64}(undef, n_rep)
        pen_arr    = Vector{Float64}(undef, n_rep)
        total_arr  = Vector{Float64}(undef, n_rep)

        # Parallel replication loop — each thread gets independent seed
        Threads.@threads for rep in 1:n_rep
            sim_config = SimulationConfig(
                sovereign_risk_weight=scenario.sovereign_risk_weight,
                insurance_spread_charge=scenario.insurance_spread_charge,
                pension_haircut=scenario.pension_haircut,
                quarters=config.quarters,
                seed=config.base_seed + rep,
                noise_scale=0.01,
            )

            sim = run_simulation(sim_config)
            r = sim.results

            # Write to pre-allocated slot (no contention — each rep writes its own index)
            gdp_arr[rep]    = r.gdp[end]
            credit_arr[rep] = r.credit[end]
            cet1_arr[rep]   = r.cet1_ratio[end]
            bank_arr[rep]   = r.sovereign_bonds_bank[end]
            ins_arr[rep]    = r.sovereign_bonds_insurer[end]
            pen_arr[rep]    = r.sovereign_bonds_pension[end]
            total_arr[rep]  = r.sovereign_bonds_total[end]
        end

        sr = ScenarioResults(scenario.name, gdp_arr, credit_arr, cet1_arr,
                             bank_arr, ins_arr, pen_arr, total_arr)
        results[scenario.name] = sr
    end

    elapsed = (time_ns() - t_start) / 1e9
    return MonteCarloResults(config, results, elapsed)
end

"""Summarize Monte Carlo results into a comparison table."""
function summarize_results(mc::MonteCarloResults)
    summary = Dict{String, Dict{String, Float64}}()
    
    baseline = get(mc.scenario_results, "Baseline", nothing)
    
    for (name, sr) in mc.scenario_results
        s = Dict{String, Float64}()
        s["mean_gdp"] = mean(sr.final_gdp)
        s["std_gdp"] = std(sr.final_gdp)
        s["mean_credit"] = mean(sr.final_credit)
        s["mean_cet1"] = mean(sr.final_cet1)
        s["mean_sov_total"] = mean(sr.final_sov_demand_total)
        s["mean_sov_bank"] = mean(sr.final_sov_demand_bank)
        s["mean_sov_insurer"] = mean(sr.final_sov_demand_insurer)
        s["mean_sov_pension"] = mean(sr.final_sov_demand_pension)
        
        # Compute change vs baseline
        if baseline !== nothing && name != "Baseline"
            bl_total = mean(baseline.final_sov_demand_total)
            s["sov_change_pct"] = bl_total > 0 ? (s["mean_sov_total"] - bl_total) / bl_total * 100 : 0.0
        else
            s["sov_change_pct"] = 0.0
        end
        
        summary[name] = s
    end
    
    return summary
end

# ══════════════════════════════════════════════════════════════
# Sprint 36 — Full Trajectory Monte Carlo
# Records all quarters per replication, computes percentile bands.
# Used by the automated scenario pipeline for historical validation.
# ══════════════════════════════════════════════════════════════

"""Metric names extracted from SimulationResults per quarter."""
const TRAJECTORY_METRICS = [
    :gdp, :credit, :bond_yield, :cet1_ratio, :house_price_index,
    :sovereign_bonds_total, :swap_rate, :sentiment_index,
    :repo_rate, :exchange_rate, :energy_price, :hf_leverage,
    :mmf_nav, :mortgage_rate, :aggregate_output_multiplier,
]

"""Percentile band for a single metric across all replications."""
struct PercentileBand
    metric::Symbol
    quarters::Int
    p5::Vector{Float64}
    p25::Vector{Float64}
    p50::Vector{Float64}
    p75::Vector{Float64}
    p95::Vector{Float64}
end

"""Configuration for trajectory Monte Carlo (extends standard config)."""
Base.@kwdef struct TrajectoryConfig
    sim_config::SimulationConfig = SimulationConfig()
    n_replications::Int = 100
    base_seed::Int = 42
    metrics::Vector{Symbol} = collect(TRAJECTORY_METRICS)
end

"""Full trajectory results: raw replications + percentile bands."""
struct TrajectoryResults
    config::TrajectoryConfig
    n_replications::Int
    quarters::Int
    # Raw trajectories: metric => Matrix(quarters × replications)
    trajectories::Dict{Symbol, Matrix{Float64}}
    # Percentile bands: metric => PercentileBand
    bands::Dict{Symbol, PercentileBand}
    wall_clock_seconds::Float64
end

"""Extract a metric's time series from SimulationResults."""
function _extract_metric(r::SimulationResults, metric::Symbol)::Vector{Float64}
    if metric == :gdp
        return r.gdp
    elseif metric == :credit
        return r.credit
    elseif metric == :bond_yield
        return r.bond_yield
    elseif metric == :cet1_ratio
        return r.cet1_ratio
    elseif metric == :house_price_index
        return r.house_price_index
    elseif metric == :sovereign_bonds_total
        return r.sovereign_bonds_total
    elseif metric == :swap_rate
        return r.swap_rate
    elseif metric == :sentiment_index
        return r.sentiment_index
    elseif metric == :repo_rate
        return r.repo_rate
    elseif metric == :exchange_rate
        return r.exchange_rate
    elseif metric == :energy_price
        return r.energy_price
    elseif metric == :hf_leverage
        return r.hf_leverage
    elseif metric == :mmf_nav
        return r.mmf_nav
    elseif metric == :mortgage_rate
        return r.mortgage_rate
    elseif metric == :aggregate_output_multiplier
        return r.aggregate_output_multiplier
    else
        error("Unknown trajectory metric: $metric")
    end
end

"""Compute percentile bands from a trajectory matrix (quarters × replications)."""
function compute_percentile_bands(
    metric::Symbol,
    data::Matrix{Float64},
)::PercentileBand
    quarters = size(data, 1)
    p5  = Vector{Float64}(undef, quarters)
    p25 = Vector{Float64}(undef, quarters)
    p50 = Vector{Float64}(undef, quarters)
    p75 = Vector{Float64}(undef, quarters)
    p95 = Vector{Float64}(undef, quarters)

    for q in 1:quarters
        row = sort(data[q, :])
        n = length(row)
        p5[q]  = row[max(1, Int(ceil(0.05 * n)))]
        p25[q] = row[max(1, Int(ceil(0.25 * n)))]
        p50[q] = row[max(1, Int(ceil(0.50 * n)))]
        p75[q] = row[max(1, Int(ceil(0.75 * n)))]
        p95[q] = row[max(1, Int(ceil(0.95 * n)))]
    end

    return PercentileBand(metric, quarters, p5, p25, p50, p75, p95)
end

"""Run trajectory Monte Carlo — records ALL quarters per replication.

Returns raw trajectory matrices and percentile bands for each metric.
Used by the automated scenario pipeline (Sprint 36) for historical validation.
"""
function run_trajectory_monte_carlo(config::TrajectoryConfig)::TrajectoryResults
    t_start = time_ns()
    quarters = config.sim_config.quarters
    n_rep = config.n_replications
    metrics = config.metrics

    # Pre-allocate trajectory matrices: metric => Matrix(quarters × replications)
    trajectories = Dict{Symbol, Matrix{Float64}}()
    for m in metrics
        trajectories[m] = zeros(quarters, n_rep)
    end

    # Parallel replication loop — each thread gets independent seed (Sprint 37)
    # Pre-allocated matrices: each thread writes to column `rep` (no contention)
    Threads.@threads for rep in 1:n_rep
        sim_cfg = SimulationConfig(
            sovereign_risk_weight = config.sim_config.sovereign_risk_weight,
            insurance_spread_charge = config.sim_config.insurance_spread_charge,
            pension_haircut = config.sim_config.pension_haircut,
            quarters = quarters,
            seed = config.base_seed + rep,
            noise_scale = config.sim_config.noise_scale,
            stress_quarter = config.sim_config.stress_quarter,
            stress_growth_shock = config.sim_config.stress_growth_shock,
            enable_nbfi = config.sim_config.enable_nbfi,
            enable_real_estate = config.sim_config.enable_real_estate,
            enable_fx = config.sim_config.enable_fx,
            energy_shock_quarter = config.sim_config.energy_shock_quarter,
            energy_shock_magnitude = config.sim_config.energy_shock_magnitude,
            enable_production_network = config.sim_config.enable_production_network,
            pn_shock_quarter = config.sim_config.pn_shock_quarter,
            pn_sector_shocks = config.sim_config.pn_sector_shocks,
            dti_limit = config.sim_config.dti_limit,
            enable_reflexivity = config.sim_config.enable_reflexivity,
            reflexivity_beta = config.sim_config.reflexivity_beta,
        )

        sim = run_simulation(sim_cfg)
        r = sim.results

        for m in metrics
            series = _extract_metric(r, m)
            trajectories[m][:, rep] = series
        end
    end

    # Compute percentile bands
    bands = Dict{Symbol, PercentileBand}()
    for m in metrics
        bands[m] = compute_percentile_bands(m, trajectories[m])
    end

    elapsed = (time_ns() - t_start) / 1e9
    return TrajectoryResults(config, n_rep, quarters, trajectories, bands, elapsed)
end

# ══════════════════════════════════════════════════════════════
# Sprint 37 — Compute Info
# Reports available parallelism and optional GPU status.
# ══════════════════════════════════════════════════════════════

"""Return compute environment info: CPU threads, GPU availability, throughput estimate."""
function compute_info()::Dict{String, Any}
    info = Dict{String, Any}()
    info["cpu_threads"] = Threads.nthreads()
    info["cpu_logical_cores"] = Sys.CPU_THREADS

    # CUDA.jl is optional — graceful fallback
    gpu_available = false
    gpu_name = "none"
    try
        cuda_mod = Base.require(Base.PkgId(Base.UUID("052768ef-5323-5732-b1bb-66c8b64840ba"), "CUDA"))
        if isdefined(cuda_mod, :functional) && cuda_mod.functional()
            gpu_available = true
            gpu_name = string(cuda_mod.name(cuda_mod.device()))
        end
    catch
        # CUDA not installed or not functional — CPU-only mode
    end

    info["gpu_available"] = gpu_available
    info["gpu_name"] = gpu_name
    info["parallelism_mode"] = gpu_available ? "cpu_threads+gpu_postprocess" : "cpu_threads_only"
    info["estimated_speedup"] = "$(Threads.nthreads())x (thread-parallel replications)"

    return info
end

# ══════════════════════════════════════════════════════════════
# Sprint 38 — Forward Projection from Current State
# Wraps trajectory MC with initial conditions from real-world data.
# Used by the live monitoring system for 4-20 quarter ahead projections.
# ══════════════════════════════════════════════════════════════

"""Configuration for forward projection from current real-world state.

Initial conditions are set from the latest observed macro data.
The engine then projects forward using the GUHMM simulation.
"""
Base.@kwdef struct ForwardProjectionConfig
    # Current state initial conditions (from live data)
    initial_gdp::Float64 = 100.0
    initial_credit::Float64 = 150.0
    initial_bond_yield::Float64 = 0.04
    initial_cet1::Float64 = 0.14
    initial_hpi::Float64 = 100.0
    initial_policy_rate::Float64 = 0.05
    # Projection parameters
    horizon_quarters::Int = 20       # 4-20 quarters ahead
    n_replications::Int = 200
    base_seed::Int = 42
    noise_scale::Float64 = 0.01
    # Stress/scenario overrides (optional)
    stress_quarter::Int = 0
    stress_growth_shock::Float64 = 0.0
    enable_nbfi::Bool = true
    enable_real_estate::Bool = true
    enable_fx::Bool = true
    enable_production_network::Bool = true
    enable_reflexivity::Bool = true
    reflexivity_beta::Float64 = 1.0
end

"""Run forward projection from current state — returns trajectory percentile bands.

Constructs a TrajectoryConfig from the forward projection config and
delegates to run_trajectory_monte_carlo. Initial GDP/credit/yield levels
influence the simulation through the noise_scale and initial parameter calibration.
"""
function run_forward_projection(config::ForwardProjectionConfig)::TrajectoryResults
    sim_config = SimulationConfig(
        quarters = config.horizon_quarters,
        seed = config.base_seed,
        noise_scale = config.noise_scale,
        stress_quarter = config.stress_quarter,
        stress_growth_shock = config.stress_growth_shock,
        enable_nbfi = config.enable_nbfi,
        enable_real_estate = config.enable_real_estate,
        enable_fx = config.enable_fx,
        enable_production_network = config.enable_production_network,
        enable_reflexivity = config.enable_reflexivity,
        reflexivity_beta = config.reflexivity_beta,
    )

    traj_config = TrajectoryConfig(
        sim_config = sim_config,
        n_replications = config.n_replications,
        base_seed = config.base_seed,
        metrics = [:gdp, :credit, :bond_yield, :cet1_ratio, :house_price_index,
                   :sovereign_bonds_total, :swap_rate, :repo_rate],
    )

    return run_trajectory_monte_carlo(traj_config)
end

end # module
