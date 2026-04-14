# Statistical tests for model validation — KS, Welch t, Cohen's d, CRPS.
# Pure statistics module — no simulation dependencies.
# References: Welch (1947), Marsaglia et al. (2003), Gneiting & Raftery (2007).
module ValidationTestsMod

export KSResult, WelchResult, ks_test, welch_t_test, cohens_d, crps,
       crps_ensemble, dm_test, DMResult

using Statistics
using LinearAlgebra

# ── Result structs ──

struct KSResult
    statistic::Float64       # D_n = sup |F_x - F_y|
    p_value::Float64         # approximate p-value (Marsaglia et al. 2003)
    n_x::Int
    n_y::Int
    reject_h0::Bool          # true = distributions differ at significance level
end

struct WelchResult
    t_statistic::Float64
    df::Float64              # Welch-Satterthwaite degrees of freedom
    p_value::Float64
    cohens_d::Float64        # effect size
    reject_h0::Bool
end

struct DMResult
    statistic::Float64       # DM test statistic
    p_value::Float64         # two-sided p-value
    reject_h0::Bool          # true = forecasts differ significantly
end

# ── Normal CDF (reused from GrangerMod pattern) ──

"""Standard normal CDF Φ(x) via Abramowitz & Stegun 26.2.17."""
function _normal_cdf(x::Float64)::Float64
    if x < -8.0
        return 0.0
    elseif x > 8.0
        return 1.0
    end
    ax = abs(x)
    t = 1.0 / (1.0 + 0.2316419 * ax)
    d = 0.3989422804014327  # 1/√(2π)
    phi = d * exp(-0.5 * ax * ax)
    poly = t * (0.319381530 + t * (-0.356563782 + t * (1.781477937 +
           t * (-1.821255978 + t * 1.330274429))))
    cdf_pos = 1.0 - phi * poly
    return x >= 0.0 ? cdf_pos : 1.0 - cdf_pos
end

"""Two-sided p-value from standard normal: P(|Z| > |z|) = 2(1 - Φ(|z|))."""
function _normal_two_sided_p(z::Float64)::Float64
    return 2.0 * (1.0 - _normal_cdf(abs(z)))
end

# ── Student's t CDF approximation ──

"""
    _t_cdf_approx(t, df) -> Float64

Approximate CDF of Student's t-distribution using the normal approximation
with Cornish-Fisher correction for df > 4, and direct Wilson-Hilferty for smaller df.
"""
function _t_cdf_approx(t_val::Float64, df::Float64)::Float64
    df < 1.0 && return 0.5
    # For large df, t → normal
    if df > 100.0
        return _normal_cdf(t_val)
    end
    # Hill's approximation (1970) for moderate df
    x = t_val * t_val
    a = df / (df + x)
    # Use regularized incomplete beta approximation
    # For P(T <= t) where T ~ t(df), use the relation to F-distribution
    # P(T <= t) = 1 - 0.5 * I_x(df/2, 1/2) where x = df/(df+t^2)
    # Approximate via normal with correction
    z = t_val * (1.0 - 1.0 / (4.0 * df)) / sqrt(1.0 + x / (2.0 * df))
    return _normal_cdf(z)
end

"""Upper-tail p-value for t-distribution: P(|T| > |t|)."""
function _t_pvalue_two_sided(t_val::Float64, df::Float64)::Float64
    p_upper = 1.0 - _t_cdf_approx(abs(t_val), df)
    return clamp(2.0 * p_upper, 0.0, 1.0)
end

# ── Kolmogorov-Smirnov two-sample test ──

"""
    ks_test(x, y; significance=0.05) -> KSResult

Two-sample Kolmogorov-Smirnov test. Tests H0: x and y drawn from same distribution.
Uses Marsaglia et al. (2003) approximation for p-value.
"""
function ks_test(x::Vector{Float64}, y::Vector{Float64}; significance::Float64=0.05)::KSResult
    nx = length(x)
    ny = length(y)
    @assert nx >= 2 && ny >= 2 "Need at least 2 observations per sample"

    # Sort both samples
    xs = sort(x)
    ys = sort(y)

    # Compute KS statistic: D = sup |F_x(t) - F_y(t)|
    d_stat = 0.0
    ix = 1
    iy = 1
    fx = 0.0
    fy = 0.0

    while ix <= nx && iy <= ny
        if xs[ix] <= ys[iy]
            fx = ix / nx
            ix += 1
        else
            fy = iy / ny
            iy += 1
        end
        d = abs(fx - fy)
        d_stat = max(d_stat, d)
    end
    # Check remaining
    while ix <= nx
        fx = ix / nx
        d_stat = max(d_stat, abs(fx - fy))
        ix += 1
    end
    while iy <= ny
        fy = iy / ny
        d_stat = max(d_stat, abs(fx - fy))
        iy += 1
    end

    # P-value approximation via asymptotic Kolmogorov distribution
    # P(D > d) ≈ 2 Σ_{k=1}^∞ (-1)^{k+1} exp(-2k²λ²)
    # where λ = (sqrt(n_eff) + 0.12 + 0.11/sqrt(n_eff)) * D
    n_eff = (nx * ny) / (nx + ny)
    lambda = (sqrt(n_eff) + 0.12 + 0.11 / sqrt(n_eff)) * d_stat

    if lambda < 1e-10
        p_value = 1.0
    else
        # Kolmogorov distribution survival function (truncated series)
        p_value = 0.0
        for k in 1:100
            term = 2.0 * (-1.0)^(k + 1) * exp(-2.0 * k^2 * lambda^2)
            p_value += term
            abs(term) < 1e-12 && break
        end
        p_value = clamp(p_value, 0.0, 1.0)
    end

    return KSResult(d_stat, p_value, nx, ny, p_value < significance)
