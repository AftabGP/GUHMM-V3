# Cross-border bank exposure matrix — Sprint 40.
# Calibrated from BIS CBS Table B4 patterns.
#
# References:
#   - Allen & Gale (2000) — Financial Contagion
#   - Bruno & Shin (2015) — Cross-Border Banking
#   - BIS Consolidated Banking Statistics (CBS)
module ExposureMatrixMod

export ExposureMatrix, build_default_exposure_matrix, build_default_trade_matrix,
       exposure, trade_share, N_CONTAGION_COUNTRIES, CONTAGION_COUNTRY_CODES,
       C6_INDICES, is_c6_country, country_index

const CONTAGION_COUNTRY_CODES = [
    "US", "GB", "EU", "JP", "CA", "CH",  # C6
    "AU", "KR", "SE",                      # G20
    "SG", "HK", "NO",                      # Financial centers
    "CN", "IN", "BR", "MX", "ZA", "TR", "SA", "EM",  # EM
]

const N_CONTAGION_COUNTRIES = length(CONTAGION_COUNTRY_CODES)
const C6_INDICES = Set(1:6)

"""Check if country index is C6."""
is_c6_country(idx::Int)::Bool = idx in C6_INDICES

"""Get index of country code (1-based)."""
function country_index(code::String)::Int
    idx = findfirst(==(code), CONTAGION_COUNTRY_CODES)
    idx === nothing && error("Unknown country code: $code")
    return idx
end

"""Cross-border bank exposure matrix.

`matrix[i,j]` = bank claims from country i on country j,
as fraction of country i's total bank assets.
"""
struct ExposureMatrix
    matrix::Matrix{Float64}  # N x N
end

"""Get exposure from country `from_code` to `to_code`."""
function exposure(em::ExposureMatrix, from_code::String, to_code::String)::Float64
    i = country_index(from_code)
    j = country_index(to_code)
    return em.matrix[i, j]
end

"""Bilateral trade flow matrix.

`matrix[i,j]` = exports from country i to j, as share of i's GDP.
"""
struct TradeMatrix
    matrix::Matrix{Float64}  # N x N
end

"""Get trade share (exports from i to j / i's GDP)."""
function trade_share(tm::TradeMatrix, from_code::String, to_code::String)::Float64
    i = country_index(from_code)
    j = country_index(to_code)
    return tm.matrix[i, j]
end

"""Build default cross-border exposure matrix from BIS CBS patterns."""
function build_default_exposure_matrix()::ExposureMatrix
    N = N_CONTAGION_COUNTRIES
    mat = zeros(N, N)

    for i in 1:N, j in 1:N
        i == j && continue  # no self-exposure

        from_c6 = is_c6_country(i)
        to_c6 = is_c6_country(j)

        if from_c6 && to_c6
            # C6-to-C6: highest bilateral exposures
            base = 0.08
            codes = Set([CONTAGION_COUNTRY_CODES[i], CONTAGION_COUNTRY_CODES[j]])
            if codes == Set(["US", "EU"])
                base = 0.15
            elseif codes == Set(["US", "GB"])
                base = 0.12
            elseif codes == Set(["GB", "EU"])
                base = 0.10
            end
            mat[i, j] = base
        elseif from_c6 && !to_c6
            # C6 banks lending to non-C6
            to_code = CONTAGION_COUNTRY_CODES[j]
            if to_code in ("CN", "AU", "KR", "SG", "HK")
                mat[i, j] = 0.04
            elseif to_code in ("BR", "MX", "IN")
                mat[i, j] = 0.03
            else
                mat[i, j] = 0.02
            end
        elseif !from_c6 && to_c6
            # Non-C6 holding C6 sovereign bonds
            to_code = CONTAGION_COUNTRY_CODES[j]
            if to_code == "US"
                mat[i, j] = 0.05  # everyone holds Treasuries
            else
                mat[i, j] = 0.02
            end
        else
            # Non-C6 to non-C6
            mat[i, j] = 0.01
        end
    end

    return ExposureMatrix(mat)
end

"""Build default bilateral trade matrix from UN Comtrade patterns."""
function build_default_trade_matrix()::TradeMatrix
    N = N_CONTAGION_COUNTRIES
    mat = zeros(N, N)

    # Major trade corridors
    corridors = Dict{Set{String}, Float64}(
        Set(["US", "CN"]) => 0.03,
        Set(["US", "EU"]) => 0.025,
        Set(["US", "CA"]) => 0.04,
        Set(["US", "MX"]) => 0.035,
        Set(["EU", "GB"]) => 0.03,
        Set(["EU", "CH"]) => 0.02,
        Set(["CN", "KR"]) => 0.025,
        Set(["CN", "JP"]) => 0.02,
        Set(["CN", "AU"]) => 0.02,
        Set(["JP", "KR"]) => 0.015,
        Set(["SG", "HK"]) => 0.02,
        Set(["SA", "CN"]) => 0.015,
        Set(["SA", "IN"]) => 0.015,
    )

    for i in 1:N, j in 1:N
        i == j && continue
        pair = Set([CONTAGION_COUNTRY_CODES[i], CONTAGION_COUNTRY_CODES[j]])
        mat[i, j] = get(corridors, pair, 0.005)
    end

    return TradeMatrix(mat)
end

end # module ExposureMatrixMod
