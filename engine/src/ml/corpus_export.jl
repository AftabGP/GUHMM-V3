# Corpus Export — ML Training Data Generator (Sprint 39, Zone 3)
# Generates structured training data from GUHMM simulation runs for:
#   - Neural surrogate training (Lamperti et al. 2018)
#   - Early warning classifier features (Holopainen & Sarlin 2017)
#   - Regime transition matrix estimation (Hamilton 1989)
#
# All operations are post-processing (Zone 3) — zero SFC risk.
# CPU-parallel generation via Threads.@threads (Sprint 37 pattern).
module CorpusExportMod

export CorpusConfig, CorpusEntry, build_corpus_entry, export_corpus_batch,
       CORPUS_METRICS, detect_crisis_quarter

using Random
using Statistics
using ..SimulationMod

"""Metrics extracted per simulation for ML training."""
const CORPUS_METRICS = [
    :gdp, :credit, :bond_yield, :cet1_ratio, :house_price_index,
    :sovereign_bonds_total, :swap_rate, :sentiment_index, :repo_rate,
    :exchange_rate, :energy_price, :hf_leverage, :mmf_nav,
    :mortgage_rate, :aggregate_output_multiplier,
]

"""Configuration for corpus generation."""
Base.@kwdef struct CorpusConfig
    n_replications::Int = 100
    quarters::Int = 80
    base_seed::Int = 42
    metrics::Vector{Symbol} = copy(CORPUS_METRICS)
    # Parameter overrides to sweep (each replication samples from these)
    param_ranges::Dict{String, Tuple{Float64, Float64}} = Dict{String, Tuple{Float64, Float64}}()
end

"""Single training example: parameters → trajectories + labels."""
struct CorpusEntry
    replication_id::Int
    seed::Int
    parameters::Dict{String, Float64}
    trajectories::Dict{Symbol, Vector{Float64}}
    final_state::Dict{String, Float64}
    regime_sequence::Vector{String}
    is_crisis::Bool
    crisis_quarter::Int  # 0 if no crisis
    wall_clock_ns::UInt64
end

"""
    detect_crisis_quarter(gdp::Vector{Float64}; threshold=-0.02) -> Int

Detect first quarter where GDP growth drops below threshold.
Returns 0 if no crisis detected.
"""
function detect_crisis_quarter(gdp::Vector{Float64}; threshold::Float64=-0.02)::Int
    length(gdp) < 2 && return 0
    for q in 2:length(gdp)
        growth = (gdp[q] - gdp[q-1]) / max(abs(gdp[q-1]), 1e-10)
        if growth < threshold
            return q
        end
    end
    return 0
end

"""
    classify_regime_simple(gdp_growth, credit_growth) -> String

Simplified regime classification for corpus labels.
Maps to Sprint 30 RegimeClassifier categories.
"""
function classify_regime_simple(gdp_growth::Float64, credit_growth::Float64)::String
    gdp_r = gdp_growth < 0.0 ? "contraction" :
            gdp_growth < 0.02 ? "low_growth" : "high_growth"
    credit_r = credit_growth < 0.0 ? "deleveraging" :
               credit_growth < 0.05 ? "moderate_credit" : "credit_boom"
    return "$(gdp_r)_$(credit_r)"
end

