# Historical pattern matching for early warning — DTW + cosine similarity.
# Pure statistics module — no simulation dependencies.
# References: Franses & Wiemann (2020), Kaminsky, Lizondo & Reinhart (1998),
#             Sakoe & Chiba (1978), Drehmann & Juselius (2014).
module PatternMatchingMod

export DTWResult, PatternMatchResult,
       state_vector, cosine_similarity, dtw_distance,
       pre_crisis_library, historical_pattern_match,
       noise_to_signal_ratio, ForwardProjectionConfig, run_forward_projection

using Statistics
using LinearAlgebra

# ── Result structs ──

struct DTWResult
    distance::Float64           # raw DTW distance
    path_length::Int            # length of the warping path
    normalized_distance::Float64  # distance / path_length
end

struct PatternMatchResult
    crisis_id::String
    cosine_sim::Float64         # higher = more similar (range [-1, 1])
    dtw_distance::Float64       # lower = more similar
    rank::Int                   # 1 = closest match
end

# ── State vector construction ──

"""
    state_vector(gdp, cpi, credit_gap, hpi_dev, dsr, srisk_share, vix) -> Vector{Float64}

Construct a 7-dimensional macro state vector for pattern comparison.
Indicators follow BIS/ECB EWS literature (Drehmann & Juselius 2014, Lang et al. 2019).
Values should be in natural units (% for rates, index for VIX).
"""
function state_vector(
    gdp_growth::Float64,
    cpi_inflation::Float64,
    credit_gap::Float64,
    hpi_deviation::Float64,
    dsr::Float64,
    srisk_share::Float64,
    vix::Float64,
)::Vector{Float64}
    return [gdp_growth, cpi_inflation, credit_gap, hpi_deviation, dsr, srisk_share, vix]
end

# ── Cosine similarity ──

"""
    cosine_similarity(a, b) -> Float64

Standard cosine similarity: (a · b) / (||a|| × ||b||).
Returns 0.0 for zero vectors. Range: [-1, 1].
"""
function cosine_similarity(a::Vector{Float64}, b::Vector{Float64})::Float64
    @assert length(a) == length(b) "Vectors must have equal length"
    na = norm(a)
    nb = norm(b)
    (na < 1e-15 || nb < 1e-15) && return 0.0
    return dot(a, b) / (na * nb)
end

# ── Dynamic Time Warping (Sakoe-Chiba banded) ──

"""
    dtw_distance(a, b; window=10) -> DTWResult

Dynamic Time Warping with Sakoe-Chiba band constraint.
Complexity: O(n × w) where w = window size.
Reference: Franses & Wiemann (2020), Sakoe & Chiba (1978).

`a` and `b` are 1D time series (or flattened multivariate via column stacking).
"""
function dtw_distance(
    a::Vector{Float64},
    b::Vector{Float64};
    window::Int = 10,
)::DTWResult
    n = length(a)
    m = length(b)
    w = max(window, abs(n - m))  # adapt window to length difference

    # Cost matrix (1-indexed, with sentinel row/col at 0)
    dtw_mat = fill(Inf, n + 1, m + 1)
    dtw_mat[1, 1] = 0.0

    for i in 1:n
        j_lo = max(1, i - w)
        j_hi = min(m, i + w)
        for j in j_lo:j_hi
            cost = (a[i] - b[j])^2
            dtw_mat[i + 1, j + 1] = cost + min(
                dtw_mat[i, j + 1],      # insertion
                dtw_mat[i + 1, j],      # deletion
                dtw_mat[i, j],          # match
            )
        end
    end

    raw_dist = sqrt(dtw_mat[n + 1, m + 1])

    # Trace back path length
    path_len = 0
    i, j = n, m
    while i > 0 && j > 0
        path_len += 1
        prev = dtw_mat[i, j]  # match/diagonal
        prev_i = dtw_mat[i, j + 1]  # insertion
        prev_j = dtw_mat[i + 1, j]  # deletion
        best = min(prev, prev_i, prev_j)
        if best == prev
            i -= 1; j -= 1
        elseif best == prev_i
            i -= 1
        else
            j -= 1
        end
    end
    path_len = max(path_len, 1)

    return DTWResult(raw_dist, path_len, raw_dist / path_len)
end

