"""
    VaREngineMod — Value-at-Risk, Expected Shortfall, Component VaR.

Zone 3 post-processing module. Reads FROM Monte Carlo output, zero SFC risk.
Uses only Statistics and LinearAlgebra (stdlib).

References:
    - Jorion (2006) Value at Risk: The New Benchmark, 3rd ed.
    - RiskMetrics (1997) J.P. Morgan Technical Document
    - Rockafellar & Uryasev (2002) "Conditional Value-at-Risk", JBF
    - Basel Committee (2019) BCBS d457 "Minimum Capital Requirements for Market Risk"
"""
module VaREngineMod

using Statistics: mean, std

export historical_var, parametric_var, expected_shortfall,
       component_var, stress_var, portfolio_var_from_returns,
       VaRResult

"""Standard normal quantile via rational approximation (Peter Acklam 2003).

Absolute error < 1.15e-9 for 0 < p < 1. Handles both tails via symmetry.
"""
function _normal_quantile(p::Float64)::Float64
    @assert 0.0 < p < 1.0
    # Use symmetry: Φ⁻¹(p) = -Φ⁻¹(1-p)
    if p > 0.5
        return -_normal_quantile(1.0 - p)
    end
    if p == 0.5
        return 0.0
    end

    # Coefficients for central region
    a1 = -3.969683028665376e+01
    a2 =  2.209460984245205e+02
    a3 = -2.759285104469687e+02
    a4 =  1.383577518672690e+02
    a5 = -3.066479806614716e+01
    a6 =  2.506628277459239e+00
    b1 = -5.447609879822406e+01
    b2 =  1.615858368580409e+02
    b3 = -1.556989798598866e+02
    b4 =  6.680131188771972e+01
    b5 = -1.328068155288572e+01

    # Coefficients for tail region
    c1 = -7.784894002430293e-03
    c2 = -3.223964580411365e-01
    c3 = -2.400758277161838e+00
    c4 = -2.549732539343734e+00
    c5 =  4.374664141464968e+00
    c6 =  2.938163982698783e+00
    d1 =  7.784695709041462e-03
    d2 =  3.224671290700398e-01
    d3 =  2.445134137142996e+00
    d4 =  3.754408661907416e+00

    if p >= 0.02425
        # Central region: 0.02425 <= p <= 0.5
        q = p - 0.5
        r = q * q
        return (((((a1*r + a2)*r + a3)*r + a4)*r + a5)*r + a6) * q /
               (((((b1*r + b2)*r + b3)*r + b4)*r + b5)*r + 1.0)
    else
        # Lower tail: 0 < p < 0.02425
        q = sqrt(-2.0 * log(p))
        return (((((c1*q + c2)*q + c3)*q + c4)*q + c5)*q + c6) /
               ((((d1*q + d2)*q + d3)*q + d4)*q + 1.0)
    end
end

struct VaRResult
    var_95::Float64
    var_99::Float64
    cvar_95::Float64
    cvar_99::Float64
    method::String
end

"""
    historical_var(returns, α) -> Float64

Historical simulation VaR at confidence level α.
VaR is the loss at the α-th percentile (positive number = loss).
"""
function historical_var(returns::Vector{Float64}, α::Float64)::Float64
    @assert 0.0 < α < 1.0 "Confidence level must be in (0, 1)"
    @assert length(returns) >= 10 "Need at least 10 observations"
    sorted = sort(returns)
    idx = max(1, Int(floor(length(sorted) * (1.0 - α))))
    return -sorted[idx]
end

"""
    parametric_var(μ, σ, α) -> Float64

Parametric (variance-covariance) VaR assuming normal distribution.
"""
function parametric_var(μ::Float64, σ::Float64, α::Float64)::Float64
    @assert σ > 0 "Standard deviation must be positive"
    @assert 0.0 < α < 1.0 "Confidence level must be in (0, 1)"
    z = _normal_quantile(α)  # e.g., 1.6449 for α=0.95
    return z * σ - μ
end

"""
    expected_shortfall(returns, α) -> Float64

Expected Shortfall (CVaR) — mean of losses beyond VaR threshold.
Coherent risk measure (Rockafellar & Uryasev 2002).
"""
function expected_shortfall(returns::Vector{Float64}, α::Float64)::Float64
    @assert 0.0 < α < 1.0 "Confidence level must be in (0, 1)"
    @assert length(returns) >= 10 "Need at least 10 observations"
    sorted = sort(returns)
    cutoff = max(1, Int(floor(length(sorted) * (1.0 - α))))
    tail = sorted[1:cutoff]
    return -mean(tail)
end

"""
    component_var(weights, cov_matrix, α) -> Vector{Float64}

Component VaR — each asset's contribution to portfolio VaR.
Sum of component VaRs equals total portfolio VaR.
"""
function component_var(weights::Vector{Float64}, cov_matrix::Matrix{Float64},
                       α::Float64)::Vector{Float64}
    @assert length(weights) == size(cov_matrix, 1) "Dimension mismatch"
    @assert 0.0 < α < 1.0 "Confidence level must be in (0, 1)"

    port_var = sqrt(weights' * cov_matrix * weights)
    z = _normal_quantile(α)
    marginal = cov_matrix * weights / port_var
    return weights .* marginal .* z
end

"""
    stress_var(baseline_returns, stress_returns) -> VaRResult

Compute VaR under stress scenario. Uses stressed return distribution
from GUHMM crisis simulations (CD-1 through CD-7).
"""
function stress_var(baseline_returns::Vector{Float64},
                    stress_returns::Vector{Float64})::VaRResult
    combined = vcat(baseline_returns, stress_returns)
    return VaRResult(
        historical_var(combined, 0.95),
        historical_var(combined, 0.99),
        expected_shortfall(combined, 0.95),
        expected_shortfall(combined, 0.99),
        "stress_combined",
    )
end

"""
    portfolio_var_from_returns(returns_matrix; weights) -> VaRResult

Compute portfolio VaR from a matrix of returns (rows = observations, cols = assets).
Equal-weighted portfolio assumed unless weights provided.
"""
function portfolio_var_from_returns(returns_matrix::Matrix{Float64};
                                    weights::Union{Nothing,Vector{Float64}}=nothing)::VaRResult
    n_obs, n_assets = size(returns_matrix)
    @assert n_obs >= 10 "Need at least 10 observations"

    w = isnothing(weights) ? fill(1.0 / n_assets, n_assets) : weights
    @assert length(w) == n_assets "Weight dimension mismatch"

    port_returns = returns_matrix * w

    return VaRResult(
        historical_var(port_returns, 0.95),
        historical_var(port_returns, 0.99),
        expected_shortfall(port_returns, 0.95),
        expected_shortfall(port_returns, 0.99),
        "historical_simulation",
    )
end

end # module VaREngineMod
