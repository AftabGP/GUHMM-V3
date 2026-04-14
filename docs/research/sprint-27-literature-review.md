# Sprint 27 Literature Review: FX Market and Energy Dynamics in an AB-SFC Framework

**Principal Investigator:** Muhammad Aftab Ali, BSc, MSc (Economics)
**Target Journal:** Peer-reviewed heterodox economics journal
**Date:** 2026-04-02
**Purpose:** Academic literature review for implementing FX market dynamics (exchange rate
determination, cross-currency basis, swap line stabilization) and energy price dynamics
(oil price mean-reversion, trade balance channel) in the GUHMM V2 agent-based stock-flow
consistent macroeconomic model, targeting reproduction of the 2022 EUR/USD depreciation
episode driven by the energy shock (CD-5 partial validation).

---

## 1. Introduction and Scope

### 1.1 Why FX and Energy for an AB-SFC Model

The GUHMM V2 model is constructed around six institutional pillars whose self-reinforcing
interactions produce structurally determined macroeconomic outcomes. Pillar 4 — the C6
swap line hierarchy — is fundamentally a foreign exchange phenomenon: the permanent,
unlimited swap line network established in October 2013 between the Federal Reserve, ECB,
Bank of England, Bank of Japan, Bank of Canada, and Swiss National Bank represents the
institutional basis for the international monetary hierarchy that separates C6 borrowers
from emerging market (EM) borrowers. The hierarchy tax (M3) — measured in basis points —
is at bottom an exchange rate phenomenon: EM sovereigns must borrow in foreign currency
or pay a risk premium that reflects their exclusion from the swap line network.

Without an endogenous FX block, Pillar 4 operates as a structural input rather than an
emergent output. The swap line channel cannot compress the cross-currency basis in
simulation if there is no cross-currency basis to compress. Sprint 27 addresses this gap
by embedding a single-country FX rate in the simulation loop, governed by three competing
forces identified in the empirical literature: overshooting adjustment dynamics
(Dornbusch, 1976), purchasing power parity (PPP) mean-reversion (Rogoff, 1996), and
speculative capital flows driven by interest rate differentials with a sign reversal (the
Fama puzzle; Fama, 1984; Engel, 2016).

Energy pricing is inseparable from open economy dynamics in any model covering the
post-2021 period. The 2022 EUR/USD depreciation — from 1.14 in January to a trough of
0.96 in September, a 15 percent decline — was driven primarily by the energy terms-of-
trade shock following Russia's invasion of Ukraine, not by interest rate differentials
alone (Benigno et al., 2022). The European Union's structural position as an energy
importer (net energy imports approximately 5 percent of GDP pre-2022, rising to 8 percent
at the 2022 peak) creates a direct trade balance channel from commodity prices to the
exchange rate. Hamilton's (2009) finding that oil price shocks have preceded three-
quarters of all postwar US recessions is the empirical anchor for the energy block;
Kilian's (2009) decomposition of supply versus demand shocks provides the identification
strategy needed to distinguish commodity-driven crises from demand-driven ones.

### 1.2 Relationship to Existing GUHMM Infrastructure

Sprint 27 extends infrastructure that already exists. The `RestOfWorldMod` agent contains
a `capital_flow()` function that responds to interest rate differentials; the
`MultiCountryMod` computes a hierarchy tax each quarter; the `LedgerMod` enforces SFC
consistency for all stock transfers. Sprint 27 activates the FX dimension of these
existing mechanisms by introducing: (a) a floating exchange rate variable governed by the
three-force dynamics described above; (b) a cross-currency basis term that varies with
C6 membership and swap line availability; and (c) an oil price variable that feeds into
the trade balance, which in turn feeds into the exchange rate via the absorption approach
(Obstfeld and Rogoff, 1996).

The 2022 EUR episode serves as an in-sample validation target: a model calibrated to
pre-2022 parameters should generate approximately 12-18 percent EUR/USD depreciation
when the energy shock (Brent crude rising from $78/bbl in December 2021 to $128/bbl
in June 2022) is applied exogenously.

---

## 2. Exchange Rate Theory

### 2.1 Dornbusch (1976) — Overshooting Model

**Citation:** Dornbusch, R. (1976). 'Expectations and Exchange Rate Dynamics', *Journal
of Political Economy*, 84(6), pp. 1161-1176.

**Key finding:** In a model with sticky goods prices and flexible asset prices, a monetary
expansion causes the exchange rate to *overshoot* its new long-run equilibrium in the
short run. The exchange rate must depreciate more than proportionately to the money
supply shock on impact, then appreciate gradually back to purchasing power parity. This
overshooting is not irrational — it is the equilibrating mechanism required for
uncovered interest parity (UIP) to hold continuously when prices adjust slowly.

**Core dynamics:** Let `s` denote the log spot exchange rate (units of domestic per
foreign), `p` the log price level, and an overbar the long-run (flex-price) equilibrium.
The price adjustment equation is:

```
dp/dt = pi * (y_d - y_bar)
```

where `pi` is the speed of price adjustment and `y_d` is aggregate demand. In the long
run, the exchange rate satisfies PPP: `s_bar = p - p_star + constant`. In the short run,
UIP requires:

```
ds/dt = i - i_star
```

where `i` and `i_star` are domestic and foreign nominal interest rates. The key result is
the overshooting coefficient: if money supply increases by 1 percent and prices are
sticky, the exchange rate depreciates by more than 1 percent on impact. The excess
depreciation is:

```
(s_0 - s_bar) = -(1 / theta) * (m - p - (m_bar - p_bar))
```

where `theta` is the interest rate semi-elasticity of money demand. With `theta = 0.5`,
a 1 percent monetary expansion causes an immediate 2 percent depreciation followed by
gradual appreciation.

**Relevance to GUHMM Sprint 27:** Dornbusch overshooting provides the short-run dynamics
for the exchange rate equation. When the Central Bank changes the policy rate, the
exchange rate response should overshoot the PPP-implied long-run level before converging.
In the AB-SFC simulation, this is implemented as a partial-adjustment rule where the
exchange rate moves toward its equilibrium with speed `lambda_s`, but the initial
deviation from equilibrium exceeds the PPP-implied change.

**Design implication:** The exchange rate update rule in each simulation step should take
the form:

```julia
ds = lambda_s * (s_eq - s) + fama_beta * (i_dom - i_for) + noise
```

where `lambda_s` governs the speed of mean-reversion toward PPP, `fama_beta` captures
the directional effect of interest rate differentials (calibrated to a negative value per
Fama 1984), and noise is drawn from an empirically calibrated distribution.