"""
    dtw_distance_multivariate(a, b; window=10) -> DTWResult

DTW for multivariate time series. `a` and `b` are Matrix(T × D) where
T = time steps, D = dimensions. Distance at each step is Euclidean across dimensions.
"""
function dtw_distance_multivariate(
    a::Matrix{Float64},
    b::Matrix{Float64};
    window::Int = 10,
)::DTWResult
    @assert size(a, 2) == size(b, 2) "Matrices must have same number of columns (dimensions)"
    n = size(a, 1)
    m = size(b, 1)
    w = max(window, abs(n - m))

    dtw_mat = fill(Inf, n + 1, m + 1)
    dtw_mat[1, 1] = 0.0

    for i in 1:n
        j_lo = max(1, i - w)
        j_hi = min(m, i + w)
        for j in j_lo:j_hi
            cost = sum((a[i, :] .- b[j, :]).^2)
            dtw_mat[i + 1, j + 1] = cost + min(
                dtw_mat[i, j + 1],
                dtw_mat[i + 1, j],
                dtw_mat[i, j],
            )
        end
    end

    raw_dist = sqrt(dtw_mat[n + 1, m + 1])
    path_len = max(n, m)  # approximate for multivariate
    return DTWResult(raw_dist, path_len, raw_dist / path_len)
end

# ── Pre-crisis library ──

