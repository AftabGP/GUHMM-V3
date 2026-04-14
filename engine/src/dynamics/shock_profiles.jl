# Shock Profile Module — Sprint 44
# Configurable multi-quarter stress profiles for crisis simulation.
# Replaces scattered single-quarter shock fields with a composable struct.
#
# Literature:
#   Kindleberger (1978) — crisis lifecycle: displacement → panic → revulsion
#   Reinhart & Rogoff (2009) — average crisis GDP decline 1.9 years, -9.3%
#   Borio (2014) — financial cycle 16-20 year frequency
#   Cerra & Saxena (2008) — permanent output losses (plateau decay)
#   Jorda, Schularick & Taylor (2013) — credit booms deepen and lengthen recessions
module ShockProfileMod

export ShockProfile, shock_magnitude_at_quarter,
       gfc_2008_profile, euro_2010_profile, taper_2013_profile,
       covid_2020_profile, energy_2022_profile

"""
    ShockProfile

Configurable multi-quarter stress profile for crisis simulation.
Maps to Kindleberger (1978) crisis phases:
- onset → peak: Panic phase — stress intensifies
- peak → recovery: Crisis peak — maximum financial stress
- recovery → end: Revulsion — gradual normalization (or permanent loss)

Decay functions:
- :exponential — V-shaped recovery (typical financial crises)
- :linear — U-shaped recovery (prolonged but complete)
- :plateau — L-shaped / permanent output loss (Cerra & Saxena 2008)
"""
struct ShockProfile
    onset_quarter::Int          # when stress begins (inclusive)
    peak_quarter::Int           # when stress reaches maximum
    recovery_quarter::Int       # when stress begins to fade
    end_quarter::Int            # when stress fully dissipates (0 = permanent for :plateau)
    peak_magnitude::Float64     # maximum stress_growth_shock at peak (negative for contraction)
    decay_function::Symbol      # :exponential, :linear, :plateau
    channels::Vector{Symbol}    # active channels: :growth, :cet1, :repo, :hpi, :energy

    function ShockProfile(onset_quarter, peak_quarter, recovery_quarter, end_quarter,
                          peak_magnitude, decay_function, channels)
        @assert onset_quarter >= 1 "onset_quarter must be >= 1"
        @assert peak_quarter >= onset_quarter "peak_quarter must be >= onset_quarter"
        @assert recovery_quarter >= peak_quarter "recovery_quarter must be >= peak_quarter"
        @assert end_quarter >= recovery_quarter "end_quarter must be >= recovery_quarter"
        @assert decay_function in (:exponential, :linear, :plateau) "decay_function must be :exponential, :linear, or :plateau"
        @assert !isempty(channels) "channels must not be empty"
        new(onset_quarter, peak_quarter, recovery_quarter, end_quarter,
            peak_magnitude, decay_function, channels)
    end
end

"""
    shock_magnitude_at_quarter(profile::ShockProfile, t::Int) -> Float64

Compute the stress magnitude at quarter `t` following the configured
onset → peak → recovery → decay trajectory.

Returns 0.0 outside the profile's active range [onset, end].
Returns `peak_magnitude` at `peak_quarter`.

Phase interpolation:
- onset → peak: linear ramp from 0 to peak_magnitude
- peak → recovery: holds at peak_magnitude (crisis plateau)
- recovery → end: decays according to decay_function

Kindleberger (1978): crises have identifiable phases with distinct durations.
"""
function shock_magnitude_at_quarter(profile::ShockProfile, t::Int)::Float64
    (; onset_quarter, peak_quarter, recovery_quarter, end_quarter,
       peak_magnitude, decay_function) = profile

    # Before onset or after end: no shock
    t < onset_quarter && return 0.0
    t > end_quarter && decay_function != :plateau && return 0.0

    # Phase 1: Ramp up (onset → peak)
    if t <= peak_quarter
        if onset_quarter == peak_quarter
            return peak_magnitude
        end
        frac = (t - onset_quarter) / (peak_quarter - onset_quarter)
        return peak_magnitude * frac
    end

    # Phase 2: Sustained peak (peak → recovery)
    if t <= recovery_quarter
        return peak_magnitude
    end

    # Phase 3: Decay (recovery → end)
    if recovery_quarter == end_quarter
        return decay_function == :plateau ? peak_magnitude * 0.5 : 0.0
    end

    decay_frac = (t - recovery_quarter) / (end_quarter - recovery_quarter)
    decay_frac = clamp(decay_frac, 0.0, 1.0)

    if decay_function == :exponential
        # Exponential decay: fast initial recovery, long tail
        # At end_quarter, residual ≈ 5% of peak (exp(-3) ≈ 0.05)
        return peak_magnitude * exp(-3.0 * decay_frac)
    elseif decay_function == :linear
        # Linear decay: uniform recovery rate
        return peak_magnitude * (1.0 - decay_frac)
    elseif decay_function == :plateau
        # Cerra & Saxena (2008): permanent output loss
        # Decays to 50% of peak magnitude and stays there
        residual = 0.5
        return peak_magnitude * (1.0 - (1.0 - residual) * decay_frac)
    end

    return 0.0
