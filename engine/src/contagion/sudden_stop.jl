# Sudden stop mechanism — Sprint 40.
# Self-fulfilling capital flow reversals (Calvo 1998).
# When outflows exceed threshold, remaining flows freeze.
#
# References:
#   - Calvo (1998) — Capital Flows and Capital-Market Crises
#   - Kaminsky, Reinhart & Vegh (2003) — The Unholy Trinity
module SuddenStopMod

export SuddenStopState, check_sudden_stop!, is_in_sudden_stop,
       sudden_stop_flow_multiplier, reset_sudden_stop!

"""Sudden stop state for a single country.

When capital outflows exceed `threshold` (fraction of GDP) in a single
quarter, all remaining portfolio flows freeze for `duration` quarters.
C6 countries with swap line access are immune.
"""
mutable struct SuddenStopState
    # State
    in_stop::Bool                # Currently in sudden stop?
    quarters_remaining::Int      # Quarters until stop lifts
    cumulative_outflow::Float64  # Accumulated outflow this quarter (fraction of GDP)
    # Parameters
    threshold::Float64           # Outflow threshold (Calvo: 3% of GDP)
    duration::Int                # Duration in quarters (typically 2)
    is_c6::Bool                  # C6 countries immune via swap lines
end

function SuddenStopState(;
    threshold::Float64=0.03,
    duration::Int=2,
    is_c6::Bool=false,
)
    SuddenStopState(false, 0, 0.0, threshold, duration, is_c6)
end

"""
    check_sudden_stop!(ss, net_outflow_gdp_ratio) -> Bool

Check if net capital outflow triggers a sudden stop.
Returns true if stop was triggered this quarter.

C6 countries are immune (swap line access buffers outflows).
"""
function check_sudden_stop!(
    ss::SuddenStopState,
    net_outflow_gdp_ratio::Float64,
)::Bool
    # C6 immune
    ss.is_c6 && return false

    # Already in stop — count down
    if ss.in_stop
        ss.quarters_remaining -= 1
        if ss.quarters_remaining <= 0
            ss.in_stop = false
            ss.quarters_remaining = 0
        end
        return false
    end

    # Check threshold
    ss.cumulative_outflow = max(0.0, net_outflow_gdp_ratio)
    if ss.cumulative_outflow > ss.threshold
        ss.in_stop = true
        ss.quarters_remaining = ss.duration
        return true
    end

    return false
end

"""Is country currently in sudden stop?"""
is_in_sudden_stop(ss::SuddenStopState)::Bool = ss.in_stop

"""Flow multiplier during sudden stop.

Returns 0.0 during sudden stop (flows frozen), 1.0 otherwise.
"""
function sudden_stop_flow_multiplier(ss::SuddenStopState)::Float64
    return ss.in_stop ? 0.0 : 1.0
end

"""Reset outflow accumulator at start of quarter."""
function reset_sudden_stop!(ss::SuddenStopState)::Nothing
    ss.cumulative_outflow = 0.0
    return nothing
end

end # module SuddenStopMod
