# Benchmark forecast models for validation comparison.
# Random walk, AR(1), historical mean — baseline models that GUHMM must beat.
# Reference: Diebold & Mariano (1995), Drehmann & Juselius (2014).
module BenchmarksMod

export BenchmarkForecast, BenchmarkComparison,
       random_walk_forecast, ar1_forecast, mean_forecast,
       compare_benchmarks, compute_auroc

using Statistics
using LinearAlgebra

# ── Structs ──

struct BenchmarkForecast
    model::String             # "random_walk", "ar1", "mean"
    predictions::Vector{Float64}
    rmse::Float64
    mae::Float64
end

struct BenchmarkComparison
    scenario_id::String
    guhmm_rmse::Float64
    rw_rmse::Float64
    ar1_rmse::Float64
    mean_rmse::Float64
    guhmm_wins::Bool          # true = GUHMM has lowest RMSE
    best_model::String        # which model had lowest RMSE
end

# ── Random Walk (naive forecast) ──

"""
    random_walk_forecast(history, horizon) -> BenchmarkForecast

Forecast = last observed value repeated. The simplest possible benchmark.
If GUHMM can't beat this, the model adds no value.
"""
function random_walk_forecast(history::Vector{Float64}, horizon::Int)::BenchmarkForecast
    @assert length(history) >= 1 "Need at least 1 observation"
    last_val = history[end]
    predictions = fill(last_val, horizon)
    return BenchmarkForecast("random_walk", predictions, 0.0, 0.0)
end

# ── AR(1) forecast ──

"""
    ar1_forecast(history, horizon) -> BenchmarkForecast

AR(1) model: y_t = α + β*y_{t-1} + ε. OLS estimation on history,
then iterated forward `horizon` steps.
"""
function ar1_forecast(history::Vector{Float64}, horizon::Int)::BenchmarkForecast
    n = length(history)
    @assert n >= 3 "Need at least 3 observations for AR(1)"

    # OLS: y_t = α + β * y_{t-1}
    y = history[2:n]
    x = hcat(ones(n - 1), history[1:n-1])

    # Normal equations with regularization
    xtx = x' * x + 1e-12 * I
    beta = xtx \ (x' * y)
    alpha = beta[1]
    phi = beta[2]

    # Clamp phi to prevent explosive forecasts
    phi = clamp(phi, -0.99, 0.99)

    # Iterated forecast
    predictions = Vector{Float64}(undef, horizon)
    prev = history[end]
    for h in 1:horizon
        pred = alpha + phi * prev
        predictions[h] = pred
        prev = pred
    end

    return BenchmarkForecast("ar1", predictions, 0.0, 0.0)
end

# ── Historical Mean forecast ──

"""
    mean_forecast(history, horizon) -> BenchmarkForecast

Forecast = mean of training period repeated. Captures level but no dynamics.
"""
function mean_forecast(history::Vector{Float64}, horizon::Int)::BenchmarkForecast
    @assert length(history) >= 1 "Need at least 1 observation"
    m = mean(history)
    predictions = fill(m, horizon)
    return BenchmarkForecast("mean", predictions, 0.0, 0.0)
end

# ── Scoring ──

"""Compute RMSE between predictions and actuals."""
function _rmse(predictions::Vector{Float64}, actuals::Vector{Float64})::Float64
    n = min(length(predictions), length(actuals))
    n == 0 && return Inf
    sse = 0.0
    for i in 1:n
        sse += (predictions[i] - actuals[i])^2
    end
    return sqrt(sse / n)
end

"""Compute MAE between predictions and actuals."""
function _mae(predictions::Vector{Float64}, actuals::Vector{Float64})::Float64
    n = min(length(predictions), length(actuals))
    n == 0 && return Inf
    sae = 0.0
    for i in 1:n
        sae += abs(predictions[i] - actuals[i])
    end
    return sae / n
end

# ── Benchmark comparison ──

"""
    compare_benchmarks(guhmm_predictions, actuals, history, scenario_id) -> BenchmarkComparison

Compare GUHMM predictions against 3 benchmark models on the same out-of-sample period.
"""
function compare_benchmarks(guhmm_predictions::Vector{Float64},
                            actuals::Vector{Float64},
                            history::Vector{Float64},
                            scenario_id::String)::BenchmarkComparison
    horizon = length(actuals)

    # Generate benchmark forecasts
    rw = random_walk_forecast(history, horizon)
    ar = ar1_forecast(history, horizon)
    mn = mean_forecast(history, horizon)

    # Score all models
    guhmm_rmse = _rmse(guhmm_predictions, actuals)
    rw_rmse = _rmse(rw.predictions, actuals)
    ar_rmse = _rmse(ar.predictions, actuals)
    mean_rmse = _rmse(mn.predictions, actuals)

    # Find best model
    rmses = Dict("guhmm" => guhmm_rmse, "random_walk" => rw_rmse,
                 "ar1" => ar_rmse, "mean" => mean_rmse)
    best = "guhmm"
    best_val = guhmm_rmse
    for (name, val) in rmses
        if val < best_val
            best_val = val
            best = name
        end
    end

    return BenchmarkComparison(scenario_id, guhmm_rmse, rw_rmse, ar_rmse, mean_rmse,
                               best == "guhmm", best)
end

# ── AUROC for binary crisis prediction ──

"""
    compute_auroc(scores, labels) -> Float64

Area Under ROC Curve for binary crisis classification.
`scores`: predicted crisis probability (higher = more likely crisis).
`labels`: true binary labels (1.0 = crisis, 0.0 = no crisis).
Uses the Mann-Whitney U statistic formulation.
Drehmann & Juselius (2014): BIS credit gap achieves AUROC 0.83-0.85.
"""
function compute_auroc(scores::Vector{Float64}, labels::Vector{Float64})::Float64
    n = length(scores)
    @assert n == length(labels) "Scores and labels must have equal length"
    n == 0 && return 0.5

    # Separate positive and negative scores
    pos_scores = Float64[]
    neg_scores = Float64[]
    for i in 1:n
        if labels[i] > 0.5
            push!(pos_scores, scores[i])
        else
            push!(neg_scores, scores[i])
        end
    end

    n_pos = length(pos_scores)
    n_neg = length(neg_scores)
    (n_pos == 0 || n_neg == 0) && return 0.5

    # Mann-Whitney U: count concordant pairs
    u = 0.0
    for sp in pos_scores
        for sn in neg_scores
            if sp > sn
                u += 1.0
            elseif sp == sn
                u += 0.5
            end
        end
    end

    return u / (n_pos * n_neg)
end

end # module BenchmarksMod