end

"""
    has_channel(profile::ShockProfile, channel::Symbol) -> Bool

Check whether a shock profile activates a specific channel.
"""
function has_channel(profile::ShockProfile, channel::Symbol)::Bool
    return channel in profile.channels
end

# ── Predefined Crisis Profiles ──
# Parameters derived from Reinhart & Rogoff (2009) crisis dating,
# Laeven & Valencia (2018) fiscal cost database, and
# Kindleberger (1978) crisis phase durations.

"""
    gfc_2008_profile(; onset=3, peak=7, recovery=10, end_q=13) -> ShockProfile

Global Financial Crisis 2008 — credit/housing crisis.
Onset Q3 2007 (BNP Paribas), peak Q4 2008 (Lehman), recovery begins Q2 2009,
stress dissipates ~Q4 2009. Peak magnitude -0.06 (-6% growth shock).
Exponential decay (V-shaped recovery with long tail).

Reinhart & Rogoff (2009): -4.3% GDP peak-to-trough, 6+ quarters.
"""
function gfc_2008_profile(; onset::Int=3, peak::Int=7, recovery::Int=10, end_q::Int=13)
    ShockProfile(onset, peak, recovery, end_q, -0.06, :exponential,
                 [:growth, :cet1, :repo, :hpi])
end

"""
    euro_2010_profile(; onset=3, peak=11, recovery=14, end_q=17) -> ShockProfile

European Sovereign Debt Crisis 2010-2012 — sovereign-bank doom loop.
Onset Q1 2010 (Greek deficit revision), peak Q2 2012 (Greek PSI, Spain),
recovery begins Q4 2012 (Draghi "whatever it takes"), stress dissipates Q2 2013.
Peak magnitude -0.04 (-4% growth shock). Linear decay (U-shaped recovery).

Reinhart & Rogoff (2009): -5.8% GDP in periphery, prolonged.
"""
function euro_2010_profile(; onset::Int=3, peak::Int=11, recovery::Int=14, end_q::Int=17)
    ShockProfile(onset, peak, recovery, end_q, -0.04, :linear,
                 [:growth, :cet1])
end

"""
    taper_2013_profile(; onset=3, peak=4, recovery=5, end_q=7) -> ShockProfile

EM Taper Tantrum 2013 — capital flow reversal.
Onset Q2 2013 (Bernanke testimony), peak Q3 2013, recovery Q4 2013.
Short and mild. Peak magnitude -0.02. Exponential decay.

Eichengreen & Gupta (2015): Fragile Five hit hardest.
"""
function taper_2013_profile(; onset::Int=3, peak::Int=4, recovery::Int=5, end_q::Int=7)
    ShockProfile(onset, peak, recovery, end_q, -0.02, :exponential,
                 [:growth])
end

"""
    covid_2020_profile(; onset=3, peak=4, recovery=5, end_q=7) -> ShockProfile

COVID-19 Pandemic 2020 — exogenous demand/supply shock.
Onset Q1 2020 (Wuhan lockdown), peak Q2 2020 (global lockdown),
recovery Q3 2020 (reopening), stress dissipates Q4 2020.
Massive but short. Peak magnitude -0.12. Exponential decay (V-shaped).

IMF WEO (2020): -10.1% global GDP in Q2 2020.
"""
function covid_2020_profile(; onset::Int=3, peak::Int=4, recovery::Int=5, end_q::Int=7)
    ShockProfile(onset, peak, recovery, end_q, -0.12, :exponential,
                 [:growth, :energy])
end

"""
    energy_2022_profile(; onset=3, peak=5, recovery=8, end_q=10) -> ShockProfile

Energy Crisis 2022 — commodity price shock + EUR depreciation.
Onset Q1 2022 (Russia/Ukraine), peak Q3 2022 (gas prices 10x),
recovery Q1 2023, stress dissipates Q2 2023.
Mild GDP impact but persistent energy channel. Linear decay.

Hamilton (2009): energy price shocks have asymmetric effects on GDP.
"""
function energy_2022_profile(; onset::Int=3, peak::Int=5, recovery::Int=8, end_q::Int=10)
    ShockProfile(onset, peak, recovery, end_q, -0.01, :linear,
                 [:growth, :energy])
end

end # module ShockProfileMod
