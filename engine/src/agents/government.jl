# Government agent — functional finance, deficit = bonds.
module GovernmentMod

export Government, net_worth, financial_assets, financial_liabilities

"""
    Government

Balance sheet: deposits (assets) vs bonds_outstanding (liabilities).
Deficit financed by bond issuance, purchased by bank/insurer/pension.
"""
mutable struct Government
    # Assets
    tax_revenue_claim::Float64
    deposits::Float64
    # Liabilities
    bonds_outstanding::Float64
    # Flow parameters
    spending::Float64
    tax_rate::Float64
end

function Government(;
    tax_revenue_claim=0.0, deposits=50.0,
    bonds_outstanding=500.0,
    spending=100.0, tax_rate=0.20,
)
    Government(tax_revenue_claim, deposits, bonds_outstanding, spending, tax_rate)
end

financial_assets(g::Government)::Float64 = g.tax_revenue_claim + g.deposits

financial_liabilities(g::Government)::Float64 = g.bonds_outstanding

net_worth(g::Government)::Float64 = financial_assets(g) - financial_liabilities(g)

end # module GovernmentMod
