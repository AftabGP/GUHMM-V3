# Sprint 26 Literature Review: RealEstateAgent in an AB-SFC Framework

**Principal Investigator:** Muhammad Aftab Ali, BSc, MSc (Economics)
**Target Journal:** Peer-reviewed heterodox economics journal
**Date:** 2026-04-02
**Purpose:** Academic literature review for implementing a RealEstateAgent in the GUHMM V2
agent-based stock-flow consistent macroeconomic model, targeting reproduction of the
2004-2008 US Minsky cycle (CD-6).

---

## 1. Theoretical Foundations: The Credit-Property Feedback Loop

### 1.1 Kiyotaki & Moore (1997) — Collateral Amplification

**Citation:** Kiyotaki, N. and Moore, J. (1997). 'Credit Cycles', *Journal of Political
Economy*, 105(2), pp. 211-248.

**Key finding:** Durable assets serve a dual role as both factors of production and
collateral for loans. When borrowers cannot be forced to repay unless debt is secured,
a dynamic interaction between credit limits and asset prices creates a powerful
amplification mechanism: small, temporary shocks to technology or income distribution
generate large, persistent fluctuations in output and asset prices.

**Core mechanism — the collateral constraint:**

```
B_{t} <= q_{t+1} * K_{t} / R
```

where `B_t` is borrowing at time t, `q_{t+1}` is the expected asset price next period,
`K_t` is collateral (land/capital), and `R` is the gross interest rate. The binding
constraint creates a feedback loop: a negative productivity shock reduces collateral
value, tightening credit limits, forcing asset sales, further depressing prices.

**Amplification dynamics:**

```
Delta_q_t = (1 / (1 - c)) * Delta_epsilon_t
```

where `c` is the fraction of asset value that can be borrowed against (the LTV ratio)
and `epsilon` is the exogenous shock. With `c = 0.9` (90% LTV), a 1% shock produces
a 10% price response — the *collateral multiplier*.

**Relevance to GUHMM RealEstateAgent:** The Kiyotaki-Moore constraint is the
theoretical foundation for the LTV-mediated feedback loop. The RealEstateAgent must
implement a collateral constraint where household borrowing capacity is a function of
current property value times the regulatory LTV cap. When property prices fall, borrowing
capacity contracts, reducing effective demand, which further depresses prices. This is
the core amplification channel.

**Design implication:** The agent's `max_mortgage()` function should compute:
```julia
max_mortgage(re::RealEstateAgent) = re.property_value * re.ltv_cap
```
and available credit should be `min(max_mortgage, bank.max_new_lending())`.

---

### 1.2 Iacoviello (2005) — Collateral Constraints in a DSGE Framework

**Citation:** Iacoviello, M. (2005). 'House Prices, Borrowing Constraints, and Monetary
Policy in the Business Cycle', *American Economic Review*, 95(3), pp. 739-764.

**Key finding:** A monetary business cycle model with nominal loans and collateral
constraints tied to housing values shows that (a) demand shocks move housing and nominal
prices in the same direction and are amplified and propagated over time; (b) the
financial accelerator is not uniform — nominal debt dampens supply shocks; and (c)
collateral effects dramatically improve the response of aggregate demand to housing
price shocks.

**The Iacoviello collateral constraint (household version):**

```
b_t <= m * E_t[q_{t+1} * h_t * pi_{t+1}] / R_t
```

where `b_t` is nominal borrowing, `m` is the maximum LTV ratio (exogenous policy
parameter), `q_{t+1}` is the expected real house price, `h_t` is housing stock,
`pi_{t+1}` is expected inflation, and `R_t` is the nominal interest rate.

**House price determination (asset pricing equation):**

```
q_t = j / (U'(c_t) * h_t) + beta * E_t[q_{t+1}] + m * lambda_t * E_t[q_{t+1} * pi_{t+1}] / R_t
```

where `j` is the weight of housing in utility, `lambda_t` is the Lagrange multiplier
on the borrowing constraint (shadow price of credit), and `beta` is the discount factor.
When the constraint binds (`lambda_t > 0`), housing carries a *collateral premium*
above its use value.

**Relevance to GUHMM RealEstateAgent:** Iacoviello provides the clearest formalization
of how LTV policy transmits to house prices via the collateral channel. The key insight
for GUHMM is that the *shadow price of credit* (lambda) amplifies house price responses
to shocks when the borrowing constraint binds. In an AB-SFC setting, this maps to:
when banks' willingness to lend (constrained by Basel III ratios) exceeds the regulatory
LTV cap, the LTV cap becomes the binding constraint and house prices carry a premium.

**Design implication:** The house price equation should include a collateral premium
term that is positive when the LTV constraint binds and zero otherwise.

---

### 1.3 Bernanke, Gertler & Gilchrist (1999) — The Financial Accelerator

**Citation:** Bernanke, B.S., Gertler, M., and Gilchrist, S. (1999). 'The Financial
Accelerator in a Quantitative Business Cycle Framework', in Taylor, J.B. and Woodford,
M. (eds.) *Handbook of Macroeconomics*, Vol. 1C. Amsterdam: Elsevier, pp. 1341-1393.

**Key finding:** Credit market imperfections create a *financial accelerator* where
endogenous developments in credit markets amplify and propagate shocks. The external
finance premium (the wedge between the cost of external funds and the opportunity cost
of internal funds) is inversely related to borrowers' net worth. Since net worth is
procyclical, the premium is countercyclical, magnifying fluctuations.

**External finance premium:**

```
S(.) = S(B_t / N_t)    where S'(.) > 0
```

The premium `S` is increasing in the leverage ratio `B_t / N_t` (borrowing over net
worth). Higher leverage implies higher agency costs, raising the cost of credit.

**Relevance to GUHMM RealEstateAgent:** The BGG financial accelerator operates through
firm balance sheets, but the identical logic applies to household mortgage borrowing.
When house prices rise, household net worth increases, reducing the external finance
premium (i.e., the mortgage spread), enabling more borrowing, driving prices higher.
The GUHMM implementation should track household net worth as `property_value - mortgage_outstanding`
and make credit conditions (mortgage rate spread) a function of this net worth.

---

### 1.4 Geanakoplos (2010) — The Leverage Cycle

**Citation:** Geanakoplos, J. (2010). 'The Leverage Cycle', in Acemoglu, D., Rogoff,
K., and Woodford, M. (eds.) *NBER Macroeconomics Annual 2009*, Vol. 24. Chicago:
University of Chicago Press, pp. 1-66.

