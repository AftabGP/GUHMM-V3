# GUHMM V2 — Agent Types (Full Taxonomy)

## Design Principles

1. **Every agent has a complete balance sheet:** Assets - Liabilities = Net Worth
2. **SFC consistency is architecturally enforced:** all stock changes via ledger functions, never direct assignment
3. **Heterodox behavioral rules:** bounded rationality, fundamental uncertainty, convention-based expectations (NOT rational expectations)
4. **Parameters loaded from ontology:** each agent instance gets jurisdiction-specific regulatory parameters from PostgreSQL

---

## V1 Agents (Implemented — 8 types)

### Household
- **Theory:** Godley-Lavoie (2007) consumption function
- **Balance sheet:** Assets: deposits, sovereign_bonds | Liabilities: mortgage | Net worth: assets - liabilities
- **Key equations:**
  - `consumption = alpha1 * disposable_income + alpha2 * net_worth` (wealth effect)
  - `disposable_income = wages + interest_income - taxes`
- **Parameters:** alpha1 (propensity from income, ~0.6-0.8), alpha2 (propensity from wealth, ~0.04)
- **Julia module:** `HouseholdMod` in `agents/household.jl`

### Firm
- **Theory:** Keen (1995) nonlinear investment function
- **Balance sheet:** Assets: capital, deposits | Liabilities: bank_loans | Net worth: assets - liabilities
- **Key equations:**
  - `profit_rate = (1 - omega) - r * d` (omega = wage share, d = debt ratio)
  - `investment = floor + slope * exp(coeff * profit_rate)` (nonlinear — drives instability)
- **Parameters:** floor (min investment), slope, coeff (sensitivity to profit), nu (capital-output ratio)
- **Julia module:** `FirmMod` in `agents/firm.jl`

### BankAgent
- **Theory:** Basel III regulatory framework (CRD V / CRR III)
- **Balance sheet:** Assets: loans, sovereign_bonds, reserves, hqla_other | Liabilities: deposits, interbank_borrowing, cb_borrowing | Net worth: equity
- **Key constraints (ALL affect sovereign demand):**
  - `cet1_ratio = equity / risk_weighted_assets` >= 4.5% (+ buffers + G-SIB surcharge)
  - `risk_weighted_assets` = loans * rw_corporate + sovereign_bonds * **0.0** (THE privilege)
  - `hqla = reserves + sovereign_bonds` (Level 1, no haircut, no cap)
  - `lcr = hqla / net_cash_outflows` >= 100%
  - `nsfr`: sovereign bonds need only 5% RSF vs 65-85% for corporate
  - `max_new_lending` = min(capital constraint, liquidity constraint, leverage constraint)
- **Parameters:** rw_sovereign (0.0 for C6), rw_corporate (0.65-1.5), cet1_min (4.5%), gsib_surcharge (1.0-3.5%), nsfr_sovereign_rsf (0.05)
- **Julia module:** `BankMod` in `agents/bank.jl`

### CentralBank
- **Theory:** Taylor rule + QE/QT operations
- **Balance sheet:** Assets: sovereign_bonds (QE portfolio), fx_reserves | Liabilities: reserves (bank deposits), currency | Net worth: (can be negative)
- **Key operations:**
  - Policy rate setting (Taylor rule: r = r* + 0.5*(pi - pi*) + 0.5*(y - y*))
  - QE: purchase sovereign bonds from banks, credit reserves
  - Swap line provision: unlimited USD to C6 CBs at OIS + 25bps
- **Julia module:** `CentralBankMod` in `agents/central_bank.jl`

### Government
- **Theory:** Functional finance (Lerner), deficit = bonds
- **Balance sheet:** Assets: tax_revenue_claim | Liabilities: sovereign_bonds | Net worth: (typically negative)
- **Key equations:**
  - `deficit = spending - tax_revenue`
  - `bond_issuance = deficit` (government borrows to cover shortfall)
  - Primary dealers must bid at auctions (Pillar 3)
- **Julia module:** `GovernmentMod` in `agents/government.jl`

### RestOfWorld
- **Theory:** Interest rate parity + risk premium
- **Balance sheet:** Assets: foreign_reserves, sovereign_bonds_held | Liabilities: external_debt
- **Key equations:**
  - `capital_flow = sensitivity * (domestic_rate - foreign_rate + risk_premium)`
  - Positive flow = capital inflow (demand for domestic bonds)