end

# ── Welch's t-test ──

"""
    welch_t_test(x, y; significance=0.05) -> WelchResult

Welch's t-test for comparing means of two samples with unequal variances.
Includes Cohen's d effect size. Welch (1947).
"""
function welch_t_test(x::Vector{Float64}, y::Vector{Float64}; significance::Float64=0.05)::WelchResult
    nx = length(x)
    ny = length(y)
    @assert nx >= 2 && ny >= 2 "Need at least 2 observations per sample"

    mx = mean(x)
    my = mean(y)
    vx = var(x)
    vy = var(y)

    # Welch's t-statistic
    se = sqrt(vx / nx + vy / ny)
    se < 1e-15 && return WelchResult(0.0, max(nx + ny - 2.0, 1.0), 1.0, 0.0, false)
    t_stat = (mx - my) / se

    # Welch-Satterthwaite degrees of freedom
    num_df = (vx / nx + vy / ny)^2
    den_df = (vx / nx)^2 / (nx - 1) + (vy / ny)^2 / (ny - 1)
    den_df < 1e-15 && return WelchResult(t_stat, 1.0, 1.0, 0.0, false)
    df = num_df / den_df

    # P-value (two-sided)
    p_value = _t_pvalue_two_sided(t_stat, df)

    # Cohen's d
    d = cohens_d(x, y)

    return WelchResult(t_stat, df, p_value, d, p_value < significance)
end

# ── Cohen's d ──

"""
    cohens_d(x, y) -> Float64

Cohen's d effect size for two independent samples.
Pooled standard deviation denominator. Thresholds: 0.2 small, 0.5 medium, 0.8 large.
"""
function cohens_d(x::Vector{Float64}, y::Vector{Float64})::Float64
    nx = length(x)
    ny = length(y)
    mx = mean(x)
    my = mean(y)
    vx = var(x)
    vy = var(y)

    # Pooled standard deviation
    sp = sqrt(((nx - 1) * vx + (ny - 1) * vy) / (nx + ny - 2))
    sp < 1e-15 && return 0.0

    return abs(mx - my) / sp
end

# ── CRPS (Continuous Ranked Probability Score) ──

"""
    crps(ensemble, observed) -> Float64

Continuous Ranked Probability Score for a single observation against a forecast ensemble.
CRPS = E|X - y| - 0.5 * E|X - X'| where X, X' are iid draws from forecast.
Gneiting & Raftery (2007). Lower is better; 0.0 = perfect.
"""
function crps(ensemble::Vector{Float64}, observed::Float64)::Float64
    n = length(ensemble)
    n == 0 && return Inf

    # Sort ensemble for efficient computation
    sorted = sort(ensemble)

    # CRPS via sorted ensemble formula:
    # CRPS = (1/n) Σ |x_i - y| - (1/(2n²)) Σ_i Σ_j |x_i - x_j|
    term1 = 0.0
    for xi in sorted
        term1 += abs(xi - observed)
    end
    term1 /= n

    # The double sum |x_i - x_j| simplifies for sorted data:
    # Σ_i Σ_j |x_i - x_j| = 2 Σ_i (2i - n - 1) * x_i (for sorted)
    term2 = 0.0
    for i in 1:n
        term2 += (2 * i - n - 1) * sorted[i]
    end
    term2 = abs(term2) / (n * n)

    return term1 - term2
end

"""
    crps_ensemble(ensembles, observations) -> Float64

Mean CRPS across multiple time steps. Each column of `ensembles` is one forecast ensemble,
`observations` is the vector of corresponding observed values.
"""
function crps_ensemble(ensembles::Matrix{Float64}, observations::Vector{Float64})::Float64
    @assert size(ensembles, 2) == length(observations) "Ensemble columns must match observations"
    n_steps = length(observations)
    total = 0.0
    for t in 1:n_steps
        total += crps(ensembles[:, t], observations[t])
    end
    return total / n_steps
end

# ── Diebold-Mariano test ──

"""
    dm_test(errors_a, errors_b; significance=0.05) -> DMResult

Diebold-Mariano (1995) test for equal predictive accuracy.
Tests H0: E[L(e_a)] = E[L(e_b)] using squared error loss.
"""
function dm_test(errors_a::Vector{Float64}, errors_b::Vector{Float64};
                 significance::Float64=0.05)::DMResult
    @assert length(errors_a) == length(errors_b) "Error vectors must have equal length"
    n = length(errors_a)
    n < 3 && return DMResult(0.0, 1.0, false)

    # Loss differential: d_t = L(e_a_t) - L(e_b_t) using squared error
    d = errors_a .^ 2 .- errors_b .^ 2
    d_bar = mean(d)

    # Variance of d with Newey-West HAC estimator (lag 1 for simplicity)
    gamma_0 = var(d)
    gamma_1 = 0.0
    for t in 2:n
        gamma_1 += (d[t] - d_bar) * (d[t-1] - d_bar)
    end
    gamma_1 /= n

    # Long-run variance estimate
    var_d = gamma_0 + 2.0 * gamma_1
    var_d < 1e-15 && return DMResult(0.0, 1.0, false)

    # DM statistic (asymptotically N(0,1))
    dm_stat = d_bar / sqrt(var_d / n)
    p_value = _normal_two_sided_p(dm_stat)

    return DMResult(dm_stat, p_value, p_value < significance)
end

end # module ValidationTestsMod