---

### 2.2 Fama (1984) — The Forward Premium Puzzle

**Citation:** Fama, E.F. (1984). 'Forward and Spot Exchange Rates', *Journal of Financial
Economics*, 14(3), pp. 319-338.

**Key finding:** The regression of spot exchange rate changes on the forward premium (or
equivalently, on the interest rate differential under CIP) produces a coefficient
systematically below unity — and typically negative. The standard UIP regression:

```
Delta_s_{t+1} = alpha + beta * (i_t - i_star_t) + epsilon_{t+1}
```

should yield `beta = 1` under rational expectations UIP. Fama (1984) reports `beta`
estimates in the range -0.88 to -0.51 across USD/major-currency pairs using 1973-1982
data. The negative coefficient means that high interest rate currencies *appreciate*
rather than depreciate, the opposite of what UIP predicts.

**Fama's decomposition:** The forward rate `F_t` can be written as:

```
F_t = E_t[S_{t+1}] + RP_t
```

where `RP_t` is a time-varying risk premium. The puzzle arises because the risk premium
is negatively correlated with the expected rate of depreciation — when investors require
a high premium to hold a currency, that currency tends to appreciate, not depreciate.
Fama showed that for both conditions (`cov(RP, Delta_s) < 0` and `var(RP) > var(E[Delta_s])`)
to hold simultaneously, the risk premium must be the dominant source of variation in
forward rates.

**Engel (2016) confirmation:** Engel's survey of forty years of evidence confirms the
Fama puzzle is robust across samples, currencies, and estimation methods. The mean `beta`
estimate across G10 pairs in post-1985 data is approximately -0.5 to -1.0. The puzzle
is stronger for longer-maturity forwards and weaker (but still below unity) at horizons
of two years or more (Chinn and Meredith, 2004, find `beta` approaching unity only at
5-10 year horizons).

**Citation for survey:** Engel, C. (2016). 'Exchange Rates, Interest Rates, and the Risk
Premium', *American Economic Review*, 106(2), pp. 436-474.

**Relevance to GUHMM Sprint 27:** The Fama puzzle is the most important empirical
constraint on the exchange rate block. A model that implements standard UIP (`beta = 1`)
will systematically misprice the carry trade and generate exchange rate dynamics
inconsistent with forty years of data. GUHMM must implement `beta < 0` in the capital
flow equation: a rise in the domestic interest rate should, on net, predict appreciation
(consistent with carry trade profitability) rather than the UIP-implied depreciation.

**Design implication:** Set `fama_beta = -0.5` as the baseline, calibrated to the midpoint
of Engel's (2016) survey range. This sign reversal captures the carry trade dynamic
without requiring explicit modeling of the risk premium term structure.

**Parameter:** `fama_beta::Float64 = -0.5` in the `FXMarketConfig` struct.

---

### 2.3 Rogoff (1996) — The PPP Puzzle

**Citation:** Rogoff, K. (1996). 'The Purchasing Power Parity Puzzle', *Journal of
Economic Literature*, 34(2), pp. 647-668.

**Key finding:** Real exchange rates exhibit mean-reversion toward PPP, but the speed of
reversion is extremely slow. Using a dataset spanning 150 years and 14 OECD countries,
Rogoff estimates the half-life of PPP deviations at 3-5 years. This creates the "PPP
puzzle": the half-life is too long to be explained by monetary shocks (which dissipate
quickly) but too short to be explained by persistent real shocks (which would imply no
mean-reversion at all).

**The half-life calculation:** If the real exchange rate `q_t = s_t - (p_t - p_star_t)`
follows an AR(1) process:

```
q_{t+1} = rho * q_t + epsilon_{t+1}
```

the half-life is `h = ln(0.5) / ln(rho)`. Rogoff's finding of a 3-5 year half-life
implies `rho` in the range 0.94-0.97 at annual frequency, or approximately 0.985-0.992
at quarterly frequency. Converting to a mean-reversion speed for a continuous-time
analogue: with a quarterly step and half-life of 4 years (16 quarters), the
mean-reversion parameter is:

```
gamma = 1 - 0.5^(1/16) ≈ 0.042
```

**Rogoff's resolution attempt:** The puzzle cannot be resolved by appealing to price
rigidities (Dornbusch overshooting) because those effects dissipate in 1-2 years, not
3-5. Rogoff argues that the slow reversion reflects the large weight of non-traded goods
in CPI baskets — traded goods converge quickly, but non-traded goods have persistent
price differentials driven by real productivity differences (the Balassa-Samuelson
effect).

**Relevance to GUHMM Sprint 27:** Rogoff (1996) provides the empirical basis for the PPP
mean-reversion parameter `gamma`. At quarterly frequency, `gamma ≈ 0.04` ensures the
simulated real exchange rate has a half-life of approximately 16 quarters (4 years),
consistent with the cross-country average. This prevents the model from generating either
random-walk exchange rate dynamics (no anchor) or excessively fast mean-reversion
(inconsistent with data).

**Parameter:** `ppp_gamma::Float64 = 0.04` in `FXMarketConfig`, representing the fraction
of the PPP gap that closes each quarter.

---

### 2.4 Meese and Rogoff (1983) — Random Walk Benchmark

**Citation:** Meese, R.A. and Rogoff, K. (1983). 'Empirical Exchange Rate Models of the
Seventies: Do They Fit Out of Sample?', *Journal of International Economics*, 14(1-2),
pp. 3-24.

**Key finding:** At short horizons (1-12 months), no structural exchange rate model
— including the monetary model, the Dornbusch overshooting model, or portfolio balance
models — systematically outperforms a driftless random walk in out-of-sample forecasting.
Using actual realized values of the explanatory variables (not forecasts), Meese and
Rogoff document that the RMSE of structural models exceeds that of the random walk for
most currencies and horizons tested.

**Implications for model design:** The Meese-Rogoff finding does not invalidate structural
models — it establishes that short-run exchange rate dynamics are dominated by news
(unanticipated shocks) rather than predictable fundamentals. Structural forces (PPP,
interest rate differentials) operate at medium-to-long horizons but are swamped by noise
at quarterly frequency.

**Relevance to GUHMM Sprint 27:** GUHMM should not aim to forecast exchange rates
precisely at quarterly frequency. The appropriate standard is: (a) correct medium-run
dynamics (PPP mean-reversion over 4 years), (b) correct signed response to persistent
shocks (energy price shock producing sustained depreciation), and (c) realistic short-run
volatility calibrated to empirical data. The random walk benchmark is irrelevant as a
performance criterion for a structural AB-SFC model — its policy implications, not its
forecasting performance, are what matter.