**Key finding:** Leverage is determined endogenously by supply and demand in
equilibrium. During booms, optimistic agents bid up asset prices and leverage increases;
during busts, leverage collapses, forcing sales that overshoot fundamentals. The
leverage cycle — not just the interest rate — is the critical amplification mechanism.

**Leverage dynamics:**

```
Leverage = Asset Value / Equity = 1 / (1 - LTV)
```

At LTV = 95% (pre-crisis US), leverage = 20x. At LTV = 80% (post-crisis), leverage = 5x.
A shift from 95% to 80% LTV reduces purchasing power by 75%, independent of interest rates.

**Housing application (from Geanakoplos 2010):** Home buyers in 2006 could obtain
mortgages leveraged 20:1 with a 5% down payment. Toxic mortgage securities averaged
16:1 leverage. After the crisis, de-leveraging was the primary reason prices continued
falling — not interest rates (which were cut to zero).

**Relevance to GUHMM RealEstateAgent:** Geanakoplos demonstrates that leverage
regulation (LTV caps) is far more potent than interest rate policy for housing markets.
The RealEstateAgent should implement endogenous leverage that varies with market
conditions: LTV expands during booms (credit supply easing) and contracts during busts
(tightening). The macroprudential policy experiment should test fixed LTV caps vs.
countercyclical LTV limits.

**Design implication:** Implement an `effective_ltv()` function that varies procyclically
in the absence of macroprudential intervention:
```julia
effective_ltv(re::RealEstateAgent, cycle_indicator::Float64) =
    re.base_ltv + re.ltv_cyclicality * cycle_indicator
```
where `cycle_indicator` could be the credit-to-GDP gap.

---

### 1.5 Brunnermeier & Pedersen (2009) — Margin Spirals

**Citation:** Brunnermeier, M.K. and Pedersen, L.H. (2009). 'Market Liquidity and
Funding Liquidity', *Review of Financial Studies*, 22(6), pp. 2201-2238.

**Key finding:** Market liquidity and funding liquidity are mutually reinforcing. Higher
margins/haircuts force deleveraging and sales, which increase volatility, which raises
margins further — creating destabilizing *liquidity spirals*. This provides the micro-
foundation for the dash-for-cash dynamics already implemented in GUHMM Sprint 25.

**Margin spiral equation:**

```
margin_t = f(volatility_t)    where f'(.) > 0
volatility_t = g(forced_sales_t)    where g'(.) > 0
forced_sales_t = h(margin_t - margin_{t-1})    where h'(.) > 0
```

The positive feedback among these three equations creates the spiral.

**Relevance to GUHMM RealEstateAgent:** The mortgage market exhibits the same spiral
dynamics as the securities market modeled in Sprint 25. When house prices fall,
LTV-based lending standards tighten (higher effective margin), forcing would-be buyers
out of the market, reducing demand, causing further price falls. The RealEstateAgent
should connect to the BankingSystem's `max_new_lending()` function such that bank
capital depletion from mortgage losses tightens credit supply endogenously.

---

## 2. Empirical Evidence: The US 2004-2008 Minsky Cycle

### 2.1 Mian & Sufi (2009, 2014) — Credit Supply Drives Housing Demand

**Citation (academic):** Mian, A. and Sufi, A. (2009). 'The Consequences of Mortgage
Credit Expansion: Evidence from the U.S. Mortgage Default Crisis', *Quarterly Journal
of Economics*, 124(4), pp. 1449-1496.

**Citation (book):** Mian, A. and Sufi, A. (2014). *House of Debt: How They (and You)
Caused the Great Recession, and How We Can Prevent It from Happening Again*. Chicago:
University of Chicago Press.

**Key findings:**
1. The sharp increase in mortgage credit from 2002-2005 was driven by a *supply-side*
   shift — lenders expanded credit to subprime ZIP codes that previously had high
   denial rates. This was not demand-driven.
2. Homeowners extracted $0.25 for every $1 increase in home equity (marginal propensity
   to borrow from housing wealth = 0.25).
3. The credit-driven household demand channel: credit supply expansion raises house
   prices, which raises collateral values, enabling further borrowing — a self-
   reinforcing cycle that eventually reverses.
4. High household leverage amplified the consumption collapse: high-LTV households cut
   consumption most sharply when prices fell.

**Regression specification (Mian & Sufi 2009):**

```
Delta(Mortgages)_{z,t} = alpha + beta * SubprimeShare_{z,1996} + gamma * X_{z,t} + delta_c + epsilon_{z,t}
```

where `z` indexes ZIP codes, `SubprimeShare_{z,1996}` is the latent demand measure
(fraction of subprime borrowers in 1996), `X` is a vector of controls, and `delta_c`
is county fixed effects. The identification exploits within-county variation.

**Relevance to GUHMM RealEstateAgent:** Mian & Sufi's evidence directly supports the
credit-supply-driven housing cycle that GUHMM must reproduce. The RealEstateAgent
should not model house prices as a function of "fundamentals" alone — credit availability
must be a primary determinant. The MPC from housing wealth (0.25) provides a calibration
target for the household consumption response to property price changes.

**Design implication:** Add a `housing_wealth_effect` parameter to HouseholdMod:
```julia
consumption_housing(h::Household, delta_property_value::Float64) =
    h.mpc_housing * delta_property_value
```
with `mpc_housing` calibrated to 0.20-0.25 (Mian & Sufi 2014).

---

### 2.2 Case & Shiller (2003) — Expectations Formation

**Citation:** Case, K.E. and Shiller, R.J. (2003). 'Is There a Bubble in the Housing
Market?', *Brookings Papers on Economic Activity*, 2003(2), pp. 299-342.

**Key finding:** A housing bubble is "a situation in which excessive public expectations
of future price increases cause prices to be temporarily elevated." Survey data from
homebuyers (1988 and 2003) shows that (a) long-term (10-year) price expectations were
the most striking feature — homebuyers in bubble markets expected 12-16% annual
appreciation over the next decade; (b) most homebuyers did not perceive themselves to be
in a bubble; (c) first-time buyers feared being "priced out forever," creating urgency
to buy at any price.

**Extrapolative expectations model (implied by Case-Shiller surveys):**

```
E_t[Delta_p_{t+1}] = alpha + beta * Delta_p_{t} + epsilon_t
```

where `Delta_p_t` is the observed house price change. With `beta > 0`, past appreciation
feeds forward into expected future appreciation — a *momentum* or *adaptive expectations*
mechanism that is fundamentally non-rational and inherently destabilizing.

