# Household agent — Godley-Lavoie consumption function.
# C = alpha1 * disposable_income + alpha2 * net_worth
module HouseholdMod

export Household, consumption, disposable_income, net_worth,
       financial_assets, financial_liabilities

"""
    Household

Balance sheet: deposits, bonds, equities, insurance/pension claims (assets)
vs consumer_loans (liabilities). Behavioral: Godley-Lavoie consumption.
"""
mutable struct Household
    # Assets
    deposits::Float64
    bonds::Float64
    equities::Float64
    insurance_claim::Float64
    pension_claim::Float64
    # Liabilities
    consumer_loans::Float64
    # Income flows
    wages::Float64
    interest_income::Float64
    taxes::Float64
    # Behavioral parameters
    alpha1::Float64   # propensity to consume from income
    alpha2::Float64   # propensity to consume from wealth
end

function Household(;
    deposits=100.0, bonds=50.0, equities=30.0,
    insurance_claim=10.0, pension_claim=20.0,
    consumer_loans=10.0,
    wages=80.0, interest_income=5.0, taxes=15.0,
    alpha1=0.7, alpha2=0.04,
)
    Household(deposits, bonds, equities, insurance_claim, pension_claim,
              consumer_loans, wages, interest_income, taxes, alpha1, alpha2)
end

financial_assets(h::Household)::Float64 =
    h.deposits + h.bonds + h.equities + h.insurance_claim + h.pension_claim

financial_liabilities(h::Household)::Float64 = h.consumer_loans

net_worth(h::Household)::Float64 = financial_assets(h) - financial_liabilities(h)

disposable_income(h::Household)::Float64 = h.wages + h.interest_income - h.taxes

consumption(h::Household)::Float64 =
    h.alpha1 * disposable_income(h) + h.alpha2 * net_worth(h)

end # module HouseholdMod
