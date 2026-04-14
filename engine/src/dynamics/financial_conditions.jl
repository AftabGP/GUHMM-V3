# Financial Conditions Module — Sprint 43
# Closes the credit-GDP feedback loop by coupling the Keen-Goodwin ODE
# to the financial agent layer via an effective interest rate and
# a Financial Conditions Index.
#
# Literature:
#   Keen (1995) — r in debt dynamics must be effective borrowing rate
#   Bernanke, Gertler & Gilchrist (1999) — external finance premium / financial accelerator
#   Brunnermeier & Sannikov (2014) — balance sheet amplification channel
#   Adrian & Shin (2010) — procyclical leverage, fire sale funding costs
#   Hatzius et al. (2010) — composite financial conditions indexes
module FinancialConditionsMod

export CoupledKeenParameters, coupled_keen_system!,
       compute_r_eff, compute_credit_spread, compute_fire_sale_premium,
       compute_fci, compute_hf_stress, compute_mmf_stress,
       compute_lending_shortfall

using ..KeenODEMod: KeenParameters

# ── CoupledKeenParameters ──

"""
    CoupledKeenParameters

Extended Keen-Goodwin parameters that incorporate market-derived effective
interest rate and lending contraction feedback.

When `lending_shortfall_fraction == 0` and `r` equals the policy rate,
this produces identical dynamics to the original `KeenParameters`.
"""
Base.@kwdef struct CoupledKeenParameters
    # All original KeenParameters fields (identical defaults)
    alpha::Float64 = 0.015     # productivity growth
    beta::Float64  = 0.01      # population growth
    delta::Float64 = 0.06      # depreciation rate
    nu::Float64    = 3.0       # capital-output ratio
    r::Float64     = 0.04      # effective rate (r_eff, not policy rate)
    inv_floor::Float64 = 0.0
    inv_slope::Float64 = 0.05
    inv_coeff::Float64 = 20.0
    phil_const::Float64 = -0.04
    phil_slope::Float64 = 0.08
    phil_exp::Float64   = 2.0
    # Sprint 43: coupled dynamics fields
    lending_shortfall_fraction::Float64 = 0.0  # [0,1] — fraction of investment demand unmet
    lending_dampening::Float64 = 0.5           # how much shortfall reduces kappa
end

"""
    coupled_keen_system!(du, u, p::CoupledKeenParameters, t)

Identical to `keen_system!` except:
- The investment function kappa is modulated by lending shortfall:
  `kappa_eff = kappa * (1 - lending_shortfall_fraction * lending_dampening)`

This means when banks cannot fund investment demand, the ODE's growth rate
falls endogenously, closing the credit-GDP feedback loop (Gap 1).

Adrian & Shin (2010): procyclical leverage → lending contraction → reduced investment.
Bernanke et al. (1999): external finance premium → investment function shift.
"""
function coupled_keen_system!(du, u, p::CoupledKeenParameters, t)
    omega, lambda, d = u

    # Profit rate (uses effective rate, not policy rate)
    pi_rate = 1.0 - omega - p.r * d

    # Keen nonlinear investment function
    kappa = p.inv_floor + p.inv_slope * exp(p.inv_coeff * pi_rate)

    # Sprint 43: lending contraction dampens investment
    # When banks cannot fund full investment demand, realized investment is lower
    shortfall_effect = p.lending_shortfall_fraction * p.lending_dampening
    kappa_eff = kappa * (1.0 - clamp(shortfall_effect, 0.0, 0.95))

    # Growth rate of output (uses dampened kappa)
    g = kappa_eff / p.nu - p.delta

    # Phillips curve — wage growth responds to employment
    phillips = p.phil_const + p.phil_slope * lambda^p.phil_exp

    # System dynamics
    du[1] = omega * (phillips - p.alpha)                    # wage share
    du[2] = lambda * (g - p.alpha - p.beta)                 # employment
    du[3] = d * (p.r - g) + kappa_eff - (1.0 - omega)      # debt ratio

    return nothing
end

# ── Effective Interest Rate ──

"""
    compute_credit_spread(system_cet1::Float64) -> Float64

Bernanke-Gertler-Gilchrist (1999) external finance premium:
spread widens as banking system CET1 falls below target.

- CET1 >= 12%: 0bp (well-capitalized, competitive lending)
- CET1 8-12%: 0 to 100bp (linear widening)
- CET1 4.5-8%: 100 to 500bp (accelerating stress)
- CET1 < 4.5%: capped at 500bp (regulatory minimum)
"""
function compute_credit_spread(system_cet1::Float64)::Float64
    if system_cet1 >= 0.12
        return 0.0
    elseif system_cet1 >= 0.08
        return (0.12 - system_cet1) / (0.12 - 0.08) * 0.01  # 0 to 100bp
    elseif system_cet1 >= 0.045
        return 0.01 + (0.08 - system_cet1) / (0.08 - 0.045) * 0.04  # 100 to 500bp
    else
        return 0.05  # cap at 500bp
    end