**Relevance to GUHMM RealEstateAgent:** Case & Shiller provide the behavioral
micro-foundation for expectations formation that must be heterodox (non-rational
expectations). The RealEstateAgent should use adaptive/extrapolative expectations
where agents form house price expectations based on recent observed price changes,
consistent with the post-Keynesian emphasis on fundamental uncertainty and
convention-based behavior.

**Design implication:** Implement an expectations module:
```julia
mutable struct HousingExpectations
    expected_appreciation::Float64
    extrapolation_weight::Float64  # beta in the equation above
    memory_length::Int             # quarters of price history used
end

function update_expectations!(exp::HousingExpectations, price_history::Vector{Float64})
    recent_change = (price_history[end] - price_history[end-1]) / price_history[end-1]
    exp.expected_appreciation = exp.extrapolation_weight * recent_change
end
```

---

### 2.3 Jordà, Schularick & Taylor (2015) — Leveraged Bubbles

**Citation:** Jordà, O., Schularick, M., and Taylor, A.M. (2015). 'Leveraged Bubbles',
*Journal of Monetary Economics*, 76(S), pp. S1-S20.

**Key finding:** Using data from 17 countries over 140 years, the authors demonstrate
that what makes some bubbles more dangerous than others is *credit*. When fuelled by
credit booms, asset price bubbles increase financial crisis risks; upon collapse, they
are followed by deeper recessions and slower recoveries. Credit-financed *housing* price
bubbles are a "particularly dangerous phenomenon" — more so than equity bubbles.

**Empirical classification:**

| Bubble Type | Crisis Probability | GDP Loss (5yr) |
|-------------|-------------------|----------------|
| Equity bubble (no credit) | Low | Moderate |
| Equity bubble (with credit) | Medium | Significant |
| Housing bubble (no credit) | Medium | Moderate |
| **Housing bubble (with credit)** | **High** | **Severe** |

The interaction between credit growth and housing appreciation is *multiplicative*,
not additive — mirroring the nonlinear privilege stack interactions in GUHMM's Monte
Carlo counterfactual (Pillar 2).

**Relevance to GUHMM RealEstateAgent:** This paper provides the strongest empirical
justification for placing the credit-property feedback loop at the centre of the
RealEstateAgent design. The agent must track both credit growth (mortgage origination)
*and* price appreciation simultaneously, and the crisis trigger should be the
*combination* of high credit growth and rapid price appreciation — not either alone.

**Calibration target:** The US 2004-2006 period should show simultaneous high credit
growth (>10% annual) and rapid price appreciation (>10% annual on Case-Shiller).

---

### 2.4 Jordà, Schularick & Taylor (2016) — The Great Mortgaging

**Citation:** Jordà, O., Schularick, M., and Taylor, A.M. (2016). 'The Great
Mortgaging: Housing Finance, Crises and Business Cycles', *Economic Policy*, 31(85),
pp. 107-152.

**Key finding:** Using a new long-run dataset of disaggregated bank credit for 17
advanced economies since 1870, the share of mortgages on banks' balance sheets
*doubled* during the twentieth century. Financial stability risks have shifted from
business lending to real estate lending. Mortgage credit booms are the single best
predictor of financial crises in advanced economies.

**The structural shift:**

| Period | Mortgage Share of Bank Credit |
|--------|------------------------------|
| 1900 | ~30% |
| 1950 | ~35% |
| 1970 | ~40% |
| 2000 | ~60% |

**Relevance to GUHMM RealEstateAgent:** This paper establishes that the RealEstateAgent
is not a peripheral addition — it represents the *dominant* channel of bank credit
creation in modern economies. In GUHMM, the BankAgent currently has a single `loans`
field. Sprint 26 should disaggregate this into `mortgage_loans` and `corporate_loans`,
with mortgage_loans representing ~60% of total bank credit (calibrated to the Jordà
et al. 2016 finding).

**Design implication:** Modify BankAgent or BankingSystem to track:
```julia
mortgage_loans::Float64      # ~60% of total loans
corporate_loans::Float64     # ~40% of total loans
mortgage_rw::Float64         # Basel SA: 20-75% depending on LTV
```

---

### 2.5 Drehmann & Juselius (2014) — Credit-to-GDP Gap Methodology

**Citation:** Drehmann, M. and Juselius, M. (2014). 'Evaluating Early Warning
Indicators of Banking Crises: Satisfying Policy Requirements', *International Journal
of Forecasting*, 30(3), pp. 759-780.

See also: Drehmann, M., Borio, C., and Tsatsaronis, K. (2011). 'Anchoring
Countercyclical Capital Buffers: The Role of Credit Aggregates', *BIS Working Papers*,
No. 355.

**Key finding:** The credit-to-GDP gap (the deviation of the credit-to-GDP ratio from
its long-run HP-filtered trend) is the single best early warning indicator of banking
crises at horizons of 2-5 years. A gap exceeding 10 percentage points signals elevated
risk; the Basel III countercyclical capital buffer is activated when the gap exceeds
2 percentage points.

**Computation:**

```
gap_t = (Credit_t / GDP_t) - Trend_t
Trend_t = HP_filter(Credit / GDP, lambda = 400,000)
```

The one-sided (backward-looking) Hodrick-Prescott filter with smoothing parameter
lambda = 400,000 (much higher than the standard 1,600 for quarterly data) produces a
very smooth trend, capturing only the long-run structural level of credit-to-GDP.

**US credit-to-GDP gap trajectory (BIS data):**

| Year | Approx. Gap (pp) | Signal |
|------|-------------------|--------|
| 2003 | +2 to +4 | Buffer activation zone |
| 2004 | +5 to +8 | Elevated risk |
| 2005 | +8 to +11 | High risk |
| 2006 | +10 to +12 | Crisis warning |
| 2007 | +8 to +10 | Still elevated (peak passed) |
| 2008 | +4 to +6 | Declining as crisis hits |

The gap peaked in 2006 at approximately 10-12 percentage points, breaching the 10pp
threshold that Drehmann & Juselius identify as the high-risk zone.

**Relevance to GUHMM RealEstateAgent:** The credit-to-GDP gap provides a direct
calibration target for the model's endogenous credit dynamics. The simulation should
generate a credit-to-GDP gap trajectory that (a) crosses the 2pp threshold around
2004, (b) peaks near 10-12pp in 2006, and (c) declines thereafter as the crisis hits.
This is measurement M1 (Debt Gap) in the GUHMM research framework.

**Design implication:** Add a credit-to-GDP gap computation to SimulationResults:
```julia
credit_to_gdp_gap = (total_credit / gdp) - hp_trend(total_credit / gdp, lambda=400_000)
```

---

