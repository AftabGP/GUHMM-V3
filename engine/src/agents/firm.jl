# Firm agent — Keen nonlinear investment function.
# investment = floor + slope * exp(coeff * profit_rate)
module FirmMod

export Firm, profit_rate, investment, net_worth,
       financial_assets, financial_liabilities

"""
    Firm

Balance sheet: deposits + capital (assets) vs bank_loans (liabilities).
Investment driven by Keen (1995) nonlinear profit-investment relationship.
"""
mutable struct Firm
    # Assets
    deposits::Float64
    capital::Float64
    # Liabilities
    bank_loans::Float64
    # Operating
    output::Float64
    wage_bill::Float64
    interest_payments::Float64
    # Keen investment parameters
    inv_floor::Float64
    inv_slope::Float64
    inv_coeff::Float64
    nu::Float64   # capital-output ratio
end

function Firm(;
    deposits=50.0, capital=500.0,
    bank_loans=200.0,
    output=100.0, wage_bill=60.0, interest_payments=6.0,
    inv_floor=0.01, inv_slope=0.02, inv_coeff=5.0, nu=3.0,
)
    Firm(deposits, capital, bank_loans, output, wage_bill, interest_payments,
         inv_floor, inv_slope, inv_coeff, nu)
end

financial_assets(f::Firm)::Float64 = f.deposits

financial_liabilities(f::Firm)::Float64 = f.bank_loans

net_worth(f::Firm)::Float64 = f.deposits + f.capital - f.bank_loans

profit_rate(f::Firm)::Float64 =
    (f.output - f.wage_bill - f.interest_payments) / max(f.output, 1e-10)

investment(f::Firm)::Float64 =
    f.inv_floor + f.inv_slope * exp(f.inv_coeff * profit_rate(f))

end # module FirmMod