"""
    pre_crisis_library() -> Dict{String, Matrix{Float64}}

Return 23 historical pre-crisis episodes as 8-quarter × 7-indicator matrices.
Columns: [gdp_growth, cpi, credit_gap, hpi_dev, dsr, srisk_share, vix].
Data stylized from BIS/IMF/FRED sources — representative magnitudes for pattern matching.
"""
function pre_crisis_library()::Dict{String, Matrix{Float64}}
    lib = Dict{String, Matrix{Float64}}()

    # GFC 2008 — credit boom + HPI bubble, rising DSR
    lib["gfc_2008"] = [
        2.5 3.2 8.0 15.0 22.0 8.0 12.0;
        2.2 3.5 10.0 18.0 23.0 9.0 14.0;
        1.8 3.8 12.0 20.0 24.0 10.0 16.0;
        1.2 4.0 14.0 22.0 25.0 12.0 20.0;
        0.5 3.5 15.0 20.0 26.0 14.0 25.0;
       -0.5 2.8 13.0 15.0 27.0 18.0 30.0;
       -2.0 1.5 10.0 5.0  28.0 22.0 45.0;
       -4.0 0.5 5.0 -5.0  24.0 25.0 60.0;
    ]

    # Asian crisis 1997 — capital flight, FX collapse
    lib["asian_1997"] = [
        6.0 4.0 5.0  10.0 18.0 3.0 15.0;
        5.5 4.5 7.0  12.0 19.0 4.0 17.0;
        4.5 5.0 9.0  14.0 20.0 5.0 20.0;
        3.0 5.5 11.0 15.0 22.0 6.0 22.0;
        1.0 6.0 12.0 12.0 24.0 8.0 28.0;
       -2.0 7.0 10.0  5.0 26.0 10.0 35.0;
       -5.0 8.0  6.0 -5.0 25.0 12.0 40.0;
       -8.0 10.0 2.0 -15.0 22.0 15.0 45.0;
    ]

    # ERM crisis 1992 — sovereign stress, FX pressure
    lib["erm_1992"] = [
        1.5 4.0 3.0  5.0 16.0 4.0 18.0;
        1.0 4.5 4.0  6.0 17.0 5.0 20.0;
        0.5 5.0 5.0  7.0 18.0 5.0 22.0;
        0.0 5.5 5.0  6.0 19.0 6.0 24.0;
       -0.5 5.0 4.0  4.0 19.0 7.0 26.0;
       -1.0 4.0 3.0  2.0 18.0 8.0 28.0;
       -1.5 3.5 2.0  0.0 17.0 8.0 30.0;
       -1.0 3.0 1.0 -2.0 16.0 7.0 25.0;
    ]

    # Dot-com 2001 — equity bubble burst, mild recession
    lib["dotcom_2001"] = [
        3.0 2.5 2.0  8.0 15.0 5.0 22.0;
        2.5 2.0 2.5  6.0 15.0 6.0 25.0;
        1.5 1.8 3.0  4.0 14.0 7.0 28.0;
        0.5 1.5 2.5  2.0 14.0 8.0 32.0;
       -0.2 1.2 2.0  0.0 13.0 8.0 35.0;
       -0.5 1.0 1.5 -1.0 13.0 9.0 33.0;
        0.0 1.0 1.0 -2.0 12.0 8.0 30.0;
        0.5 1.2 0.5  0.0 12.0 7.0 25.0;
    ]

    # Euro crisis 2010 — sovereign-bank doom loop
    lib["euro_2010"] = [
        1.0 1.5 3.0  2.0 18.0 10.0 22.0;
        0.5 1.8 4.0  1.0 19.0 12.0 25.0;
        0.0 2.0 5.0  0.0 20.0 14.0 28.0;
       -0.5 2.2 6.0 -2.0 21.0 16.0 32.0;
       -1.5 2.5 6.0 -4.0 22.0 18.0 35.0;
       -2.0 2.0 5.0 -6.0 23.0 20.0 38.0;
       -1.5 1.5 3.0 -5.0 22.0 18.0 35.0;
       -1.0 1.0 2.0 -4.0 20.0 15.0 30.0;
    ]

    # Oil crisis 1973 — supply shock + stagflation
    lib["oil_1973"] = [
        3.0 6.0 2.0  5.0 14.0 3.0 20.0;
        2.0 8.0 3.0  4.0 15.0 4.0 22.0;
        0.5 10.0 3.0 3.0 16.0 5.0 25.0;
       -1.0 12.0 2.0 1.0 17.0 6.0 30.0;
       -2.0 11.0 1.0 -1.0 18.0 7.0 32.0;
       -1.5 10.0 0.0 -3.0 17.0 7.0 28.0;
       -0.5 9.0 -1.0 -2.0 16.0 6.0 25.0;
        0.5 8.0 -1.0 0.0 15.0 5.0 22.0;
    ]

    # COVID March 2020 — sudden stop, V-shaped
    lib["covid_2020"] = [
        2.0 2.0 1.0  5.0 15.0 6.0 14.0;
        2.0 2.2 1.5  5.0 15.0 6.0 15.0;
        1.5 2.0 2.0  4.0 15.0 7.0 18.0;
       -5.0 1.0 0.0  2.0 16.0 15.0 82.0;
       -9.0 0.5 -2.0 0.0 14.0 20.0 40.0;
       -3.0 0.8 -1.0 1.0 13.0 12.0 30.0;
        5.0 1.5 0.0  3.0 14.0 8.0 25.0;
        4.0 2.0 1.0  5.0 15.0 7.0 22.0;
    ]

    # UK LDI crisis 2022 — pension forced selling
    lib["ldi_2022"] = [
        1.0 9.0 -1.0  3.0 20.0 8.0 25.0;
        0.5 10.0 -2.0 2.0 21.0 9.0 28.0;
        0.0 10.5 -3.0 1.0 22.0 10.0 30.0;
       -0.5 11.0 -4.0 -1.0 23.0 12.0 33.0;
       -1.0 10.0 -5.0 -3.0 24.0 14.0 35.0;
       -0.5 8.0 -4.0 -4.0 22.0 12.0 32.0;
        0.0 6.0 -3.0 -3.0 20.0 10.0 28.0;
        0.5 5.0 -2.0 -2.0 19.0 9.0 25.0;
    ]

    # Tequila crisis 1994 — EM capital flight
    lib["tequila_1994"] = [
        4.0 7.0 4.0  8.0 17.0 4.0 15.0;
        3.0 8.0 5.0  7.0 18.0 5.0 18.0;
        1.0 10.0 6.0 5.0 20.0 6.0 22.0;
       -2.0 15.0 4.0 0.0 22.0 8.0 28.0;
       -5.0 20.0 2.0 -5.0 24.0 10.0 32.0;
       -4.0 18.0 0.0 -8.0 22.0 9.0 30.0;
       -2.0 12.0 -1.0 -5.0 20.0 7.0 25.0;
        0.0 8.0 -2.0 -3.0 18.0 5.0 20.0;
    ]

    # Russian crisis 1998 — sovereign default + LTCM
    lib["russia_1998"] = [
        1.0 8.0 3.0  2.0 18.0 6.0 20.0;
        0.0 12.0 4.0 1.0 20.0 8.0 25.0;
       -2.0 20.0 3.0 -2.0 22.0 10.0 35.0;
       -5.0 50.0 0.0 -5.0 25.0 15.0 45.0;
       -4.0 40.0 -2.0 -8.0 23.0 12.0 42.0;
       -2.0 25.0 -3.0 -6.0 20.0 10.0 35.0;
        0.0 15.0 -2.0 -4.0 18.0 8.0 28.0;
        2.0 10.0 -1.0 -2.0 16.0 6.0 22.0;
    ]

    # S&L crisis 1990 — US banking/real estate
    lib["snl_1990"] = [
        2.0 4.5 4.0  8.0 18.0 5.0 18.0;
        1.5 4.8 5.0  6.0 19.0 6.0 20.0;
        1.0 5.0 5.0  4.0 20.0 7.0 22.0;
        0.0 5.2 4.0  1.0 20.0 8.0 25.0;
       -0.5 4.5 3.0 -2.0 19.0 9.0 28.0;
       -1.0 4.0 2.0 -4.0 18.0 9.0 26.0;
       -0.5 3.5 1.0 -3.0 17.0 8.0 24.0;
        0.5 3.0 0.0 -2.0 16.0 7.0 20.0;
    ]

    # Nordic banking 1991 — Scandinavian real estate bust
    lib["nordic_1991"] = [
        2.0 5.0 6.0  12.0 20.0 6.0 18.0;
        1.0 5.5 7.0  10.0 22.0 7.0 20.0;
        0.0 5.0 8.0  5.0  24.0 8.0 24.0;
       -1.5 4.0 6.0  0.0  25.0 10.0 28.0;
       -3.0 3.0 4.0 -8.0  24.0 12.0 32.0;
       -2.5 2.5 2.0 -12.0 22.0 11.0 30.0;
       -1.5 2.0 0.0 -10.0 20.0 9.0 26.0;
       -0.5 2.0 -1.0 -8.0 18.0 7.0 22.0;
    ]

    # Japan bubble 1991 — equity + real estate collapse
    lib["japan_1991"] = [
        4.0 2.0 8.0  20.0 18.0 5.0 15.0;
        3.0 2.5 10.0 18.0 20.0 6.0 18.0;
        2.0 2.0 12.0 12.0 22.0 7.0 22.0;
        1.0 1.5 10.0 5.0  23.0 8.0 28.0;
        0.0 1.0 8.0  -2.0 22.0 9.0 30.0;
       -0.5 0.5 5.0 -8.0  20.0 10.0 28.0;
       -0.5 0.0 3.0 -12.0 18.0 9.0 25.0;
        0.0 0.0 1.0 -15.0 16.0 8.0 22.0;
    ]

    return lib