---

### 2.5 Harvey (2009) — Post-Keynesian Exchange Rate Theory

**Citation:** Harvey, J.T. (2009). *Currencies, Capital Flows and Crises: A Post Keynesian
Analysis of Exchange Rate Determination*. Routledge, London.

**Key argument:** Mainstream exchange rate models (UIP, PPP, monetary model, portfolio
balance) all fail empirically because they rest on an untenable epistemological foundation:
the assumption that markets process information efficiently and that expectations are
rational in the sense of being model-consistent. In reality, exchange rate determination
is driven by speculation under fundamental uncertainty. Traders form expectations not
from solving structural models but from conventions, chartist rules, and herding behavior.
The result is systematic overshooting beyond what Dornbusch (1976) predicts, trend-
following dynamics, and periodic disorderly market episodes.

**Harvey's taxonomy of exchange rate drivers:**
1. **Current account fundamentals** — trade balance, relative price levels (PPP)
2. **Portfolio capital flows** — interest rate differentials, risk premia, carry trade
3. **Speculative flows** — momentum, chartism, herding, self-fulfilling dynamics
4. **Institutional intervention** — central bank intervention, capital controls

Harvey argues that speculative flows dominate in the short run, portfolio flows at medium
horizons, and only at long horizons (5+ years) do current account fundamentals reassert.
This ordering is consistent with Meese-Rogoff short-run unpredictability and Rogoff's
medium-run PPP reversion.

**Relevance to GUHMM Sprint 27:** Harvey's framework justifies the heterodox design choice
of implementing `fama_beta < 0` in the exchange rate equation. The carry trade (borrow
in low-rate currency, invest in high-rate currency) is a speculative flow that violates
UIP — and it is profitable precisely because exchange rates do not adjust to eliminate
the differential. In an AB-SFC model, convention-based expectations and trend-following
behavior produce the Fama puzzle endogenously without requiring an explicit risk premium
term.

---

### 2.6 Herr (1997) and International Currency Hierarchy

**Citation:** Herr, H. (1997). 'The International Monetary System and Financing of
Current Account Deficits', in Arestis, P. and Sawyer, M. (eds.), *The Relevance of
Keynesian Economic Policies Today*. Macmillan, London.

**Key argument:** The international monetary system is hierarchical, not flat. Currencies
are divided into: (a) *key currencies* (USD, EUR) that serve as international invoicing,
reserve, and settlement currencies; (b) *negotiation currencies* (GBP, JPY, CHF, CAD)
that are accepted internationally but do not issue the global reserve asset; and
(c) *passive currencies* (most EM currencies) that must hold key currencies as reserves
and cannot borrow internationally in their own currency. The currency hierarchy is not
an equilibrium outcome of comparative advantage — it is a historically contingent
institutional arrangement maintained by political power and network effects.

**Relevance to GUHMM Sprint 27:** Herr's hierarchy maps directly onto the C6 swap line
architecture and the XCCY basis differential. The C6 currencies are all key or
negotiation currencies; their cross-currency bases are compressed by swap line access.
Passive currencies (the EM representative agent in GUHMM) bear the hierarchy tax as
a structural risk premium. The FX block should encode this asymmetry explicitly: C6
bilateral exchange rates benefit from lower volatility and narrower XCCY bases, while
the EM exchange rate is subject to larger and more volatile risk premia.

---

### 2.7 Lavoie (2014) — Post-Keynesian Open Economy SFC

**Citation:** Lavoie, M. (2014). *Post-Keynesian Economics: New Foundations*. Edward Elgar,
Cheltenham, Chapter 7.

**Key contribution:** Lavoie provides the most systematic treatment of exchange rate
determination within a post-Keynesian SFC framework. The exchange rate is not determined
by a market-clearing condition in the portfolio balance sense; instead, it is an
administered price in managed float regimes or a residual of net capital flows in
floating regimes. In Godley and Lavoie (2007) Ch. 12, the exchange rate adjusts to
clear the balance of payments identity:

```
Current Account + Capital Account + Reserve Changes = 0
```

The crucial SFC constraint is that a current account deficit is identically a net capital
inflow — countries that run persistent deficits must attract foreign capital or run down
reserves. This provides the exchange rate anchor: if a current account deficit is not
financed by voluntary capital inflows, the exchange rate must depreciate until the deficit
is closed (the Marshall-Lerner adjustment mechanism).

**Relevance to GUHMM Sprint 27:** Lavoie (2014) grounds the exchange rate in the SFC
accounting framework — the balance of payments identity must hold at every simulation
step. The trade balance and capital flow channels must be reconciled through the exchange
rate and reserves, maintaining the SFC requirement that every financial asset is someone's
liability.

---

## 3. Cross-Currency Basis and Swap Line Architecture

### 3.1 Du, Tepper and Verdelhan (2018) — CIP Deviations

**Citation:** Du, W., Tepper, A. and Verdelhan, A. (2018). 'Deviations from Covered
Interest Rate Parity', *Journal of Finance*, 73(3), pp. 915-957.

**Key finding:** Covered interest rate parity (CIP) — one of the most robust arbitrage
conditions in international finance — broke down persistently after the 2008 financial
crisis and has not been restored. CIP states that the cross-currency basis should be zero:

```
x_{t,n} = i_{t,n} - i_star_{t,n} - (f_{t,n} - s_t) / n = 0
```

where `i` and `i_star` are n-period rates in domestic and foreign currency, `f_{t,n}` is
the n-period forward rate, and `s_t` is the spot rate. Du et al. (2018) document that
the basis is persistently negative for non-dollar currencies (meaning dollar funding via
FX swaps is expensive relative to direct dollar borrowing). The mean basis across G10
pairs is approximately -10 basis points in normal conditions, widening to -50 basis
points or more in stress periods (March 2020, September 2008).

**The dollar shortage interpretation:** The negative cross-currency basis reflects a
structural excess demand for dollar funding outside the United States. Non-US banks need
dollars for their dollar-denominated assets but cannot fund them efficiently through
domestic deposit bases. The basis measures the dollar premium above what CIP implies —
a *dollar shortage* premium.

**Post-crisis persistence:** Pre-2008, CIP deviations were essentially zero and arbitrageurs
would eliminate any deviation within hours. Post-2008, the basis persists because the
arbitrage requires balance sheet capacity (long USD assets, short USD via FX swap),
which is now constrained by leverage ratio regulation. Du et al. calculate the
Sharpe ratio of the CIP arbitrage at approximately 0.8 post-2015 — significant by any
standard, yet the trade remains open because no agent has sufficient unconstrained
balance sheet to close it.