- **Julia module:** `RestOfWorldMod` in `agents/rest_of_world.jl`

### InsuranceAgent
- **Theory:** Solvency II (EU), similar regimes globally
- **Balance sheet:** Assets: sovereign_bonds, corporate_bonds, equities | Liabilities: technical_provisions | Net worth: own_funds
- **Key constraints:**
  - `scr` (Solvency Capital Requirement) — sovereign bonds have **0% spread charge** (THE insurance privilege)
  - `solvency_ratio = own_funds / scr` >= 100%
- **Julia module:** `InsurerMod` in `agents/insurer.jl`

### PensionAgent
- **Theory:** Liability-Driven Investment (LDI)
- **Balance sheet:** Assets: sovereign_bonds, corporate_bonds, equities | Liabilities: pension_obligations | Net worth: surplus/deficit
- **Key constraints:**
  - `funding_ratio = assets / liabilities` — target >= 100%
  - LDI matching: pension liabilities are long-duration → hold long-duration sovereign bonds
  - Duration matching requirement drives structural sovereign demand (THE pension privilege)
- **Julia module:** `PensionMod` in `agents/pension.jl`

---

## V2 Agents (Planned — 8 additional types)

### DealerAgent (Sprint 24)
- **Theory:** Pillar 3 — primary dealer oligopoly, information advantage
- **Balance sheet:** Assets: sovereign_bond_inventory, derivatives_portfolio (IRS, CDS) | Liabilities: repo_funding, margin_posted | Net worth: trading_capital
- **Behavioral rules:**
  - Inventory management: target zero net position, lean against customer flow
  - Market-making: bid-ask = f(inventory, volatility, funding_cost)
  - Auction bidding: must participate per PD obligations, bid based on expected demand
  - Cross-market information: sees flows in cash + derivatives simultaneously
- **Key test:** Do 8 heterogeneous dealers produce oligopoly pricing power?
- **Depends on:** Sprint 16 (OTC ontology), Sprint 22 (SFC rewrite)

### HedgeFundAgent (Sprint 25)
- **Theory:** Leverage-constrained speculation, procyclical behavior
- **Balance sheet:** Assets: long_positions | Liabilities: short_positions, margin_loans (from prime broker) | Net worth: NAV
- **Behavioral rules:**
  - Leverage target: gross_exposure / NAV = target_leverage (varies by strategy: 2-8x)
  - Margin call dynamics: when NAV drops -> forced deleveraging -> fire sales
  - Strategy types: macro, relative value, long/short equity
- **Key test:** Reproduce March 2020 dash-for-cash dynamics

### MMFAgent (Sprint 25)
- **Theory:** SEC Rule 2a-7, shadow banking run dynamics
- **Balance sheet:** Assets: T-bills, repo, commercial_paper | Liabilities: shares (NAV ~ $1.00) | Net worth: buffer
- **Behavioral rules:**
  - Liquidity requirements: daily >= 10%, weekly >= 30%
  - NAV types: CNAV (constant), LVNAV (low-volatility), VNAV (variable)
  - Run trigger: if weekly liquid < 30% → gate/fee mechanism → potential run
- **Key test:** Reproduce September 2008 Reserve Primary Fund break-the-buck

### ShadowBankAgent (Sprint 25)
- **Theory:** Pozsar (2012) — credit intermediation outside regulated banking
- **Balance sheet:** Assets: structured_products, leveraged_loans | Liabilities: wholesale_funding, CP | Net worth: thin equity
- **Behavioral rules:**
  - Regulatory arbitrage: operates outside Basel constraints
  - Maturity transformation: borrow short, lend long (without deposit insurance)
  - Fragility: wholesale funding can evaporate in stress

### RealEstateAgent (Sprint 26)
- **Theory:** Credit-property feedback loop
- **Balance sheet:** Assets: property_portfolio | Liabilities: mortgages | Net worth: equity
- **Behavioral rules:**
  - Property price = f(momentum, fundamentals, credit_availability)
  - Mortgage origination constrained by LTV caps, DTI caps, stress test rates (from ontology)
  - Feedback: rising prices -> more collateral -> more lending -> rising prices
- **Key test:** Reproduce 2007-2009 US property cycle