## 3. Empirical Calibration Targets: US 2003-2009

### 3.1 House Price Trajectory (Case-Shiller)

**Source:** S&P CoreLogic Case-Shiller U.S. National Home Price Index (FRED: CSUSHPINSA).

| Year | Index Level (approx.) | YoY Change |
|------|-----------------------|------------|
| 2003 | 143 | +7.7% |
| 2004 | 161 | +12.5% |
| 2005 | 184 | +14.3% |
| 2006 Q2 (peak) | 198-206 | +6.3% (decelerating) |
| 2007 | 185 | -6.5% |
| 2008 | 159 | -14.0% |
| 2009 Q1 (trough rate) | 134 | -19.0% (record low YoY) |
| 2012 Q1 (trough level) | 114 | — |

**Peak-to-trough decline:** Approximately 34% nationally (20-city composite), with
greater declines in bubble markets (Las Vegas: -62%, Phoenix: -56%, Miami: -51%).

**Calibration target:** The GUHMM simulation should reproduce:
- Acceleration phase: 2003-2005 with >10% annual appreciation
- Deceleration: 2006 with positive but declining growth
- Crash: 2007-2009 with peak-to-trough of 25-35%
- Duration: approximately 6 years from peak to trough (2006-2012)

### 3.2 Mortgage Origination Volumes

**Sources:** Mortgage Bankers Association (MBA); Inside Mortgage Finance (IMF).

| Year | Total Originations (approx.) | Subprime Share | Purchase Share |
|------|------------------------------|----------------|----------------|
| 2001 | $2.2T | ~8% | ~40% |
| 2002 | $2.9T | ~8% | ~35% |
| 2003 | $3.7T (record) | ~8% | ~30% (refi boom) |
| 2004 | $2.8T | ~18% | ~55% |
| 2005 | $3.1T | ~20% | ~55% |
| 2006 | $2.8T | ~20% | ~55% |
| 2007 | $2.3T | ~14% (collapsing) | ~60% |
| 2008 | $1.5T | ~3% | ~65% |

Key observations:
- 2003 was the all-time origination record, driven by refinancing (low rates)
- 2004-2006 saw a compositional shift: subprime share tripled from ~8% to ~20%
- Total volume declined modestly but *risk* increased dramatically
- The subprime share collapsed in 2007-2008 as securitization markets froze

**Calibration target:** The model should reproduce the credit quality deterioration
(rising subprime share) even as total volume plateaus, and the sharp credit contraction
in 2007-2008.

### 3.3 LTV Ratios

**Sources:** Duca, Muellbauer & Murphy (2010), FRBSF Working Paper; BIS Working Paper
No. 259 (2008); Urban Institute (2018).

| Period | First-Time Buyer Avg. LTV | Overall Avg. LTV |
|--------|---------------------------|-------------------|
| Late 1990s | ~85% | ~78% |
| 2003 | ~90% | ~80% |
| 2005 | ~93% | ~83% |
| 2006 (peak) | ~94-95% | ~85% |
| 2009 (post-crisis) | ~90% | ~80% |
| 2012+ (post-QM) | ~87-90% | ~75-80% |

Key observations:
- First-time buyer LTV rose from ~85% to ~95% during the boom — a 10pp relaxation
- Explicit 100% financing became common in 2005-2006
- ~18% of mortgages originated in 2006 were in negative equity by year-end
- Post-crisis (Dodd-Frank QM rules), LTV standards tightened back to pre-boom levels

**Calibration target:** The RealEstateAgent should have LTV that starts at ~80%,
drifts upward to ~90-95% during the boom phase, and contracts back to ~80% post-crisis.

### 3.4 Credit-to-GDP Gap

**Source:** BIS credit-to-GDP gap data (data.bis.org/topics/CREDIT_GAPS).

The US credit-to-GDP gap followed the trajectory described in Section 2.5. The Basel
III countercyclical buffer threshold of 2pp was breached around 2003-2004; the gap
peaked at ~10-12pp in 2006; it returned below 2pp by 2009-2010.

**Calibration target:** The simulated credit-to-GDP gap should cross 2pp approximately
4-5 years before the crisis peak, consistent with Drehmann & Juselius's finding that
the gap provides a 2-5 year early warning signal.

---

## 4. Agent-Based Housing Models: State of the Art

### 4.1 Geanakoplos, Axtell, Farmer et al. (2012) — Washington DC ABM

**Citation:** Geanakoplos, J., Axtell, R., Farmer, J.D., Howitt, P., Conlee, B.,
Goldstein, J., Hendrey, M., Palmer, N.M., and Yang, C.-Y. (2012). 'Getting at
Systemic Risk via an Agent-Based Model of the Housing Market', *American Economic
Review (Papers & Proceedings)*, 102(3), pp. 53-58.

**Key finding:** An agent-based model of the Washington DC housing market using all
transactions from 1997-2009, scaled to >2 million households. The model demonstrates
that the housing boom and bust was due *in large part to changes in leverage* rather
than interest rates. Tighter interest rate policy reduces bubble size only marginally;
tighter leverage regulation has a substantial effect.

**Model features:**
- Individual households with heterogeneous income, wealth, and expectations
- Banks setting LTV limits based on market conditions
- Decentralized matching in the housing market (bilateral search)
- Endogenous leverage that varies procyclically

**Relevance to GUHMM:** This is the closest existing agent-based model to what GUHMM's
RealEstateAgent needs. However, Geanakoplos et al. do not use SFC accounting and the
model is partial-equilibrium (housing market only, not embedded in a full macro model).
GUHMM's advantage is the integration of real estate with the full banking system, dealer
network, NBFI sector, and sovereign bond market — enabling the credit-property-sovereign
doom loop that Geanakoplos et al. cannot capture.

---

### 4.2 Baptista, Farmer, Hinterschweiger, Low, Tang & Uluc (2016) — Bank of England ABM

**Citation:** Baptista, R., Farmer, J.D., Hinterschweiger, M., Low, K., Tang, D., and
Uluc, A. (2016). 'Macroprudential Policy in an Agent-Based Model of the UK Housing
Market', Bank of England Staff Working Paper No. 619.

**Key finding:** A calibrated ABM of the UK housing market used for macroprudential
policy assessment. The model distinguishes four household types: first-time buyers,
homeowners, buy-to-let investors, and renters. LTV and loan-to-income (LTI) caps are
tested as macroprudential tools.

**Model features:**
- Heterogeneous households calibrated from UK micro-data
- LTV and LTI caps as policy instruments
- Rent determination in a separate rental market
- Bank lending decisions constrained by regulatory limits

