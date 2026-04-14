"""
    RiskParityMod — Equal Risk Contribution portfolio optimization.

Zone 3 post-processing module. Reads FROM Monte Carlo covariance, zero SFC risk.

References:
    - Maillard, Roncalli & Teïletche (2010) "The Properties of Equally Weighted
      Risk Contribution Portfolios", Journal of Portfolio Management
    - Qian (2005) "Risk Parity Portfolios", PanAgora Asset Management
"""
module RiskParityMod

using LinearAlgebra: Symmetric, diag

export risk_parity_weights, portfolio_risk, risk_contributions, RiskParityResult

"""
    RiskParityResult — Output of risk parity optimization.
"""
struct RiskParityResult
    weights::Vector{Float64}
    risk_contributions::Vector{Float64}
    portfolio_volatility::Float64
    iterations::Int
    converged::Bool
end

"""
    portfolio_risk(w, Σ) -> Float64

Total portfolio volatility: σ_p = √(w' Σ w).
"""
function portfolio_risk(w::Vector{Float64}, Σ::Matrix{Float64})::Float64
    return sqrt(w' * Σ * w)
end

"""
    risk_contributions(w, Σ) -> Vector{Float64}

Per-asset risk contribution: RC_i = w_i * (Σw)_i / σ_p.
Sum of RC equals σ_p.
"""
function risk_contributions(w::Vector{Float64}, Σ::Matrix{Float64})::Vector{Float64}
    σ_p = portfolio_risk(w, Σ)
    if σ_p < 1e-12 || !isfinite(σ_p)
        return zeros(length(w))
    end
    marginal = Σ * w
    rc = w .* marginal ./ σ_p
    # Guard against NaN/Inf from numerical edge cases
    for i in eachindex(rc)
        if !isfinite(rc[i])
            rc[i] = 0.0
        end
    end
    return rc
end

"""
    risk_parity_weights(Σ; tol=1e-8, max_iter=500) -> RiskParityResult

Compute risk parity weights where each asset contributes equally to portfolio risk.

Uses cyclical coordinate descent (Maillard et al. 2010):
iteratively adjust each weight so its risk contribution equals the target (1/N of total).
"""
function risk_parity_weights(Σ::Matrix{Float64};
                              tol::Float64=1e-8, max_iter::Int=500)::RiskParityResult
    n = size(Σ, 1)
    @assert size(Σ, 2) == n "Covariance matrix must be square"
    @assert all(diag(Σ) .> 0) "All variances must be positive"

    # Initialize with inverse-volatility weights
    vol = sqrt.(diag(Σ))
    w = (1.0 ./ vol) ./ sum(1.0 ./ vol)

    converged = false
    iter = 0

    for k in 1:max_iter
        iter = k
        rc = risk_contributions(w, Σ)
        σ_p = portfolio_risk(w, Σ)
        target_rc = σ_p / n

        # Check convergence: all risk contributions equal
        if maximum(abs.(rc .- target_rc)) < tol * σ_p
            converged = true
            break
        end

        # Update weights: w_i ∝ w_i * target_rc / rc_i
        for i in 1:n
            if rc[i] > 1e-12
                w[i] *= target_rc / rc[i]
            end
        end
        # Normalize
        w ./= sum(w)
    end

    final_rc = risk_contributions(w, Σ)
    final_σ = portfolio_risk(w, Σ)

    return RiskParityResult(w, final_rc, final_σ, iter, converged)
end

end # module RiskParityMod