**EM differentiation:** Du et al. also document that EM currency bases are substantially
wider: -30 to -80 basis points in normal conditions. This EM premium is the quantitative
expression of Herr's (1997) currency hierarchy in the CIP framework.

**Relevance to GUHMM Sprint 27:** Du et al. (2018) provide the empirical calibration
targets for the XCCY basis parameters. The model should produce:
- C6 basis: -5 to -20 bps in normal conditions
- EM basis: -30 to -80 bps in normal conditions
- Stress widening: 3-5x normal basis during dash-for-cash episodes

**Parameters:** `xccy_basis_c6::Float64 = -0.001` (normal conditions, -10 bps) and
`xccy_basis_em::Float64 = -0.005` (-50 bps) in the `FXMarketConfig` struct.

---

### 3.2 Bahaj and Reis (2022) — Swap Lines as Dollar Lender of Last Resort

**Citation:** Bahaj, S. and Reis, R. (2022). 'Central Bank Swap Lines: Evidence on the
Effects of the Lender of Last Resort', *Review of Economic Studies*, 89(4), pp. 1654-1693.

**Key finding:** Using the 2013 establishment of permanent, unlimited swap lines between
the C6 central banks as a natural experiment, Bahaj and Reis (2022) estimate that swap
line activation compresses the cross-currency basis by approximately 50 percent for
eligible currencies. The mechanism is not that swap lines are heavily drawn upon —
it is that their existence eliminates the tail risk of a dollar funding crisis, reducing
the dollar premium permanently.

**Identification strategy:** Bahaj and Reis exploit the timing and eligibility criteria
of the permanent swap lines. Currencies covered by permanent unlimited lines (C6) saw
persistent basis compression relative to currencies covered only by temporary or limited
lines. The effect is largest during stress: during the March 2020 dash-for-cash, the
C6 basis widened from -10 to -30 bps before swap line activation, then compressed back
to -15 bps within two weeks of activation.

**Stabilization mechanism:** The swap line allows non-US central banks to provide dollar
liquidity to their domestic banking systems without depleting FX reserves. A European
bank that needs dollars does not need to sell EUR assets (which would depreciate the EUR);
its central bank can borrow dollars from the Fed and repo them out domestically. This
severs the tight link between dollar demand and EUR depreciation.

**Relevance to GUHMM Sprint 27:** Bahaj and Reis (2022) provide the institutional
mechanism for implementing the swap line stabilization effect in GUHMM. When
`sim.country.can_activate_swap_line == true`, the XCCY basis should narrow by 50 percent
of the stress-period widening. This is the quantitative expression of Pillar 4 (C6 swap
line hierarchy) at the FX level.

**Design implication:** In `step!()`, the XCCY basis update should branch on swap line
eligibility:

```julia
if can_activate_swap_line(country)
    xccy_basis = xccy_basis_normal * (1.0 + 0.5 * stress_factor)
else
    xccy_basis = xccy_basis_normal * (1.0 + stress_factor)
end
```

where `stress_factor >= 0` captures the widening during stress episodes.

---

### 3.3 Rey (2015) — Global Financial Cycle and the Monetary Trilemma

**Citation:** Rey, H. (2015). 'Dilemma not Trilemma: The Global Financial Cycle and
Monetary Policy Independence', *NBER Working Paper* No. 21162.

**Key finding:** There is a global financial cycle in capital flows, asset prices, and
credit growth, closely correlated with the VIX (the US equity implied volatility index).
This cycle is largely driven by US monetary policy. Rey argues that the traditional
Mundell-Fleming monetary trilemma (choose two of: fixed exchange rate, capital mobility,
independent monetary policy) has become a *dilemma*: with free capital mobility and
integrated financial markets, monetary policy autonomy is constrained regardless of the
exchange rate regime. Countries cannot insulate themselves from the global financial
cycle by floating their exchange rate.

**Mechanism:** When the VIX spikes (risk-off episode), global investors reduce leverage
simultaneously, pulling capital out of risky (EM) assets and into safe assets (US
Treasuries). This creates a simultaneous EM capital outflow, EM currency depreciation,
and EM credit tightening — all correlated with the US monetary stance, regardless of
whether the EM country has a fixed or floating exchange rate.

**Relevance to GUHMM Sprint 27:** Rey (2015) justifies the design choice to have a single
global risk-off factor that simultaneously widens EM XCCY bases, increases the hierarchy
tax, and triggers capital flow reversals. In the simulation, when `stress_factor` is
elevated (driven by the HedgeFund dash-for-cash mechanism from Sprint 25), the EM
exchange rate should depreciate and the XCCY basis should widen simultaneously.

---

### 3.4 Avdjiev, Du, Koch and Shin (2019) — Dollar Funding and Global Bank Leverage

**Citation:** Avdjiev, S., Du, W., Koch, C. and Shin, H.S. (2019). 'The Dollar, Bank
Leverage, and Deviations from Covered Interest Parity', *Review of Financial Studies*,
32(3), pp. 1062-1107.

**Key finding:** Dollar appreciation tightens global financial conditions by reducing the
net worth of internationally active banks. Banks that have funded dollar assets with
non-dollar liabilities hedged through FX swaps experience mark-to-market losses when
the dollar strengthens, forcing deleveraging. The cross-currency basis widens when the
dollar appreciates because the supply of dollar intermediation shrinks simultaneously
with demand rising.

**The leverage-basis link:** Avdjiev et al. document a correlation of approximately -0.65
between quarterly dollar appreciation and the change in cross-currency bases. This
correlation is strongest for banks with large dollar balance sheet mismatches — precisely
the G-SIBs that serve as primary dealers in GUHMM.

**Relevance to GUHMM Sprint 27:** The Avdjiev et al. (2019) finding creates a feedback
loop between the FX block and the DealerAgent (Sprint 24): dollar appreciation → wider
XCCY basis → higher dealer funding cost → reduced market-making capacity → wider bond
spreads. This feedback reinforces the transmission of FX shocks into the real economy
through the dealer intermediation channel.

---

### 3.5 Borio, McCauley and McGuire (2017) — Missing Global Dollar Debt

**Citation:** Borio, C., McCauley, R. and McGuire, P. (2017). 'FX Swaps and Forwards:
Missing Global Dollar Debt', *BIS Quarterly Review*, September 2017, pp. 37-54.

