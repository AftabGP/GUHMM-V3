"""
    BlackLittermanMod — Bayesian portfolio optimization.

Zone 3 post-processing module. Reads FROM Monte Carlo covariance, zero SFC risk.
GUHMM scenario outputs become the "views" that tilt equilibrium weights.

References:
    - Black, F. & Litterman, R. (1992) "Global Portfolio Optimization",
      Financial Analysts Journal, 48(5), 28-43
    - He, G. & Litterman, R. (1999) "The Intuition Behind Black-Litterman
      Model Portfolios", Goldman Sachs Asset Management
    - Idzorek, T. (2005) "A Step-by-Step Guide to the Black-Litterman Model"
"""
module BlackLittermanMod

using LinearAlgebra: Symmetric, diag, inv, I, dot, norm

export BlackLittermanResult, black_litterman_posterior,
       implied_equilibrium_returns, he_litterman_omega

"""
    BlackLittermanResult — Output of Black-Litterman optimization.
"""
struct BlackLittermanResult
    posterior_returns::Vector{Float64}      # E[R] blended
    posterior_covariance::Matrix{Float64}   # Σ_post
    optimal_weights::Vector{Float64}        # w* from posterior
    implied_returns::Vector{Float64}        # Π = δΣw_mkt
    views_tilt::Vector{Float64}            # posterior - implied (view impact)
end

"""
    implied_equilibrium_returns(δ, Σ, w_mkt) -> Vector{Float64}

Reverse-optimize implied excess returns from market cap weights.
Π = δ × Σ × w_mkt (CAPM equilibrium).

# Arguments
- `δ`: risk aversion coefficient (typical: 2.5)
- `Σ`: N×N asset return covariance matrix
- `w_mkt`: N×1 market capitalization weights
"""
function implied_equilibrium_returns(δ::Float64, Σ::Matrix{Float64},
                                      w_mkt::Vector{Float64})::Vector{Float64}
    n = length(w_mkt)
    @assert size(Σ) == (n, n) "Covariance matrix dimensions must match weights"
    @assert abs(sum(w_mkt) - 1.0) < 0.01 "Market weights must sum to ~1.0"

    return δ * Σ * w_mkt
end

"""
    he_litterman_omega(P, Σ, τ) -> Matrix{Float64}

Compute view uncertainty matrix using He & Litterman (1999) proportional method.
Ω_kk = τ × P_k × Σ × P_k' (diagonal — views assumed independent).

# Arguments
- `P`: K×N pick matrix mapping views to assets
- `Σ`: N×N asset return covariance matrix
- `τ`: scalar uncertainty parameter (typical: 0.025-0.05)
"""
function he_litterman_omega(P::Matrix{Float64}, Σ::Matrix{Float64},
                             τ::Float64)::Matrix{Float64}
    k = size(P, 1)
    Ω = zeros(k, k)
    for i in 1:k
        p_i = P[i, :]
        Ω[i, i] = τ * dot(p_i, Σ * p_i)
    end
    return Ω
end

"""
    black_litterman_posterior(Σ, w_mkt, P, Q; δ=2.5, τ=0.05, Ω=nothing) -> BlackLittermanResult

Compute Black-Litterman posterior expected returns and optimal weights.

Master formula:
    E[R] = [(τΣ)⁻¹ + P'Ω⁻¹P]⁻¹ × [(τΣ)⁻¹Π + P'Ω⁻¹Q]

If no views (P is empty), returns equilibrium (prior-only) result.
If Ω is nothing, uses He-Litterman proportional method.

# Arguments
- `Σ`: N×N asset return covariance matrix
- `w_mkt`: N×1 market capitalization weights
- `P`: K×N pick matrix (K views on N assets)
- `Q`: K×1 view expected returns
- `δ`: risk aversion coefficient (default: 2.5)
- `τ`: uncertainty scalar (default: 0.05)
- `Ω`: K×K view uncertainty (default: He-Litterman proportional)
"""
function black_litterman_posterior(Σ::Matrix{Float64},
                                    w_mkt::Vector{Float64},
                                    P::Matrix{Float64},
                                    Q::Vector{Float64};
                                    δ::Float64=2.5,
                                    τ::Float64=0.05,
                                    Ω::Union{Nothing,Matrix{Float64}}=nothing
                                    )::BlackLittermanResult
    n = length(w_mkt)
    @assert size(Σ) == (n, n) "Covariance matrix must be N×N"
    @assert all(diag(Σ) .> 0) "All variances must be positive"

    # Step 1: Implied equilibrium returns
    Π = implied_equilibrium_returns(δ, Σ, w_mkt)

    k = size(P, 1)  # number of views

    # No views → return prior-only result
    if k == 0
        w_opt = copy(w_mkt)
        return BlackLittermanResult(
            copy(Π), τ * Σ, w_opt, copy(Π), zeros(n)
        )
    end

    @assert size(P, 2) == n "Pick matrix columns must match number of assets"
    @assert length(Q) == k "View returns must match number of views"

    # Step 2: View uncertainty matrix
    if Ω === nothing
        Ω = he_litterman_omega(P, Σ, τ)
    end
    @assert size(Ω) == (k, k) "View uncertainty matrix must be K×K"

    # Step 3: Prior precision
    τΣ = τ * Σ
    τΣ_inv = inv(τΣ)

    # Step 4: View precision
    Ω_inv = inv(Ω)

    # Step 5: Posterior returns (master formula)
    # E[R] = inv(τΣ⁻¹ + P'Ω⁻¹P) × (τΣ⁻¹Π + P'Ω⁻¹Q)
    posterior_precision = τΣ_inv + P' * Ω_inv * P
    Σ_post = inv(posterior_precision)
    μ_post = Σ_post * (τΣ_inv * Π + P' * Ω_inv * Q)

    # Step 6: Optimal weights (unconstrained mean-variance)
    # w* = (1/δ) × inv(Σ + Σ_post) × μ_post
    # Simplified: use posterior covariance directly
    w_raw = (1.0 / δ) * inv(Σ) * μ_post

    # Normalize to sum to 1 (long-only constraint approximation)
    w_sum = sum(w_raw)
    w_opt = abs(w_sum) > 1e-12 ? w_raw / w_sum : fill(1.0 / n, n)

    # Step 7: Views tilt (impact of views on expected returns)
    views_tilt = μ_post - Π

    return BlackLittermanResult(μ_post, Σ_post, w_opt, Π, views_tilt)
end

end # module BlackLittermanMod