**Relevance to GUHMM:** The Bank of England model provides a validated framework for
how macroprudential LTV/DTI caps should be parameterized in an ABM. However, it lacks
SFC consistency and does not connect to the broader financial system (no interbank
market, no NBFI sector, no sovereign bond market). GUHMM's integration of the
RealEstateAgent with the full financial system is the key differentiator.

**Design implication from Baptista et al.:** Distinguish household types by their
interaction with the housing market:
- First-time buyers (LTV-constrained, price-takers)
- Existing homeowners (equity-rich, can trade up)
- Buy-to-let investors (leveraged, yield-seeking)
Each type responds differently to LTV/DTI policy changes.

---

### 4.3 Erlingsson, Teglio, Cincotti, Stefansson, Raberto & Gallegati (2014) — EURACE Housing

**Citation:** Erlingsson, E.J., Teglio, A., Cincotti, S., Stefansson, H., Raberto, M.,
and Gallegati, M. (2014). 'Housing Market Bubbles and Business Cycles in an Agent-Based
Credit Economy', *Economics: The Open-Access, Open-Assessment E-Journal*, 8(2014-8).

**Key finding:** The EURACE macroeconomic simulator with an integrated housing sector
and mortgage mechanism shows that the presence of a housing market has "relevant
macroeconomic implications, driven mainly by the additional amount of endogenous money
injected into the economy by new mortgages." Mortgage credit creation supports and
stabilises aggregate demand during normal times but amplifies downturns when prices
reverse.

**Mortgage mechanism:**
- Credit money is endogenous, limited by Basel capital adequacy on the supply side
- Mortgage demand determined by household house-purchasing decisions
- LTV-based collateral constraint on individual mortgage origination
- Bank balance sheet feedback: mortgage losses deplete capital, tightening lending

**Relevance to GUHMM:** The EURACE housing extension provides the closest precedent for
integrating a housing sector into an AB-SFC macro model. The key design lesson is that
mortgage credit creation must be treated as endogenous money creation (consistent with
Pillar 1 of GUHMM and BoE 2014), flowing through the double-entry ledger. When a bank
creates a mortgage, it simultaneously creates a loan asset and a deposit liability —
this must go through `create_loan!()` in GUHMM's LedgerMod.

---

### 4.4 Caiani, Godin, Caverzasi, Gallegati, Kinsella & Stiglitz (2016) — AB-SFC Benchmark

**Citation:** Caiani, A., Godin, A., Caverzasi, E., Gallegati, M., Kinsella, S., and
Stiglitz, J.E. (2016). 'Agent Based-Stock Flow Consistent Macroeconomics: Towards a
Benchmark Model', *Journal of Economic Dynamics and Control*, 69, pp. 375-408.

**Key finding:** The foundational paper for AB-SFC macroeconomics proposes a coherent
framework combining agent-based heterogeneity with stock-flow consistent accounting.
The model includes households, consumption goods firms, capital goods firms, banks, a
central bank, and government. **It does not include a housing/real estate sector.**

**SFC accounting rules relevant to housing extension:**
1. Every financial asset is someone else's liability
2. All transactions must be recorded in both rows and columns of the flow matrix
3. Stock-flow norms ensure dynamic stability
4. The transaction flow matrix must be complete (no leaks)

**Relevance to GUHMM:** The Caiani et al. benchmark explicitly excludes housing,
creating a gap that GUHMM can fill. The RealEstateAgent must be integrated into the
existing SFC framework, meaning:
- Mortgage creation: Bank asset (mortgage_loan) = Household liability (mortgage_debt)
- Property transactions: Seller receives deposits = Buyer loses deposits + gains mortgage
- Mortgage interest: Household outflow = Bank income
- Default: Bank loss (loan write-off) = Household liability reduction

The transaction flow matrix for Sprint 26 must extend the existing 5-pair SFC identity
system to include a 6th pair: mortgage loans.

---

### 4.5 Poledna, Miess & Hommes (2023) — OECD-Scale ABM

**Citation:** Poledna, S., Miess, M.G., and Hommes, C. (2023). 'Economic Forecasting
with an Agent-Based Model', *European Economic Review*, 151, 104306.

**Key finding:** The first ABM that competes with VAR and DSGE models in out-of-sample
macroeconomic forecasting. Calibrated to a small open economy using micro and macro
data from national accounts, sector accounts, input-output tables, and census data.
Includes all ESA 2010 economic sectors with millions of heterogeneous agents. Adopted
by the Bank of Canada as a complement to their core macro models.

**Housing sector features:** The model incorporates real estate through the construction
sector and household balance sheets, but the housing market is not the primary focus.
The model's strength is its empirical grounding in national accounts data.

**Relevance to GUHMM:** Poledna et al. demonstrate that ABMs can achieve forecasting
accuracy comparable to mainstream models when calibrated to real data. For GUHMM, the
lesson is that the RealEstateAgent parameters must be grounded in empirical data (MBA
origination volumes, Case-Shiller prices, BIS credit gaps) rather than illustrative
values. Sprint 29's Black-it calibration should target these empirical moments.

---

### 4.6 Nikolaidi & Stockhammer (2017) — Minsky Models Survey

**Citation:** Nikolaidi, M. and Stockhammer, E. (2017). 'Minsky Models: A Structured
Survey', *Journal of Economic Surveys*, 31(5), pp. 1304-1331.

**Key finding:** The survey distinguishes two families of Minsky models: (a) *debt cycle
models* where debt dynamics drive instability but asset prices play a limited role, and
(b) *asset price cycle models* where asset prices are the key amplification mechanism.
Housing Minsky cycles belong to family (b). The survey identifies the credit-property
feedback loop as the central mechanism:

```
Credit expansion -> House price increase -> Collateral value increase ->
Further credit expansion -> ... -> Minsky moment -> Credit contraction ->
Price collapse -> Negative equity -> Default cascade
```

The Minsky taxonomy applies directly to mortgage borrowers:
- **Hedge finance:** Mortgage payments covered by income with margin
- **Speculative finance:** Interest-only mortgages, relying on refinancing
- **Ponzi finance:** Negative amortization, relying entirely on price appreciation

**Relevance to GUHMM RealEstateAgent:** The Nikolaidi-Stockhammer taxonomy provides the
theoretical framework for classifying mortgage quality within the simulation. The
RealEstateAgent should track the distribution of households across Minsky finance
categories, with the transition from hedge to speculative to Ponzi being the endogenous
indicator of crisis buildup.