**Key finding:** FX swaps and forwards create dollar obligations that are off-balance-sheet
under accounting standards (IFRS and US GAAP). The BIS estimates these off-balance-sheet
dollar obligations at approximately $13 trillion as of 2017, exceeding the on-balance-sheet
stock of dollar bonds held by non-US residents. This "missing" dollar debt is fully
economically equivalent to on-balance-sheet dollar borrowing — it must be rolled over
and creates dollar funding risk — but does not appear in standard debt statistics.

**Policy implication:** The true global dollar funding need is substantially larger than
debt statistics suggest. In a stress episode, FX swap rollovers create demand for dollars
that is concentrated, maturity-sensitive, and invisible to regulators monitoring balance
sheets. The dash-for-cash dynamics of Sprint 25 are amplified by this hidden dollar
debt stock.

**Relevance to GUHMM Sprint 27:** Borio et al. (2017) justify modelling the XCCY basis
as capturing a larger dollar shortage than visible balance sheet data alone would imply.
The hierarchy tax should account for this off-balance-sheet dollar demand when calibrating
EM borrowing costs.

---

## 4. Energy Economics and Trade Balance Dynamics

### 4.1 Hamilton (2009) — Oil Prices and Recessions

**Citation:** Hamilton, J.D. (2009). 'Causes and Consequences of the Oil Shock of
2007-08', *Brookings Papers on Economic Activity*, 40(1), pp. 215-261.

**Key finding:** Oil price shocks are causal, not merely correlated with recessions.
Hamilton documents that 10 of 11 postwar US recessions were preceded by oil price
increases; more precisely, the nonlinear net oil price increase (defined as the current
price relative to the previous 36-month maximum) is the relevant variable — small oil
price increases that merely recover previous declines have limited macroeconomic effect,
while increases that reach new highs have substantial contractionary effects.

**Oil price process:** Hamilton (2009) characterizes crude oil price dynamics as a
mean-reverting process with high volatility:

```
d(ln P_oil) = theta * (mu - ln P_oil) dt + sigma dW
```

where `theta` is the mean-reversion speed, `mu` is the long-run equilibrium log price,
and `sigma` is the volatility parameter. Calibrated to 1974-2008 data, Hamilton finds
quarterly volatility of approximately 10 percent (annualized volatility ~20 percent)
and mean-reversion speed consistent with a half-life of 12-24 months.

**Transmission mechanism:** The primary channel from oil prices to GDP is via consumer
spending: oil price increases reduce real disposable income for oil-importing households
and firms, reducing aggregate demand. A secondary channel runs through investment in
energy-intensive sectors and through uncertainty effects on capital allocation.

**Relevance to GUHMM Sprint 27:** Hamilton (2009) provides the calibration for the oil
price mean-reversion process. Setting `theta_oil = 0.05` (quarterly reversion speed)
and `sigma_oil = 0.10` (quarterly volatility) gives realistic oil price dynamics. The
trade balance channel — oil import bill as a fraction of GDP — provides the link from
energy prices to the exchange rate.

**Parameters:** `theta_oil::Float64 = 0.05`, `sigma_oil::Float64 = 0.10` in the
`EnergyConfig` struct.

---

### 4.2 Kilian (2009) — Demand vs Supply in Oil Price Movements

**Citation:** Kilian, L. (2009). 'Not All Oil Price Shocks Are Alike: Disentangling
Demand and Supply Shocks in the Crude Oil Market', *American Economic Review*, 99(3),
pp. 1053-1069.

**Key finding:** Oil price shocks have heterogeneous macroeconomic effects depending on
their source. Kilian identifies three structural shocks via a SVAR model: (a) oil supply
disruptions (production shortfalls, geopolitical); (b) aggregate demand shocks (global
business cycle affecting all commodity prices); and (c) oil-market-specific demand shocks
(precautionary demand driven by uncertainty about future supply). The macroeconomic
impact differs substantially: supply disruptions cause stagflation, demand shocks cause
oil prices to move with activity, and precautionary demand shocks are the most
contractionary because they occur in the absence of current output growth.

**Identification:** Kilian's key restriction is that oil supply cannot respond to demand
shocks within the same period (geological production constraints), but demand responds
to supply shocks immediately. This gives a recursive structure:

```
[Delta_prod_t]     [a11  0    0  ] [epsilon_supply_t    ]
[Delta_rea_t  ]  = [a21  a22  0  ] [epsilon_agg_demand_t ]
[Delta_rpo_t  ]   [a31  a32  a33] [epsilon_oil_demand_t ]
```

where `rpo` is the real price of oil and `rea` is a measure of global economic activity.

**Relevance to GUHMM Sprint 27:** For the 2022 validation target, the energy shock is
predominantly a supply disruption (Kilian type I) combined with a precautionary demand
shock, not an aggregate demand shock. The 2022 episode is stagflationary — energy prices
rise while output contracts — which is the signature of a supply shock. GUHMM should
model this as an exogenous shift in the oil price mean reversion target (`mu`), not as
an endogenous aggregate demand response.

---

### 4.3 Corden and Neary (1982) — Dutch Disease

**Citation:** Corden, W.M. and Neary, J.P. (1982). 'Booming Sector and De-Industrialisation
in a Small Open Economy', *Economic Journal*, 92(368), pp. 825-848.

**Key finding:** A resource boom in one sector of a small open economy causes real
appreciation and deindustrialization in traded goods sectors. The mechanism operates
through two channels: (a) the *spending effect* — resource revenues increase domestic
spending on non-traded goods, bidding up their prices and the real exchange rate; and
(b) the *resource movement effect* — the boom sector draws labor and capital from
manufacturing, raising costs and reducing competitiveness.

**The Dutch disease reversal for energy importers:** Corden and Neary's analysis is
symmetric: a resource price *increase* benefits energy exporters (Norway, Saudi Arabia)
and harms energy importers (EU, Japan, Korea). For energy importers, the shock operates
in reverse: rising energy prices increase the import bill, worsening the current account,
requiring real depreciation to restore trade balance equilibrium. The 2022 EUR/USD
episode is precisely this mechanism: European energy import costs rose from approximately
5 percent to 8 percent of GDP, requiring real EUR depreciation to compress domestic
demand and restore external balance.

**Relevance to GUHMM Sprint 27:** Corden and Neary (1982) provide the theoretical
foundation for the energy-FX channel. The EU representative country in GUHMM is an
energy importer; its exchange rate should depreciate when oil prices rise, with the
magnitude proportional to the energy import intensity. The trade balance channel
must be included in the exchange rate update rule.

---

### 4.4 Obstfeld and Rogoff (1996) — Marshall-Lerner Condition