end

"""
    compute_fire_sale_premium(hf_stress::Float64, mmf_stress::Float64) -> Float64

Adrian & Shin (2010): fire sales widen funding costs.
HF stress and MMF stress are in [0, 1].
Returns up to 300bp combined premium.
"""
function compute_fire_sale_premium(hf_stress::Float64, mmf_stress::Float64)::Float64
    return hf_stress * 0.02 + mmf_stress * 0.01  # up to 200bp + 100bp = 300bp
end

"""
    compute_r_eff(policy_rate, system_cet1, repo_stress_spread, hf_stress, mmf_stress) -> Float64

Compute effective interest rate for the Keen-Goodwin ODE.
Replaces `r = policy_rate` with market-derived effective rate.

Components:
1. Policy rate (CB Taylor rule floor)
2. Credit spread (BGG external finance premium from bank CET1)
3. Repo spread (Gorton & Metrick 2012 — already computed by RepoMarket)
4. Fire sale premium (Adrian & Shin 2010 — from HF/MMF liquidation pressure)

Keen (1995): the interest rate in dd/dt = d*(r-g) + kappa - (1-omega)
must be the rate firms actually pay, not the risk-free rate.
"""
function compute_r_eff(policy_rate::Float64, system_cet1::Float64,
                       repo_stress_spread::Float64,
                       hf_stress::Float64, mmf_stress::Float64)::Float64
    credit_spread = compute_credit_spread(system_cet1)
    fire_sale = compute_fire_sale_premium(hf_stress, mmf_stress)
    r_eff = policy_rate + credit_spread + repo_stress_spread + fire_sale
    return clamp(r_eff, 0.0, 0.25)  # floor 0%, cap 25%
end

# ── Financial Conditions Index ──

"""
    compute_fci(system_cet1, repo_stress_spread, swap_spread,
                hf_stress, mmf_stress, hpi_deviation) -> Float64

Hatzius et al. (2010): composite Financial Conditions Index.
Aggregates 6 indicators into [0, 1] where 0 = benign, 1 = severe crisis.

Components and weights (bank stress dominant per Brunnermeier & Sannikov 2014):
- Bank CET1 depletion (0.25) — banking system capitalization
- Repo spread (0.20) — secured funding stress
- Swap spread (0.15) — derivatives market stress
- HF fire sales (0.15) — leveraged investor deleveraging
- MMF redemptions (0.10) — shadow banking run risk
- HPI decline (0.15) — collateral erosion
"""
function compute_fci(system_cet1::Float64, repo_stress_spread::Float64,
                     swap_spread::Float64, hf_stress::Float64,
                     mmf_stress::Float64, hpi_deviation::Float64)::Float64
    components = (
        clamp(1.0 - system_cet1 / 0.12, 0.0, 1.0),            # bank stress [0,1]
        clamp(repo_stress_spread / 0.05, 0.0, 1.0),            # repo stress [0,1]
        clamp(abs(swap_spread) / 0.03, 0.0, 1.0),              # swap stress [0,1]
        clamp(hf_stress, 0.0, 1.0),                             # HF fire sales [0,1]
        clamp(mmf_stress, 0.0, 1.0),                            # MMF redemptions [0,1]
        clamp(max(-hpi_deviation, 0.0) / 0.20, 0.0, 1.0),     # HPI decline [0,1]
    )
    weights = (0.25, 0.20, 0.15, 0.15, 0.10, 0.15)
    fci = sum(c * w for (c, w) in zip(components, weights))
    return clamp(fci, 0.0, 1.0)
end

# ── Stress Indicator Helpers ──

"""
    compute_hf_stress(hfs) -> Float64

Compute hedge fund system stress indicator in [0, 1].
Based on forced sales volume relative to total HF NAV.
"""
function compute_hf_stress(quarterly_forced_sales::Float64, total_nav::Float64)::Float64
    total_nav < 1e-10 && return 0.0
    return clamp(quarterly_forced_sales / total_nav, 0.0, 1.0)
end

"""
    compute_mmf_stress(mmfs) -> Float64

Compute MMF system stress indicator in [0, 1].
Based on bond sales (proxy for redemption pressure) relative to total shares.
"""
function compute_mmf_stress(quarterly_bond_sales::Float64, total_shares::Float64)::Float64
    total_shares < 1e-10 && return 0.0
    return clamp(quarterly_bond_sales / total_shares, 0.0, 1.0)
end

"""
    compute_lending_shortfall(invest_demand::Float64, new_loans::Float64) -> Float64

Compute the fraction of investment demand that banks could not fund.
Returns 0.0 when all demand is met, approaches 1.0 when no lending occurs.
"""
function compute_lending_shortfall(invest_demand::Float64, new_loans::Float64)::Float64
    invest_demand <= 0.0 && return 0.0
    return clamp(1.0 - new_loans / invest_demand, 0.0, 1.0)
end

end # module FinancialConditionsMod