**Design implication:** Implement a Minsky classification function:
```julia
function minsky_class(mortgage_payment::Float64, income::Float64, appreciation::Float64)
    dscr = income / mortgage_payment  # debt service coverage ratio
    if dscr > 1.2
        return :hedge
    elseif dscr > 0.8  # can cover interest, needs refinancing for principal
        return :speculative
    else  # relies on appreciation to avoid default
        return :ponzi
    end
end
```

---

## 5. Macroprudential Policy Literature

### 5.1 Claessens, Ghosh & Mihet (2013)

**Citation:** Claessens, S., Ghosh, S.R., and Mihet, R. (2013). 'Macro-Prudential
Policies to Mitigate Financial System Vulnerabilities', *Journal of International Money
and Finance*, 39, pp. 153-185.

**Key finding:** Analysis of ~2,800 banks in 48 countries (2000-2010) shows that
borrower-based tools (LTV caps, DTI limits) and institution-based tools (credit growth
limits) are effective in reducing asset growth during upswings. However, some measures
are counterproductive during downswings — relaxing LTV caps does not stimulate lending
when banks are capital-constrained.

**Asymmetry finding:** Macroprudential tools are more effective at restraining booms
than stimulating recoveries. This asymmetry mirrors GUHMM's Pillar 6 (Intervention
Asymmetry) — tightening is faster than loosening.

**Relevance to GUHMM:** The RealEstateAgent should implement LTV and DTI as binding
constraints that (a) effectively limit credit during booms when the constraint is
binding, but (b) have limited stimulative effect during busts when bank capital
constraints dominate. This requires the lending decision to be:
```julia
actual_lending = min(ltv_limit, dti_limit, bank_capital_limit)
```

---

### 5.2 Cerutti, Claessens & Laeven (2017)

**Citation:** Cerutti, E., Claessens, S., and Laeven, L. (2017). 'The Use and
Effectiveness of Macroprudential Policies: New Evidence', *Journal of Financial
Stability*, 28, pp. 203-224.

**Key finding:** Comprehensive documentation of macroprudential policy usage across 119
countries (2000-2013). Emerging economies use macroprudential tools most frequently.
Borrower-based measures (LTV caps, DTI limits) are effective at reducing leverage growth.
Advanced economies increasingly adopted these tools post-2008.

**Policy instrument effectiveness ranking:**
1. LTV caps — most effective at curbing housing credit growth
2. DTI/DSTI limits — effective at reducing household leverage
3. Countercyclical capital buffers — effective but slow to transmit
4. Risk weight floors on mortgages — moderate effectiveness
5. Dynamic provisioning — limited effectiveness

**Relevance to GUHMM:** The effectiveness ranking informs the priority of macroprudential
parameters to implement. LTV caps should be the primary policy instrument in the
RealEstateAgent, with DTI as secondary. The counterfactual experiment should test:
(a) no macroprudential intervention (laissez-faire LTV drift);
(b) fixed LTV cap at 80%;
(c) countercyclical LTV that tightens when credit-to-GDP gap exceeds 2pp.

---

### 5.3 BCBS Macroprudential Framework

**Citations:**
- BCBS (2010). 'Guidance for National Authorities Operating the Countercyclical Capital
  Buffer', Basel Committee on Banking Supervision, December 2010.
- BCBS (2010). 'Basel III: A Global Regulatory Framework for More Resilient Banks and
  Banking Systems', Basel Committee on Banking Supervision, December 2010 (rev. June 2011).
- BCBS (2019). 'Range of Practices in Implementing the Countercyclical Capital Buffer
  Policy', BCBS Working Paper No. 36.

**Key parameters for RealEstateAgent:**
- CCyB activation threshold: credit-to-GDP gap > 2pp
- CCyB maximum: 2.5% of RWA (can be higher at national discretion)
- Mortgage risk weights under Basel III SA:
  - LTV <= 50%: 20% RW
  - LTV 50-60%: 25% RW
  - LTV 60-80%: 30% RW
  - LTV 80-90%: 40% RW
  - LTV 90-100%: 50% RW
  - LTV > 100%: 70% RW
- Large exposure limit: 25% of Tier 1 capital (applies to single-name mortgage
  concentrations for large portfolios)

**Relevance to GUHMM:** The risk weight schedule creates a direct feedback from LTV
to bank capital requirements. Higher LTV mortgages consume more capital, which should
constrain `max_new_lending()` in the BankingSystem. The RealEstateAgent's mortgage
origination must feed into the bank's RWA calculation.

**Design implication:** Add a mortgage risk weight function:
```julia
function mortgage_risk_weight(ltv::Float64)::Float64
    ltv <= 0.50 && return 0.20
    ltv <= 0.60 && return 0.25
    ltv <= 0.80 && return 0.30
    ltv <= 0.90 && return 0.40
    ltv <= 1.00 && return 0.50
    return 0.70  # > 100% LTV
end
```

---

## 6. Synthesis: RealEstateAgent Design Specification

### 6.1 Theoretical Grounding

The RealEstateAgent synthesizes five theoretical streams:

1. **Kiyotaki-Moore collateral amplification** — LTV-mediated feedback loop
2. **Minsky financial instability** — hedge-speculative-Ponzi transition in mortgage quality
3. **Mian-Sufi credit supply channel** — bank lending standards drive housing demand
4. **Geanakoplos leverage cycle** — LTV regulation dominates interest rate policy
5. **Brunnermeier-Pedersen liquidity spirals** — margin tightening amplifies downturns

These five mechanisms create the credit-property feedback loop:

```
Bank credit supply (LTV relaxation)
    -> Increased mortgage origination
    -> Higher housing demand
    -> House price appreciation
    -> Increased collateral values (Kiyotaki-Moore)
    -> Further LTV relaxation (Geanakoplos leverage cycle)
    -> Minsky shift from hedge to speculative/Ponzi finance
    -> [TRIGGER: credit-to-GDP gap exceeds threshold]
    -> LTV tightening (endogenous or macroprudential)
    -> Credit contraction
    -> Price decline
    -> Negative equity -> Default cascade
    -> Bank capital depletion -> Further credit contraction (financial accelerator)
    -> [CRISIS]
```

### 6.2 Proposed Balance Sheet