### RepoMarket (Sprint 29)
- **Theory:** Gorton & Metrick (2012) securitized banking + repo runs, Krishnamurthy (2010) haircut spirals
- **Not a traditional agent** — price-setting mechanism (OFF-SFC), sets secured funding cost
- **Key state:** repo_rate, base_spread, stress_spread, haircut, repo_rate_history
- **Key equations:**
  - `repo_rate = policy_rate + base_spread + stress_spread` (3-component)
  - `stress_spread = stress_sensitivity * max(0, yield_stress - threshold) + fire_sale_component`
  - `haircut = base_haircut * (1 + stress_factor)` — Krishnamurthy amplification
- **Integration:** Step 11.6 (between dealer P&L and HF). mREIT NII references repo_rate instead of policy_rate directly.
- **Key test:** Stress widens repo spread, haircut rises under fire sale pressure
- **Julia module:** `RepoMarketMod` in `markets/repo_market.jl`

### SwapMarket (Sprint 24)
- **Theory:** Pillar 5 — OTC price discovery
- **Not a traditional agent** — market mechanism that aggregates dealer quotes
- **Key outputs:**
  - Endogenous swap rates (2Y, 5Y, 10Y, 30Y) — emerge from dealer interactions
  - Swap spread = swap rate - Treasury yield (can be negative, as observed since 2015)
  - CDS spreads from fiscal fundamentals + dealer positioning
  - IM/VM margin calls computed per CCP rules, funded from dealer balance sheets
- **THE PILLAR 5 TEST:** Granger causality from swap rates to bond yields

### FXMarket (Sprint 27)
- **Theory:** UIP violations, risk premium, CB intervention
- **Key outputs:**
  - Exchange rates for all country pairs
  - Cross-currency basis (tight for C6 with swap lines, wide for EM)
  - Capital flow dynamics based on rate differentials + risk
- **Key test:** C6 cross-currency bases contained vs EM bases widening in stress

### EnergyAgent (Sprint 27)
- **Theory:** Commodity pricing as monetary constraint
- **Key outputs:**
  - Oil/gas/commodity prices
  - Petrodollar recycling: oil revenues -> Treasury purchases -> dollar demand
  - Energy intensity impact on production costs (linked to Production Network)
- **Key test:** 2022 energy crisis transmission to EUR depreciation

### ProductionNetwork (Sprint 28 + Ghosh Sprint 30)
- **Theory:** 20-sector Leontief IO (Acemoglu et al. 2012, Baqaee & Farhi 2019, Gabaix 2011) + Ghosh (1958) supply-push
- **Not a traditional agent** — OFF-SFC sector-level production module
- **Key state:** 20 SectorState structs, IO matrix A, Leontief inverse L, Ghosh matrix B, Ghosh inverse G, output vector
- **Demand-pull (Leontief):** Backward linkages — demand shock propagates to suppliers via L = (I-A)^{-1}
- **Supply-push (Ghosh, Sprint 30):** Forward linkages — supply constraint propagates to customers via G = (I-B)^{-1}
  - B[i,j] = A[i,j] * x[j] / x[i] (output allocation coefficient)
  - Binding constraint: `aggregate_output_multiplier = min(demand_pull, supply_push)`
- **Credit channel:** Bigio & La'O (2020) credit-production feedback via banking system
- **Key tests:** CD-7 COVID K-shaped recovery, Ghosh mining→chemicals propagation
- **Julia module:** `ProductionNetworkMod` in `agents/production_network.jl`

---

## Agent Interaction Matrix

```
Household <-> Firm: labor (wages), consumption (spending)
Firm <-> Bank: credit (loans), deposits
Bank <-> CentralBank: reserves, policy rate, swap lines
Bank <-> Government: bond purchases (sovereign demand from privilege stack)
Government <-> Household: taxes, transfers
Insurer <-> Government: sovereign bond demand (0% spread charge)
Pension <-> Government: sovereign bond demand (LDI matching)
Dealer <-> Government: auction bidding, market-making (Pillar 3)
Dealer <-> SwapMarket: price discovery (Pillar 5)
HedgeFund <-> Bank: prime brokerage, margin
HedgeFund <-> RepoMarket: secured funding cost (repo_rate)
MMF <-> Bank: wholesale funding, repo
MMF <-> RepoMarket: secured funding cost (repo_rate)
RealEstate (mREIT) <-> RepoMarket: NII references repo_rate
All <-> RestOfWorld: capital flows, FX
```
