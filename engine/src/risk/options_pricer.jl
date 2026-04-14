"""
    OptionsPricerMod — Black-Scholes European option pricing + Greeks.

Zone 3 post-processing module. Reads FROM engine output, zero SFC risk.
Uses erfc from Base (no external dependencies).

References:
    - Black & Scholes (1973) "The Pricing of Options and Corporate Liabilities", JPE
    - Merton (1973) "Theory of Rational Option Pricing", Bell Journal
    - Hull (2021) Options, Futures, and Other Derivatives, 11th ed.
"""
module OptionsPricerMod

export OptionType, black_scholes, option_greeks, implied_volatility

@enum OptionType CALL PUT

"""Standard normal PDF: φ(x) = exp(-x²/2) / √(2π)."""
_φ(x::Float64)::Float64 = exp(-0.5 * x^2) / sqrt(2π)

"""Standard normal CDF via Abramowitz & Stegun (1964) approximation 26.2.17.

Absolute error < 7.5e-8.
"""
function _Φ(x::Float64)::Float64
    if x < -8.0
        return 0.0
    elseif x > 8.0
        return 1.0
    end
    if x < 0.0
        return 1.0 - _Φ(-x)
    end
    # Horner coefficients (Abramowitz & Stegun 26.2.17)
    b1 = 0.319381530
    b2 = -0.356563782
    b3 = 1.781477937
    b4 = -1.821255978
    b5 = 1.330274429
    p = 0.2316419
    t = 1.0 / (1.0 + p * x)
    return 1.0 - _φ(x) * t * (b1 + t * (b2 + t * (b3 + t * (b4 + t * b5))))
end

function _d1(S::Float64, K::Float64, T::Float64, r::Float64, σ::Float64)::Float64
    (log(S / K) + (r + 0.5 * σ^2) * T) / (σ * sqrt(T))
end

function _d2(S::Float64, K::Float64, T::Float64, r::Float64, σ::Float64)::Float64
    _d1(S, K, T, r, σ) - σ * sqrt(T)
end

"""
    black_scholes(S, K, T, r, σ, option_type) -> Float64

Black-Scholes European option price.

# Arguments
- `S`: Spot price
- `K`: Strike price
- `T`: Time to expiration (years)
- `r`: Risk-free rate (annualized)
- `σ`: Volatility (annualized)
- `option_type`: CALL or PUT
"""
function black_scholes(S::Float64, K::Float64, T::Float64, r::Float64,
                       σ::Float64, option_type::OptionType)::Float64
    @assert S > 0 "Spot price must be positive"
    @assert K > 0 "Strike price must be positive"
    @assert T > 0 "Time to expiration must be positive"
    @assert σ > 0 "Volatility must be positive"

    d1 = _d1(S, K, T, r, σ)
    d2 = _d2(S, K, T, r, σ)

    if option_type == CALL
        return S * _Φ(d1) - K * exp(-r * T) * _Φ(d2)
    else
        return K * exp(-r * T) * _Φ(-d2) - S * _Φ(-d1)
    end
end

"""
    option_greeks(S, K, T, r, σ, option_type) -> NamedTuple

Compute all five Greeks: delta, gamma, vega, theta, rho.
"""
function option_greeks(S::Float64, K::Float64, T::Float64, r::Float64,
                       σ::Float64, option_type::OptionType)
    d1 = _d1(S, K, T, r, σ)
    d2 = _d2(S, K, T, r, σ)
    sqrtT = sqrt(T)
    phi_d1 = _φ(d1)
    Nd1 = _Φ(d1)
    Nd2 = _Φ(d2)

    gamma = phi_d1 / (S * σ * sqrtT)
    vega = S * phi_d1 * sqrtT / 100.0  # per 1% vol change

    if option_type == CALL
        delta = Nd1
        theta = (-S * phi_d1 * σ / (2.0 * sqrtT)
                 - r * K * exp(-r * T) * Nd2) / 365.0
        rho = K * T * exp(-r * T) * Nd2 / 100.0
    else
        delta = Nd1 - 1.0
        theta = (-S * phi_d1 * σ / (2.0 * sqrtT)
                 + r * K * exp(-r * T) * _Φ(-d2)) / 365.0
        rho = -K * T * exp(-r * T) * _Φ(-d2) / 100.0
    end

    return (delta=delta, gamma=gamma, vega=vega, theta=theta, rho=rho)
end

"""
    implied_volatility(price, S, K, T, r, option_type; tol=1e-8, max_iter=100) -> Float64

Newton-Raphson implied volatility solver.
"""
function implied_volatility(price::Float64, S::Float64, K::Float64, T::Float64,
                            r::Float64, option_type::OptionType;
                            tol::Float64=1e-8, max_iter::Int=100)::Float64
    @assert price > 0 "Option price must be positive"

    σ = 0.2
    for _ in 1:max_iter
        bs_price = black_scholes(S, K, T, r, σ, option_type)
        d1 = _d1(S, K, T, r, σ)
        vega_raw = S * _φ(d1) * sqrt(T)

        if abs(vega_raw) < 1e-12
            break
        end

        σ_new = σ - (bs_price - price) / vega_raw
        σ_new = max(σ_new, 1e-6)

        if abs(σ_new - σ) < tol
            return σ_new
        end
        σ = σ_new
    end
    return σ
end

end # module OptionsPricerMod