```
RealEstateAgent (aggregate representative — or N heterogeneous households)

ASSETS:
    property_value::Float64          # marked to market each quarter
    deposits::Float64                # household liquid savings
    other_financial_assets::Float64  # bonds, equities (already in Household)

LIABILITIES:
    mortgage_outstanding::Float64    # bank loan, amortizing
    mortgage_rate::Float64           # fixed or variable (policy parameter)

NET WORTH:
    housing_equity = property_value - mortgage_outstanding

KEY RATIOS:
    ltv = mortgage_outstanding / property_value
    dti = (mortgage_payment * 4) / annual_income  # annualized
    dscr = disposable_income / mortgage_payment

BEHAVIORAL PARAMETERS:
    base_ltv::Float64                # regulatory LTV cap (e.g., 0.80)
    ltv_cyclicality::Float64         # procyclical LTV drift
    extrapolation_weight::Float64    # Case-Shiller expectations (e.g., 0.5)
    mpc_housing::Float64             # Mian-Sufi wealth effect (0.20-0.25)
    price_momentum::Float64          # weight on recent price changes
    supply_elasticity::Float64       # construction response to prices
```

### 6.3 SFC Integration

The RealEstateAgent introduces a 6th SFC identity pair:

| # | Asset Holder | = | Liability Issuer |
|---|-------------|---|-----------------|
| 1 | sum(bank.deposits) | = | h.deposits + f.deposits + g.deposits |
| 2 | sum(bank.corporate_loans) | = | f.bank_loans |
| 3 | g.bonds | = | sum(all sovereign holders) |
| 4 | sum(bank.reserves) | = | cb.reserves_issued |
| 5 | cb.advances | = | sum(bank.cb_borrowing) |
| **6** | **sum(bank.mortgage_loans)** | **=** | **re.mortgage_outstanding** |

Mortgage origination via ledger:
```julia
function create_mortgage!(ledger, bank, household, amount, step)
    # Bank: +mortgage_loan (asset), +deposit (liability)
    # Household: +deposits (asset), +mortgage (liability)
    # Endogenous money creation — identical to Pillar 1 mechanism
end
```

### 6.4 Simulation Step Integration

The RealEstateAgent steps should be inserted into the existing 20-step quarterly loop:

```
Step 7.5: Housing market expectations update
    - Update expected appreciation from recent price history
    - Classify mortgage quality (Minsky taxonomy)

Step 7.6: Mortgage origination
    - New mortgage demand = f(income, expected appreciation, current LTV)
    - Constrained by: min(LTV cap, DTI cap, bank max_new_lending)
    - Execute via create_mortgage!() through ledger

Step 7.7: House price update
    - price_change = f(mortgage_flow, momentum, supply_response)
    - Mark all property to market
    - Update LTV ratios

Step 7.8: Default and loss recognition
    - Default trigger: LTV > 1.0 AND income_shock (negative equity + payment stress)
    - Loss given default: (1 - recovery_rate) * mortgage_outstanding
    - Bank capital hit: reduce bank equity by loss
    - SFC: write off loan asset and mortgage liability simultaneously
```

### 6.5 Crisis Dynamics (CD-6: Minsky Cycle Validation)

The simulation should reproduce the following sequence:

| Quarter | Phase | Observable |
|---------|-------|------------|
| Q1-Q12 | Hedge finance | LTV ~80%, appreciation ~3%, credit gap <2pp |
| Q13-Q24 | Transition | LTV drifting to 85-90%, appreciation >8% |
| Q25-Q32 | Speculative finance | LTV ~90-95%, appreciation >12%, credit gap >8pp |
| Q33-Q36 | Peak/Ponzi | LTV ~95%+, appreciation decelerating, credit gap >10pp |
| Q37 | Minsky moment | Trigger: any of (rate shock, income shock, LTV tightening) |
| Q38-Q48 | Crisis | Prices fall 25-35%, defaults spike, bank capital depleted |
| Q49-Q60 | Recovery | Slow — credit contraction persists, LTV reset to ~80% |

### 6.6 Counterfactual Experiments

Three macroprudential policy experiments, extending the Sprint 22 Monte Carlo framework:

1. **Laissez-faire:** No LTV cap, LTV drifts procyclically to 95%+. Expected: severe
   crisis, 30%+ price decline.

2. **Fixed LTV = 80%:** Hard cap throughout cycle. Expected: dampened boom, mild
   correction, no crisis.

3. **Countercyclical LTV:** LTV tightens from 90% to 75% as credit-to-GDP gap rises
   above 2pp; loosens when gap falls below 0. Expected: intermediate outcome, crisis
   prevented but growth constrained.

These experiments directly test the Geanakoplos (2010) hypothesis that leverage
regulation dominates interest rate policy.

---

## 7. Key Parameters for Calibration

| Parameter | Value | Source |
|-----------|-------|--------|
| Base LTV cap | 0.80 | BCBS standard, US conventional |
| Peak LTV (pre-crisis) | 0.95 | Duca et al. (2010), FHA max |
| Post-crisis LTV | 0.80 | Dodd-Frank QM rules |
| DTI limit | 0.43 | CFPB Qualified Mortgage threshold |
| MPC from housing wealth | 0.20-0.25 | Mian & Sufi (2014) |
| Extrapolation weight | 0.50-0.80 | Case & Shiller (2003) survey data |
| Mortgage share of bank credit | 0.60 | Jordà et al. (2016) |
| Mortgage RW (LTV 60-80%) | 0.30 | BCBS d424 SA |
| Mortgage RW (LTV 80-90%) | 0.40 | BCBS d424 SA |
| Mortgage RW (LTV 90-100%) | 0.50 | BCBS d424 SA |
| Credit-to-GDP gap threshold | 2pp | BCBS CCyB guidance |
| Credit-to-GDP gap crisis zone | 10pp | Drehmann & Juselius (2014) |
| HP filter lambda | 400,000 | BIS methodology |
| House price peak-to-trough | -34% | Case-Shiller 20-city composite |
| Recovery time (trough) | ~24 quarters | Case-Shiller (2006-2012) |
| Default recovery rate | 0.50-0.65 | FDIC loss-sharing data |

---

## 8. References (Complete)

### Theoretical Foundations
- Bernanke, B.S., Gertler, M., and Gilchrist, S. (1999). 'The Financial Accelerator in a Quantitative Business Cycle Framework', in *Handbook of Macroeconomics*, Vol. 1C, pp. 1341-1393.
- Brunnermeier, M.K. and Pedersen, L.H. (2009). 'Market Liquidity and Funding Liquidity', *Review of Financial Studies*, 22(6), pp. 2201-2238.
- Case, K.E. and Shiller, R.J. (2003). 'Is There a Bubble in the Housing Market?', *Brookings Papers on Economic Activity*, 2003(2), pp. 299-342.
- Geanakoplos, J. (2010). 'The Leverage Cycle', *NBER Macroeconomics Annual 2009*, 24, pp. 1-66.
- Iacoviello, M. (2005). 'House Prices, Borrowing Constraints, and Monetary Policy in the Business Cycle', *American Economic Review*, 95(3), pp. 739-764.
- Kiyotaki, N. and Moore, J. (1997). 'Credit Cycles', *Journal of Political Economy*, 105(2), pp. 211-248.
- Minsky, H.P. (1986). *Stabilizing an Unstable Economy*. New Haven: Yale University Press.

