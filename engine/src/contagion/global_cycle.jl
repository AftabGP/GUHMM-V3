# Global financial cycle — Sprint 40.
# VIX-driven global factor modulates all capital flow channels.
#
# References:
#   - Rey (2015) — Dilemma not Trilemma: The Global Financial Cycle
#   - Miranda-Agrippino & Rey (2020) — US Monetary Policy and the Global Financial Cycle
#   - Bruno & Shin (2015) — Cross-Border Banking and Global Liquidity
module GlobalCycleMod

export GlobalCycleState, update_global_cycle!, global_risk_factor,
       compute_pc1_variance, DEFAULT_VIX_BASELINE

using Statistics
using LinearAlgebra

const DEFAULT_VIX_BASELINE = 20.0  # Long-run VIX mean

"""Global financial cycle state.

Tracks the VIX-driven global risk factor that modulates
all capital flow channels (Rey 2015).
"""
mutable struct GlobalCycleState
    # Current state
    vix_level::Float64           # Current VIX level
    vix_baseline::Float64        # Long-run mean (~20)
    risk_factor::Float64         # Normalized risk factor (0 = tranquil, 1 = crisis)
    # History for PCA
    return_history::Matrix{Float64}  # T × N_countries accumulated returns
    n_observations::Int
    # Parameters
    vix_sensitivity::Float64     # How much VIX affects capital flows
    smoothing::Float64           # Exponential smoothing parameter
end

function GlobalCycleState(;
    vix_baseline::Float64=DEFAULT_VIX_BASELINE,
    vix_sensitivity::Float64=0.02,
    smoothing::Float64=0.7,
    n_countries::Int=20,
    max_quarters::Int=200,
)
    GlobalCycleState(
        vix_baseline,
        vix_baseline,
        0.0,
        zeros(max_quarters, n_countries),
        0,
        vix_sensitivity,
        smoothing,
    )
end

"""
    update_global_cycle!(gc, us_policy_rate, country_returns, rng) -> Nothing

Update global financial cycle based on US monetary policy and market conditions.

The global risk factor is driven by:
1. VIX level relative to baseline (Rey 2015)
2. US policy rate changes (Miranda-Agrippino & Rey 2020)
3. Cross-country return synchronization
"""
function update_global_cycle!(
    gc::GlobalCycleState,
    us_policy_rate::Float64,
    country_returns::Vector{Float64},
    rng,
)::Nothing
    # VIX dynamics: mean-reverting with monetary policy shock
    # Higher US rates → higher VIX (tighter financial conditions)
    rate_shock = 5.0 * max(0.0, us_policy_rate - 0.02)  # above neutral rate
    vix_target = gc.vix_baseline + rate_shock + 3.0 * randn(rng)
    gc.vix_level = gc.smoothing * gc.vix_level + (1.0 - gc.smoothing) * vix_target
    gc.vix_level = clamp(gc.vix_level, 8.0, 80.0)

    # Risk factor: normalized VIX (0 at baseline, 1 at ~40, >1 for extreme stress)
    gc.risk_factor = max(0.0, (gc.vix_level - gc.vix_baseline) / gc.vix_baseline)

    # Accumulate returns for PCA
    if length(country_returns) > 0
        gc.n_observations += 1
        t = min(gc.n_observations, size(gc.return_history, 1))
        n_c = min(length(country_returns), size(gc.return_history, 2))
        for j in 1:n_c
            gc.return_history[t, j] = country_returns[j]
        end
    end

    return nothing
end

"""
    global_risk_factor(gc) -> Float64

Current global risk factor. 0.0 = tranquil, 1.0+ = crisis.
Modulates capital flow intensity for all non-C6 countries.
"""
global_risk_factor(gc::GlobalCycleState)::Float64 = gc.risk_factor

"""
    compute_pc1_variance(gc) -> Float64

Compute variance explained by first principal component of
cross-country returns. Tests H6: Rey (2015) global cycle.

Returns fraction (0.0 to 1.0). Target ≥ 0.25.
"""
function compute_pc1_variance(gc::GlobalCycleState)::Float64
    T = gc.n_observations
    T < 4 && return 0.0

    # Extract valid observations
    data = gc.return_history[1:T, :]
    N = size(data, 2)
    N < 2 && return 0.0

    # Center
    means = mean(data, dims=1)
    centered = data .- means

    # Covariance matrix
    C = (centered' * centered) / (T - 1)

    # Eigenvalues (sorted ascending by eigvals)
    eigenvalues = eigvals(Symmetric(C))
    sort!(eigenvalues, rev=true)  # descending

    total = sum(eigenvalues)
    total < 1e-10 && return 0.0

    return eigenvalues[1] / total
end

end # module GlobalCycleMod