"""
    build_corpus_entry(config::CorpusConfig, replication::Int, rng::AbstractRNG) -> CorpusEntry

Build a single training example by running one simulation with sampled parameters.
"""
function build_corpus_entry(config::CorpusConfig, replication::Int, rng::AbstractRNG)::CorpusEntry
    t_start = time_ns()
    seed = config.base_seed + replication

    # Sample parameters from ranges (or use defaults)
    params = Dict{String, Float64}()
    sim_kwargs = Dict{Symbol, Any}(
        :seed => seed,
        :quarters => config.quarters,
        :enable_nbfi => true,
        :enable_real_estate => true,
        :enable_fx => true,
        :enable_production_network => true,
    )

    # Apply parameter sweeps
    for (name, (lo, hi)) in config.param_ranges
        val = lo + rand(rng) * (hi - lo)
        params[name] = val
        sym = Symbol(name)
        sim_kwargs[sym] = val
    end

    # Store default params if not swept
    defaults = Dict(
        "noise_scale" => 0.01,
        "sovereign_risk_weight" => 0.0,
        "insurance_spread_charge" => 0.0,
        "pension_haircut" => 0.0,
    )
    for (k, v) in defaults
        if !haskey(params, k)
            params[k] = v
        end
    end

    # Run simulation
    sim_config = SimulationConfig(; sim_kwargs...)
    sim = run_simulation(sim_config)
    r = sim.results

    # Extract trajectories for requested metrics
    trajectories = Dict{Symbol, Vector{Float64}}()
    metric_fields = Dict{Symbol, Symbol}(
        :gdp => :gdp,
        :credit => :credit,
        :bond_yield => :bond_yield,
        :cet1_ratio => :cet1_ratio,
        :house_price_index => :house_price_index,
        :sovereign_bonds_total => :sovereign_bonds_total,
        :swap_rate => :swap_rate,
        :sentiment_index => :sentiment_index,
        :repo_rate => :repo_rate,
        :exchange_rate => :exchange_rate,
        :energy_price => :energy_price,
        :hf_leverage => :hf_leverage,
        :mmf_nav => :mmf_nav,
        :mortgage_rate => :mortgage_rate,
        :aggregate_output_multiplier => :aggregate_output_multiplier,
    )

    for m in config.metrics
        field = get(metric_fields, m, m)
        if hasproperty(r, field)
            trajectories[m] = collect(Float64, getproperty(r, field))
        end
    end

    # Final state summary
    Q = config.quarters
    final_state = Dict{String, Float64}()
    for (m, vec) in trajectories
        if !isempty(vec)
            final_state["final_$(m)"] = vec[end]
            final_state["mean_$(m)"] = mean(vec)
            final_state["std_$(m)"] = length(vec) > 1 ? std(vec) : 0.0
        end
    end

    # Regime sequence (quarterly)
    regime_sequence = String[]
    gdp_vec = get(trajectories, :gdp, Float64[])
    credit_vec = get(trajectories, :credit, Float64[])
    for q in 1:min(Q, length(gdp_vec))
        gdp_g = q > 1 ? (gdp_vec[q] - gdp_vec[q-1]) / max(abs(gdp_vec[q-1]), 1e-10) : 0.0
        cred_g = q > 1 ? (credit_vec[q] - credit_vec[q-1]) / max(abs(credit_vec[q-1]), 1e-10) : 0.0
        push!(regime_sequence, classify_regime_simple(gdp_g, cred_g))
    end

    # Crisis detection
    crisis_q = detect_crisis_quarter(gdp_vec)
    is_crisis = crisis_q > 0

    t_end = time_ns()

    return CorpusEntry(
        replication, seed, params, trajectories, final_state,
        regime_sequence, is_crisis, crisis_q, t_end - t_start,
    )
end

"""
    export_corpus_batch(config::CorpusConfig) -> Vector{CorpusEntry}

Generate full training corpus. CPU-parallel via Threads.@threads (Sprint 37 pattern).
Returns vector of CorpusEntry, one per replication.
"""
function export_corpus_batch(config::CorpusConfig)::Vector{CorpusEntry}
    n = config.n_replications
    entries = Vector{CorpusEntry}(undef, n)

    Threads.@threads for i in 1:n
        rng = Random.MersenneTwister(config.base_seed + i)
        entries[i] = build_corpus_entry(config, i, rng)
    end

    return entries
end

"""
    corpus_to_dict(entries::Vector{CorpusEntry}) -> Dict{String, Any}

Convert corpus to a flat dictionary suitable for JSON serialization.
"""
function corpus_to_dict(entries::Vector{CorpusEntry})::Dict{String, Any}
    n = length(entries)
    n == 0 && return Dict{String, Any}("n_entries" => 0)

    # Collect all parameter names
    all_params = Set{String}()
    for e in entries
        union!(all_params, keys(e.parameters))
    end

    # Build parameter matrix (n_entries × n_params)
    param_names = sort!(collect(all_params))
    param_matrix = zeros(n, length(param_names))
    for (i, e) in enumerate(entries)
        for (j, name) in enumerate(param_names)
            param_matrix[i, j] = get(e.parameters, name, 0.0)
        end
    end

    # Collect trajectory metrics
    all_metrics = Set{Symbol}()
    for e in entries
        union!(all_metrics, keys(e.trajectories))
    end
    metric_names = sort!(collect(all_metrics))

    # Crisis labels
    crisis_labels = [e.is_crisis for e in entries]
    crisis_quarters = [e.crisis_quarter for e in entries]

    return Dict{String, Any}(
        "n_entries" => n,
        "param_names" => param_names,
        "param_matrix" => param_matrix,
        "metric_names" => string.(metric_names),
        "crisis_labels" => crisis_labels,
        "crisis_quarters" => crisis_quarters,
        "crisis_rate" => mean(crisis_labels),
        "wall_clock_ns_total" => sum(e.wall_clock_ns for e in entries),
    )
end

end # module CorpusExportMod