**Citation:** Obstfeld, M. and Rogoff, K. (1996). *Foundations of International
Macroeconomics*. MIT Press, Cambridge, MA, Chapter 4.

**Key contribution:** Obstfeld and Rogoff provide the definitive modern treatment of the
Marshall-Lerner condition: a depreciation improves the trade balance if and only if the
sum of export and import price elasticities exceeds unity:

```
phi_x + phi_m > 1
```

In practice, estimated elasticities are low at short horizons (J-curve effect) but
approach the Marshall-Lerner threshold over 1-2 years. Obstfeld and Rogoff calibrate
a composite trade elasticity of approximately `phi ≈ 0.3` for a representative OECD
economy at quarterly frequency, rising to approximately 0.8-1.0 at 2-year horizons.

**The J-curve dynamics:** In the short run, a depreciation increases the domestic-currency
cost of imports while export volumes adjust slowly (contracts, invoicing delays), so
the trade balance initially *worsens* before improving. The J-curve in quarterly data
typically shows the trade balance moving negatively for 2-4 quarters post-depreciation
before turning positive.

**Relevance to GUHMM Sprint 27:** The Marshall-Lerner calibration (`phi = 0.3`) determines
how strongly the trade balance responds to exchange rate movements in the simulation.
At quarterly frequency, the low elasticity is appropriate — trade volumes adjust slowly.
The J-curve effect can be approximated by using a lagged exchange rate in the trade
balance equation.

**Parameter:** `marshall_lerner_phi::Float64 = 0.3` in the `FXMarketConfig` struct.

---

### 4.5 Backus and Crucini (2000) — Oil Prices and Terms of Trade

**Citation:** Backus, D.K. and Crucini, M.J. (2000). 'Oil Prices and the Terms of Trade',
*Journal of International Economics*, 50(1), pp. 185-213.