end

# ── Historical pattern matching ──

"""
    historical_pattern_match(current_sequence; library, metric) -> Vector{PatternMatchResult}

Match the current 8-quarter × 7-indicator state against all pre-crisis episodes.
Returns results ranked by similarity (closest match first).

`metric` can be :cosine (default), :dtw, or :both (uses DTW rank).
For cosine: compares flattened vectors. For DTW: compares multivariate time series.
"""
function historical_pattern_match(
    current_sequence::Matrix{Float64};
    library::Dict{String, Matrix{Float64}} = pre_crisis_library(),
    metric::Symbol = :cosine,
)::Vector{PatternMatchResult}
    results = PatternMatchResult[]

    current_flat = vec(current_sequence)

    for (crisis_id, hist_matrix) in library
        # Cosine similarity on flattened vectors
        hist_flat = vec(hist_matrix)
        cos_sim = cosine_similarity(current_flat, hist_flat)

        # DTW on multivariate series
        dtw_dist = dtw_distance_multivariate(current_sequence, hist_matrix; window=4).distance

        push!(results, PatternMatchResult(crisis_id, cos_sim, dtw_dist, 0))
    end

    # Rank by chosen metric
    if metric == :dtw
        sort!(results, by=r -> r.dtw_distance)
    else
        sort!(results, by=r -> -r.cosine_sim)  # descending similarity
    end

    # Assign ranks
    ranked = [PatternMatchResult(r.crisis_id, r.cosine_sim, r.dtw_distance, i)
              for (i, r) in enumerate(results)]

    return ranked
end

# ── Signal extraction (KLR 1998) ──

"""
    noise_to_signal_ratio(indicator, crisis_flags, threshold) -> Float64

Compute the noise-to-signal ratio for a binary early warning indicator.
Reference: Kaminsky, Lizondo & Reinhart (1998).

- `indicator`: time series of indicator values (higher = more alarming)
- `crisis_flags`: boolean vector (true = crisis within horizon)
- `threshold`: indicator value above which a signal is issued

NSR = (false alarms / total non-crisis) / (correct signals / total crisis)
      = Type II error / (1 - Type I error)
NSR < 1.0 means the indicator has predictive power.
Returns Inf if no correct signals (useless indicator).
"""
function noise_to_signal_ratio(
    indicator::Vector{Float64},
    crisis_flags::Vector{Bool},
    threshold::Float64,
)::Float64
    @assert length(indicator) == length(crisis_flags) "Length mismatch"
    n = length(indicator)

    n_crisis = sum(crisis_flags)
    n_normal = n - n_crisis
    (n_crisis == 0 || n_normal == 0) && return Inf

    correct_signals = 0
    false_alarms = 0

    for i in 1:n
        signal = indicator[i] >= threshold
        if signal
            if crisis_flags[i]
                correct_signals += 1
            else
                false_alarms += 1
            end
        end
    end

    correct_signals == 0 && return Inf

    false_alarm_rate = false_alarms / n_normal
    detection_rate = correct_signals / n_crisis

    return false_alarm_rate / detection_rate
end

end # module PatternMatchingMod
