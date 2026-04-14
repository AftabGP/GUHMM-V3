# Granger Causality Test — bivariate VAR with F-test.
# Pure statistics module — no simulation dependencies.
# THE PILLAR 5 TEST: do swap rates Granger-cause bond yields?
module GrangerMod

export GrangerResult, granger_causality_test

using LinearAlgebra

# ── Result struct ──

struct GrangerResult
    direction::String        # "X → Y" or "Y → X"
    f_statistic::Float64
    p_value_approx::Float64  # approximation via regularized incomplete beta
    lag_order::Int
    n_obs::Int
    reject_h0::Bool          # true = Granger causality detected at significance level
end

# ── OLS helper ──

"""Fit OLS: Y = X * β, return (β, residuals, SSE)."""
function ols_fit(Y::Vector{Float64}, X::Matrix{Float64})
    # Use normal equations with regularization for numerical stability
    XtX = X' * X
    XtX_reg = XtX + 1e-12 * I
    beta = XtX_reg \ (X' * Y)
    residuals = Y - X * beta
    sse = dot(residuals, residuals)
    return (beta, residuals, sse)
end

# ── Lag matrix construction ──

"""Build lag matrix: for series z of length T, create [z_{t-1}, z_{t-2}, ..., z_{t-p}]."""
function lag_matrix(z::Vector{Float64}, p::Int)
    T = length(z)
    n = T - p
    L = Matrix{Float64}(undef, n, p)
    for lag in 1:p
        for t in 1:n
            L[t, lag] = z[t + p - lag]
        end
    end
    return L
end

# ── BIC for lag selection ──

"""Compute BIC for unrestricted VAR(p) model: y_t = a0 + a*y_lags + b*x_lags."""
function var_bic(y::Vector{Float64}, x::Vector{Float64}, p::Int)::Float64
    T = length(y)
    n = T - p
    n < 2 * p + 2 && return Inf

    y_dep = y[(p+1):T]
    y_lags = lag_matrix(y, p)
    x_lags = lag_matrix(x, p)
    X = hcat(ones(n), y_lags, x_lags)  # intercept + own lags + cross lags

    _, _, sse = ols_fit(y_dep, X)
    k = 2 * p + 1  # number of parameters
    sse < 1e-30 && return -Inf
    return n * log(sse / n) + k * log(n)
end

# ── F-distribution p-value approximation ──

"""Standard normal CDF Φ(x) via Abramowitz & Stegun 26.2.17 (|error| < 7.5e-8)."""
function _normal_cdf(x::Float64)::Float64
    if x < -8.0
        return 0.0
    elseif x > 8.0
        return 1.0
    end
    # For negative x, use symmetry: Φ(-x) = 1 - Φ(x)
    ax = abs(x)
    t = 1.0 / (1.0 + 0.2316419 * ax)
    d = 0.3989422804014327  # 1/√(2π)
    phi = d * exp(-0.5 * ax * ax)
    poly = t * (0.319381530 + t * (-0.356563782 + t * (1.781477937 +
           t * (-1.821255978 + t * 1.330274429))))
    cdf_pos = 1.0 - phi * poly
    return x >= 0.0 ? cdf_pos : 1.0 - cdf_pos
end

"""
    f_pvalue_approx(f_stat, df1, df2) -> Float64

Approximate upper-tail p-value of F-distribution using
the Wilson-Hilferty transformation to normal.
"""
function f_pvalue_approx(f_stat::Float64, df1::Int, df2::Int)::Float64
    f_stat <= 0.0 && return 1.0
    df1 < 1 || df2 < 1 && return 1.0

    # Transform F to approximate normal via Wilson-Hilferty
    a = df1 / 1.0
    b = df2 / 1.0
    x = f_stat

    # Use Abramowitz & Stegun approximation
    num = (x * a / b)^(1.0/3.0) * (1.0 - 2.0/(9.0*b)) - (1.0 - 2.0/(9.0*a))
    den = sqrt(2.0/(9.0*a) + (x * a / b)^(2.0/3.0) * 2.0/(9.0*b))

    abs(den) < 1e-15 && return 0.5
    z = num / den

    # Upper-tail probability: P(Z > z) = 1 - Φ(z)
    p_normal = 1.0 - _normal_cdf(z)
    return clamp(p_normal, 0.0, 1.0)
end

# ── Main function ──

"""
    granger_causality_test(x, y; max_lag=4, significance=0.05)

Test Granger causality in both directions between time series x and y.

Returns (x_causes_y::GrangerResult, y_causes_x::GrangerResult).

Algorithm:
1. Select optimal lag p by BIC (1 to max_lag)
2. Restricted model:   y_t = a0 + Σ a_k·y_{t-k}
3. Unrestricted model:  y_t = a0 + Σ a_k·y_{t-k} + Σ b_k·x_{t-k}
4. F-test: F = ((SSE_r - SSE_u)/p) / (SSE_u/(T-2p-1))
"""
function granger_causality_test(x::Vector{Float64}, y::Vector{Float64};
                                 max_lag::Int=4, significance::Float64=0.05)
    @assert length(x) == length(y) "x and y must have equal length"
    T = length(x)
    @assert T > 2 * max_lag + 2 "Not enough observations for max_lag=$max_lag"

    # Select optimal lag by BIC
    best_p = 1
    best_bic = Inf
    for p in 1:max_lag
        bic_val = var_bic(y, x, p)
        if bic_val < best_bic
            best_bic = bic_val
            best_p = p
        end
    end
    p = best_p

    # Test X → Y
    xy_result = _granger_one_direction(x, y, p, significance, "X → Y")

    # Test Y → X
    yx_result = _granger_one_direction(y, x, p, significance, "Y → X")

    return (xy_result, yx_result)
end

"""Test one direction of Granger causality: does `cause` Granger-cause `effect`?"""
function _granger_one_direction(cause::Vector{Float64}, effect::Vector{Float64},
                                 p::Int, significance::Float64, label::String)
    T = length(effect)
    n = T - p

    effect_dep = effect[(p+1):T]
    effect_lags = lag_matrix(effect, p)
    cause_lags = lag_matrix(cause, p)

    # Restricted model: effect_t = a0 + Σ a_k·effect_{t-k}
    X_r = hcat(ones(n), effect_lags)
    _, _, sse_r = ols_fit(effect_dep, X_r)

    # Unrestricted model: effect_t = a0 + Σ a_k·effect_{t-k} + Σ b_k·cause_{t-k}
    X_u = hcat(ones(n), effect_lags, cause_lags)
    _, _, sse_u = ols_fit(effect_dep, X_u)

    # F-statistic
    df1 = p
    df2 = n - 2 * p - 1
    df2 < 1 && return GrangerResult(label, 0.0, 1.0, p, n, false)

    f_stat = sse_u > 1e-30 ? ((sse_r - sse_u) / df1) / (sse_u / df2) : 0.0
    f_stat = max(f_stat, 0.0)

    p_value = f_pvalue_approx(f_stat, df1, df2)
    reject = p_value < significance

    return GrangerResult(label, f_stat, p_value, p, n, reject)
end

end # module GrangerMod