**Key finding:** Oil price movements are the dominant source of persistent terms-of-trade
fluctuations for oil-importing countries, accounting for approximately 30 percent of
terms-of-trade variance in G7 countries. The effect is persistent — oil price shocks
have a half-life of approximately 12 months in the terms of trade — and asymmetric: oil
price increases deteriorate the terms of trade for importers more rapidly than decreases
improve them (consistent with Hamilton's nonlinear specification).

**Relevance to GUHMM Sprint 27:** Backus and Crucini (2000) validate the terms-of-trade
channel from energy prices to the exchange rate. The simulation should compute a
synthetic terms-of-trade index that incorporates oil price movements, with the FX
response calibrated to the persistence and magnitude documented in their data.

---

## 5. Post-Keynesian Open Economy Models

### 5.1 Godley and Lavoie (2007) Chapter 12 — Open Economy SFC

**Citation:** Godley, W. and Lavoie, M. (2007). *Monetary Economics: An Integrated
Approach to Credit, Money, Income, Production and Wealth*. Palgrave Macmillan, London,
Chapter 12.

**Key contribution:** Chapter 12 of Godley and Lavoie (2007) extends the closed-economy
SFC model to a two-country setting with a floating exchange rate. The exchange rate
adjusts to ensure the balance of payments identity holds:

```
CA + KA + ΔR = 0
```

where `CA` is the current account balance, `KA` is the net capital account flow, and
`ΔR` is the change in reserves. The exchange rate dynamics are determined by portfolio
allocation: households in both countries hold assets denominated in both currencies,
with allocation shares governed by Tobinesque portfolio equations. The exchange rate
is the price that clears the cross-border asset markets.

**SFC verification:** Godley and Lavoie (2007) demonstrate that the balance of payments
identity is a stock-flow consistency requirement, not merely an accounting convention.
If the CA is negative, the rest of the world must accumulate domestic-currency claims —
these claims appear as liabilities on the domestic balance sheet. A simulation that
violates this identity is internally inconsistent.

**Relevance to GUHMM Sprint 27:** Godley and Lavoie (2007) Ch. 12 is the direct
theoretical ancestor of the Sprint 27 FX block. The implementation must satisfy the
balance of payments identity at every step via `verify_sfc!()`. Capital flows activated
by the `RestOfWorldMod` `capital_flow()` function must be booked as sovereign bond
transfers (a foreign agent acquiring domestic bonds, increasing domestic bond liabilities
to the foreign sector) consistent with SFC accounting.

---

### 5.2 Lavoie and Zhao (2010) — SFC Model with Portfolio Choice

**Citation:** Lavoie, M. and Zhao, J. (2010). 'A Study of the Diversification of China's
Foreign Reserves within a Three-Country Stock-Flow Consistent Model', *Metroeconomica*,
61(3), pp. 558-592.

**Key contribution:** Lavoie and Zhao (2010) extend the two-country Godley-Lavoie (2007)
model to three countries, allowing the analysis of reserve diversification dynamics. The
model demonstrates that attempts by reserve-accumulating countries (China) to diversify
away from the dollar create self-defeating dynamics: selling dollar assets to buy euros
depreciates the dollar, which reduces the domestic-currency value of remaining dollar
reserves, incentivizing further diversification and further depreciation. The system
can be stabilized only if other countries absorb the outflows.

**Relevance to GUHMM Sprint 27:** Lavoie and Zhao (2010) provide the template for a
three-country or multi-country SFC FX block. The single-country Sprint 27 implementation
is a simplified version of this framework; the multi-country expansion planned for Sprint
29 will need to draw on the full Lavoie-Zhao portfolio allocation equations.

---

### 5.3 Caiani et al. (2016) — AB-SFC Benchmark Model

**Citation:** Caiani, A., Godin, A., Caverzasi, E., Gallegati, M., Kinsella, S. and
Stiglitz, J.E. (2016). 'Agent Based-Stock Flow Consistent Macroeconomics: Towards a
Benchmark Model', *Journal of Economic Dynamics and Control*, 69, pp. 375-408.

**Key contribution:** Caiani et al. (2016) develop what they describe as a "benchmark"
AB-SFC model incorporating households, firms, banks, and a government sector, fully
reconciling agent-based heterogeneity with stock-flow consistency. The model generates
endogenous business cycles, financial crises, and distributional dynamics from micro-
level behavioral rules. Crucially, the authors explicitly note that the model is closed
(no open economy) and identify this as a key limitation for policy analysis.

**Identified gap:** The paper concludes with a list of planned extensions, of which open
economy dynamics (exchange rates, capital flows, current accounts) is ranked first.
As of publication, no AB-SFC model had successfully integrated a floating exchange rate
with full SFC consistency and heterogeneous agents.

**Relevance to GUHMM Sprint 27:** GUHMM Sprint 27 directly addresses the gap identified
by Caiani et al. (2016). The integration of an endogenous exchange rate, trade balance
channel, and XCCY basis within a fully SFC-consistent AB model with heterogeneous agents
(16 agent types, 8 primary dealers) represents a substantive advance over the Caiani
et al. benchmark.

---

## 6. Empirical Calibration Targets

The following table consolidates the quantitative calibration targets for Sprint 27,
derived from the primary sources reviewed above.

| Metric | Target Value | Source | GUHMM Parameter |
|--------|-------------|--------|-----------------|
| EUR/USD quarterly volatility | ~3% (12% annualized) | ECB/Bloomberg data | `sigma_fx::Float64 = 0.03` |
| PPP mean-reversion (quarterly) | gamma ≈ 0.04 | Rogoff (1996) | `ppp_gamma::Float64 = 0.04` |
| Fama regression beta | -0.5 to -1.0 | Engel (2016) | `fama_beta::Float64 = -0.5` |
| G10 XCCY basis (normal) | -5 to -20 bps | Du et al. (2018) | `xccy_basis_c6::Float64 = -0.001` |
| EM XCCY basis (normal) | -30 to -80 bps | Du et al. (2018) | `xccy_basis_em::Float64 = -0.005` |
| Swap line basis compression | ~50% of stress widening | Bahaj & Reis (2022) | `swap_line_factor::Float64 = 0.5` |
| Oil price quarterly volatility | ~10% | Hamilton (2009) | `sigma_oil::Float64 = 0.10` |
| Oil price mean-reversion speed | theta ≈ 0.05 | Hamilton (2009) | `theta_oil::Float64 = 0.05` |
| Trade balance elasticity (quarterly) | phi ≈ 0.3 | Obstfeld & Rogoff (1996) | `marshall_lerner_phi::Float64 = 0.3` |
| EU energy imports/GDP (normal) | ~5% | Eurostat | `energy_import_share::Float64 = 0.05` |
| EU energy imports/GDP (2022 peak) | ~8% | Eurostat | used in stress scenario |
| 2022 EUR/USD cumulative depreciation | ~15% (Jan-Sep 2022) | ECB | validation target, not parameter |
| Brent crude 2022 increase | $78 → $128/bbl (64%) | ICE | exogenous stress scenario input |

---

## 7. Gap Analysis: AB-SFC Models with FX and Energy

The table below systematically maps existing models against the capabilities that GUHMM
Sprint 27 introduces. No existing published model simultaneously implements all five
dimensions: open economy FX, energy pricing, full SFC consistency, individually modeled
primary dealers, and heterogeneous NBFI agents.

| Model | Has FX? | Has Energy? | Full SFC? | Individual Dealers? | NBFI Agents? |
|-------|---------|------------|----------|--------------------|----|
| Godley & Lavoie (2007) Ch. 12 | Yes | No | Yes | No | No |
| Lavoie & Zhao (2010) | Yes (3-cty) | No | Yes | No | No |
| Caiani et al. (2016) | No | No | Yes | No | No |
| EURACE (Deissenberg et al., 2008) | Partial | No | No | No | No |
| BeforeIT.jl (Poledna et al., 2023) | Partial | No | No | No | No |
| **GUHMM Sprint 27** | **Yes** | **Yes** | **Yes** | **Yes (8 G-SIBs)** | **Yes (HF+MMF+REIT)** |

**EURACE source:** Deissenberg, C., van der Hoog, S. and Dawid, H. (2008). 'EURACE: A
Massively Parallel Agent-Based Model of the European Economy', *Applied Mathematics and
Computation*, 204(2), pp. 541-552.

**BeforeIT.jl source:** Poledna, S., Miess, M.G., Hommes, C. and Rabitsch, K. (2023).
'Economic Forecasting with an Agent-Based Model', *European Economic Review*, 151, 104306.

**The unique contribution of GUHMM Sprint 27** is the simultaneous presence of all five
dimensions. The Godley-Lavoie (2007) framework provides the SFC foundation for FX but
lacks dealers, NBFI, and energy. Caiani et al. (2016) have the AB-SFC foundation but
explicitly lack an open economy. EURACE and BeforeIT.jl have exchange rates but without
full SFC accounting or heterogeneous dealer agents. The 2022 validation episode — EUR/USD
depreciation driven by energy terms of trade with XCCY basis dynamics — cannot be
reproduced by any model in the table above; it requires the simultaneous interaction of
the trade balance channel (energy), the dollar shortage channel (XCCY basis), and the
dealer intermediation channel (Sprint 24 DealerAgent funding costs), all within a
consistent SFC accounting framework.

---

## 8. Design Implications for Sprint 27 Implementation

The literature review generates the following design decisions, each grounded in a
specific empirical finding or theoretical argument reviewed above.

### 8.1 Exchange Rate Dynamics

The exchange rate update rule should combine three forces identified in sections 2.1-2.3:

```julia
ds_t = ppp_gamma * (s_eq - s_t)          # PPP mean-reversion (Rogoff 1996)
      + fama_beta * (i_dom - i_for)       # Fama carry channel (Fama 1984)
      + phi * trade_balance               # Marshall-Lerner (Obstfeld & Rogoff 1996)
      + energy_weight * (p_oil - p_oil_eq) # Energy terms-of-trade (Backus & Crucini 2000)
      + sigma_fx * randn()               # Noise (Meese & Rogoff 1983)
```

The negative `fama_beta` captures the empirical carry trade dynamic. The `ppp_gamma =
0.04` ensures realistic PPP convergence speed. The trade balance term activates the
Marshall-Lerner adjustment. The energy term is the primary driver of the 2022 validation
scenario. This specification is post-Keynesian in spirit — it explicitly rejects UIP
(`fama_beta ≠ 1`) and grounds exchange rate dynamics in real trade flows and institutional
factors rather than in expectations equilibria (Harvey, 2009).

### 8.2 Cross-Currency Basis and Swap Line Integration

The XCCY basis should be an endogenous variable in the simulation, not a fixed parameter.
It should widen with the global stress factor (computed from the HedgeFund and MMF
agents in Sprint 25) and compress for C6 countries when swap lines are activated
(Bahaj and Reis, 2022). The basis enters the DealerAgent's funding cost, creating the
feedback loop identified by Avdjiev et al. (2019): dollar appreciation → wider basis →
higher dealer costs → reduced intermediation capacity.

### 8.3 Energy Price Process

The oil price should follow a discrete-time Ornstein-Uhlenbeck process:

```julia
ln_p_oil_next = ln_p_oil + theta_oil * (mu_oil - ln_p_oil) + sigma_oil * randn()
```

with `theta_oil = 0.05` (Hamilton, 2009) and `sigma_oil = 0.10`. The equilibrium
log price `mu_oil` can be shifted exogenously to model a supply disruption (2022 scenario:
`mu_oil` increases by 50 log-points, representing the structural shift from $78 to
~$128/bbl). The oil price feeds into the trade balance via the energy import share
parameter, which in turn feeds into the exchange rate via the Marshall-Lerner term.

### 8.4 SFC Consistency Requirements

All FX flows must satisfy the balance of payments identity enforced through the ledger.
Foreign capital inflows must be booked as increases in foreign holdings of domestic
sovereign bonds (a claim on the government sector). Reserve changes must appear
symmetrically on the central bank balance sheet. The `verify_sfc!()` check at each
step must include a balance of payments identity test:

```julia
@assert abs(current_account + capital_account + delta_reserves) < 1e-6 "BoP identity violated"
```

This is the direct implementation of the Godley-Lavoie (2007) SFC requirement in the
open economy setting. No stock variable (reserves, foreign bond holdings) should be set
directly — all changes through `transfer!()` and `issue_bond!()` ledger functions.

### 8.5 Rejecting UIP: Post-Keynesian Framing

The central design choice — using `fama_beta = -0.5` rather than the UIP-consistent
value of +1.0 — is not merely a calibration adjustment. It represents a theoretical
commitment, consistent with the project's post-Keynesian framing, that exchange rates
are not determined by rational-expectations equilibria. As Harvey (2009) argues, FX
markets are dominated by speculation and convention, not fundamentals. The Fama puzzle
is not an anomaly to be explained within a rational expectations framework; it is
evidence that the framework is wrong. GUHMM encodes this judgment in the sign of
`fama_beta`.

---

## 9. References

Avdjiev, S., Du, W., Koch, C. and Shin, H.S. (2019). 'The Dollar, Bank Leverage, and
Deviations from Covered Interest Parity', *Review of Financial Studies*, 32(3),
pp. 1062-1107.

Backus, D.K. and Crucini, M.J. (2000). 'Oil Prices and the Terms of Trade', *Journal
of International Economics*, 50(1), pp. 185-213.

Bahaj, S. and Reis, R. (2022). 'Central Bank Swap Lines: Evidence on the Effects of
the Lender of Last Resort', *Review of Economic Studies*, 89(4), pp. 1654-1693.

Benigno, G., di Giovanni, J., Groen, J.J.J. and Noble, A.I. (2022). 'The GSCPI: A New
Barometer of Global Supply Chain Pressures', *Federal Reserve Bank of New York Staff
Reports*, No. 1017. [Referenced for 2022 EUR depreciation context.]

Borio, C., McCauley, R. and McGuire, P. (2017). 'FX Swaps and Forwards: Missing Global
Dollar Debt', *BIS Quarterly Review*, September 2017, pp. 37-54.

Caiani, A., Godin, A., Caverzasi, E., Gallegati, M., Kinsella, S. and Stiglitz, J.E.
(2016). 'Agent Based-Stock Flow Consistent Macroeconomics: Towards a Benchmark Model',
*Journal of Economic Dynamics and Control*, 69, pp. 375-408.

Chinn, M.D. and Meredith, G. (2004). 'Monetary Policy and Long-Horizon Uncovered
Interest Parity', *IMF Staff Papers*, 51(3), pp. 409-430.

Corden, W.M. and Neary, J.P. (1982). 'Booming Sector and De-Industrialisation in a
Small Open Economy', *Economic Journal*, 92(368), pp. 825-848.

Deissenberg, C., van der Hoog, S. and Dawid, H. (2008). 'EURACE: A Massively Parallel
Agent-Based Model of the European Economy', *Applied Mathematics and Computation*,
204(2), pp. 541-552.

Dornbusch, R. (1976). 'Expectations and Exchange Rate Dynamics', *Journal of Political
Economy*, 84(6), pp. 1161-1176.

Du, W., Tepper, A. and Verdelhan, A. (2018). 'Deviations from Covered Interest Rate
Parity', *Journal of Finance*, 73(3), pp. 915-957.

Engel, C. (2016). 'Exchange Rates, Interest Rates, and the Risk Premium', *American
Economic Review*, 106(2), pp. 436-474.

Fama, E.F. (1984). 'Forward and Spot Exchange Rates', *Journal of Financial Economics*,
14(3), pp. 319-338.

Godley, W. and Lavoie, M. (2007). *Monetary Economics: An Integrated Approach to Credit,
Money, Income, Production and Wealth*. Palgrave Macmillan, London.

Hamilton, J.D. (2009). 'Causes and Consequences of the Oil Shock of 2007-08', *Brookings
Papers on Economic Activity*, 40(1), pp. 215-261.

Harvey, J.T. (2009). *Currencies, Capital Flows and Crises: A Post Keynesian Analysis
of Exchange Rate Determination*. Routledge, London.

Herr, H. (1997). 'The International Monetary System and Financing of Current Account
Deficits', in Arestis, P. and Sawyer, M. (eds.), *The Relevance of Keynesian Economic
Policies Today*. Macmillan, London.

Kilian, L. (2009). 'Not All Oil Price Shocks Are Alike: Disentangling Demand and Supply
Shocks in the Crude Oil Market', *American Economic Review*, 99(3), pp. 1053-1069.

Lavoie, M. (2014). *Post-Keynesian Economics: New Foundations*. Edward Elgar, Cheltenham.

Lavoie, M. and Zhao, J. (2010). 'A Study of the Diversification of China's Foreign
Reserves within a Three-Country Stock-Flow Consistent Model', *Metroeconomica*, 61(3),
pp. 558-592.

Meese, R.A. and Rogoff, K. (1983). 'Empirical Exchange Rate Models of the Seventies:
Do They Fit Out of Sample?', *Journal of International Economics*, 14(1-2), pp. 3-24.

Obstfeld, M. and Rogoff, K. (1996). *Foundations of International Macroeconomics*.
MIT Press, Cambridge, MA.

Poledna, S., Miess, M.G., Hommes, C. and Rabitsch, K. (2023). 'Economic Forecasting
with an Agent-Based Model', *European Economic Review*, 151, 104306.

Rey, H. (2015). 'Dilemma not Trilemma: The Global Financial Cycle and Monetary Policy
Independence', *NBER Working Paper* No. 21162.

Rogoff, K. (1996). 'The Purchasing Power Parity Puzzle', *Journal of Economic Literature*,
34(2), pp. 647-668.
