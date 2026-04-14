# Keen-Goodwin 3D ODE system — wage share, employment, debt dynamics.
# Implements Keen (1995) nonlinear investment function with Phillips curve.
module KeenODEMod

export KeenParameters, keen_system!, solve_keen, keen_equilibria

using OrdinaryDiffEq: ODEProblem, solve, Tsit5

"""
    KeenParameters

Calibrated defaults produce stable equilibria:
ω* ≈ 0.641, λ* ≈ 0.829, d* ≈ 6.94, g* = 0.025
"""
Base.@kwdef struct KeenParameters
    alpha::Float64 = 0.015     # productivity growth
    beta::Float64  = 0.01      # population growth
    delta::Float64 = 0.06      # depreciation rate
    nu::Float64    = 3.0       # capital-output ratio
    r::Float64     = 0.04      # interest rate
    # Keen investment: kappa(pi) = inv_floor + inv_slope * exp(inv_coeff * pi)
    inv_floor::Float64 = 0.0
    inv_slope::Float64 = 0.05
    inv_coeff::Float64 = 20.0
    # Phillips curve: Phillips(lambda) = phil_const + phil_slope * lambda^phil_exp
    phil_const::Float64 = -0.04
    phil_slope::Float64 = 0.08
    phil_exp::Float64   = 2.0
end

"""
    keen_system!(du, u, p, t)

3D ODE: u = [ω, λ, d] (wage share, employment rate, debt-to-output ratio).

    dω/dt = ω * (Phillips(λ) - α)
    dλ/dt = λ * (g - α - β)
    dd/dt = d * (r - g) + κ(π) - (1 - ω)

where π = 1 - ω - r·d, κ(π) = investment function, g = κ/ν - δ.
"""
function keen_system!(du, u, p::KeenParameters, t)
    omega, lambda, d = u

    # Profit rate
    pi_rate = 1.0 - omega - p.r * d

    # Keen nonlinear investment function
    kappa = p.inv_floor + p.inv_slope * exp(p.inv_coeff * pi_rate)

    # Growth rate of output
    g = kappa / p.nu - p.delta

    # Phillips curve — wage growth responds to employment
    phillips = p.phil_const + p.phil_slope * lambda^p.phil_exp

    # System dynamics
    du[1] = omega * (phillips - p.alpha)           # wage share
    du[2] = lambda * (g - p.alpha - p.beta)        # employment
    du[3] = d * (p.r - g) + kappa - (1.0 - omega)  # debt ratio

    return nothing
end

"""
    solve_keen(p; u0, tspan) -> ODESolution

Integrate the Keen-Goodwin system with Tsit5 (5th-order Runge-Kutta).
"""
function solve_keen(p::KeenParameters;
                    u0=[0.75, 0.75, 0.3],
                    tspan=(0.0, 20.0))
    prob = ODEProblem(keen_system!, u0, tspan, p)
    sol = solve(prob, Tsit5(); reltol=1e-8, abstol=1e-8, maxiters=1_000_000)
    return sol
end

"""
    keen_equilibria(p) -> NamedTuple{(:ω,:λ,:d,:g)}

Analytically compute the "good" equilibrium.

From dλ/dt = 0: g* = α + β
From g* = κ*/ν - δ: κ* = ν·(α + β + δ)
From κ* = inv_floor + inv_slope·exp(inv_coeff·π*): solve for π*
From dd/dt = 0: d* = (κ* - π*) / g*   (r cancels algebraically)
From ω* = 1 - π* - r·d*               (this DOES depend on r)
From dω/dt = 0: Phillips(λ*) = α → solve for λ*
"""
function keen_equilibria(p::KeenParameters)
    g_star = p.alpha + p.beta
    kappa_star = p.nu * (p.alpha + p.beta + p.delta)

    # Invert investment function: π* = ln((κ* - inv_floor) / inv_slope) / inv_coeff
    pi_star = log((kappa_star - p.inv_floor) / p.inv_slope) / p.inv_coeff

    # Debt equilibrium: r cancels in the algebra
    d_star = (kappa_star - pi_star) / g_star

    # Wage share equilibrium: depends on r directly
    omega_star = 1.0 - pi_star - p.r * d_star

    # Employment equilibrium from Phillips curve
    lambda_star = ((p.alpha - p.phil_const) / p.phil_slope)^(1.0 / p.phil_exp)

    return (ω=omega_star, λ=lambda_star, d=d_star, g=g_star)
end

end # module KeenODEMod