### Empirical Evidence
- Drehmann, M. and Juselius, M. (2014). 'Evaluating Early Warning Indicators of Banking Crises: Satisfying Policy Requirements', *International Journal of Forecasting*, 30(3), pp. 759-780.
- Drehmann, M., Borio, C., and Tsatsaronis, K. (2011). 'Anchoring Countercyclical Capital Buffers: The Role of Credit Aggregates', BIS Working Papers No. 355.
- Jordà, O., Schularick, M., and Taylor, A.M. (2015). 'Leveraged Bubbles', *Journal of Monetary Economics*, 76(S), pp. S1-S20.
- Jordà, O., Schularick, M., and Taylor, A.M. (2016). 'The Great Mortgaging: Housing Finance, Crises and Business Cycles', *Economic Policy*, 31(85), pp. 107-152.
- Mian, A. and Sufi, A. (2009). 'The Consequences of Mortgage Credit Expansion: Evidence from the U.S. Mortgage Default Crisis', *Quarterly Journal of Economics*, 124(4), pp. 1449-1496.
- Mian, A. and Sufi, A. (2014). *House of Debt*. Chicago: University of Chicago Press.

### Agent-Based Housing Models
- Baptista, R., Farmer, J.D., Hinterschweiger, M., Low, K., Tang, D., and Uluc, A. (2016). 'Macroprudential Policy in an Agent-Based Model of the UK Housing Market', Bank of England Staff Working Paper No. 619.
- Caiani, A., Godin, A., Caverzasi, E., Gallegati, M., Kinsella, S., and Stiglitz, J.E. (2016). 'Agent Based-Stock Flow Consistent Macroeconomics: Towards a Benchmark Model', *Journal of Economic Dynamics and Control*, 69, pp. 375-408.
- Erlingsson, E.J., Teglio, A., Cincotti, S., Stefansson, H., Raberto, M., and Gallegati, M. (2014). 'Housing Market Bubbles and Business Cycles in an Agent-Based Credit Economy', *Economics*, 8(2014-8).
- Geanakoplos, J., Axtell, R., Farmer, J.D., Howitt, P., Conlee, B., Goldstein, J., Hendrey, M., Palmer, N.M., and Yang, C.-Y. (2012). 'Getting at Systemic Risk via an Agent-Based Model of the Housing Market', *American Economic Review (P&P)*, 102(3), pp. 53-58.
- Nikolaidi, M. and Stockhammer, E. (2017). 'Minsky Models: A Structured Survey', *Journal of Economic Surveys*, 31(5), pp. 1304-1331.
- Poledna, S., Miess, M.G., and Hommes, C. (2023). 'Economic Forecasting with an Agent-Based Model', *European Economic Review*, 151, 104306.

### Macroprudential Policy
- BCBS (2010). 'Basel III: A Global Regulatory Framework for More Resilient Banks and Banking Systems', Basel Committee on Banking Supervision.
- BCBS (2010). 'Guidance for National Authorities Operating the Countercyclical Capital Buffer', Basel Committee on Banking Supervision.
- Cerutti, E., Claessens, S., and Laeven, L. (2017). 'The Use and Effectiveness of Macroprudential Policies: New Evidence', *Journal of Financial Stability*, 28, pp. 203-224.
- Claessens, S., Ghosh, S.R., and Mihet, R. (2013). 'Macro-Prudential Policies to Mitigate Financial System Vulnerabilities', *Journal of International Money and Finance*, 39, pp. 153-185.

### SFC and Post-Keynesian Foundations
- Godley, W. and Lavoie, M. (2007). *Monetary Economics: An Integrated Approach to Credit, Money, Income, Production and Wealth*. Basingstoke: Palgrave Macmillan.
- Nikiforos, M. and Zezza, G. (2017). 'Stock-Flow Consistent Macroeconomic Models: A Survey', *Journal of Economic Surveys*, 31(5), pp. 1204-1239.

### Empirical Data Sources
- BIS (2026). 'Credit-to-GDP Gaps', BIS Data Portal (data.bis.org/topics/CREDIT_GAPS).
- FRED (2026). 'S&P CoreLogic Case-Shiller U.S. National Home Price Index', Federal Reserve Bank of St. Louis (CSUSHPINSA).
- Inside Mortgage Finance (2009). Historical Mortgage Origination Estimates.
- Mortgage Bankers Association (2009). Annual Mortgage Data Reports.

---

## 9. Gap Analysis: What GUHMM Adds to the Literature

No existing model integrates all of the following:

| Feature | Geanakoplos+ (2012) | Baptista+ (2016) | EURACE | Caiani+ (2016) | Poledna+ (2023) | **GUHMM** |
|---------|---------------------|-------------------|--------|----------------|-----------------|-----------|
| Housing market | Yes | Yes | Yes | No | Partial | **Yes** |
| SFC accounting | No | No | Partial | Yes | No | **Yes** |
| Heterogeneous banks | No | No | Yes | Yes | Yes | **Yes (29 G-SIBs)** |
| Dealer oligopoly | No | No | No | No | No | **Yes (8 PDs)** |
| NBFI sector | No | No | No | No | No | **Yes (HF+MMF)** |
| Sovereign bond market | No | No | No | Partial | Yes | **Yes** |
| Macroprudential tools | LTV only | LTV+LTI | LTV | No | Partial | **LTV+DTI+CCyB+RW** |
| Minsky classification | Implicit | No | No | No | No | **Explicit** |
| Credit-to-GDP gap | No | No | No | No | Yes | **Yes (BIS method)** |
| Multi-country | No | No | No | No | Yes | **Yes (7+ countries)** |
| Derivatives feedback | No | No | No | No | No | **Yes (Pillar 5)** |

GUHMM's unique contribution: the credit-property feedback loop operating through
individually modelled G-SIBs, connected to the OTC derivatives market (Pillar 5),
sovereign bond privilege stack (Pillar 2), and NBFI dash-for-cash dynamics (Sprint 25).
This enables modelling of the full 2007-2009 crisis transmission chain: subprime
mortgage losses -> bank capital depletion -> credit contraction -> sovereign demand
shift -> dealer inventory stress -> derivative repricing -> NBFI contagion.
