"""Historical scenario library — Sprint 36.

23 pre-built crisis scenarios with data mappings, calibration targets,
initial conditions, and acceptance criteria. Each scenario is a complete
specification for the automated pipeline: fetch → calibrate → simulate → validate.

Organized chronologically from 1973 to 2025.
"""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class DataMapping:
    """Maps a model variable to a real-world data series."""

    model_variable: str         # GUHMM internal name (e.g., "gdp")
    source: str                 # Fetcher source (FRED, BIS, ECB, IMF, YAHOO)
    series_id: str              # Source-specific series ID
    frequency: str              # daily, monthly, quarterly, annual
    transform: str = "none"     # none, yoy_pct, qoq_pct, level, index


@dataclass(frozen=True)
class AcceptanceCriterion:
    """Quantitative acceptance criterion for validation."""

    metric: str                 # What to measure
    operator: str               # gt, lt, within, between
    value: float                # Target value
    tolerance: float = 0.0      # Acceptable deviation
    description: str = ""


@dataclass(frozen=True)
class HistoricalScenario:
    """Complete scenario specification for automated pipeline."""

    id: str                     # Short unique ID (e.g., "gfc_2008")
    name: str                   # Display name
    description: str            # One-paragraph description
    date_range: tuple[str, str]  # (start_date, end_date) ISO format
    pre_crisis_end: str         # End of calibration window (crisis onset)
    crisis_peak: str            # Peak of crisis
    severity: str               # low, medium, high, extreme
    region: str                 # US, EU, UK, EM, Global
    pillars_tested: list[int]   # Which GUHMM pillars (1-6) are tested
    data_mappings: list[DataMapping] = field(default_factory=list)
    initial_conditions: dict = field(default_factory=dict)
    acceptance_criteria: list[AcceptanceCriterion] = field(default_factory=list)
    calibration_targets: dict = field(default_factory=dict)
    notes: str = ""


# ── Standard data mappings reused across scenarios ────────────────

US_CORE_MAPPINGS = [
    DataMapping("gdp", "FRED", "GDPC1", "quarterly", "qoq_pct"),
    DataMapping("bond_yield", "FRED", "DGS10", "daily", "level"),
    DataMapping("policy_rate", "FRED", "FEDFUNDS", "monthly", "level"),
    DataMapping("cpi", "FRED", "CPIAUCSL", "monthly", "yoy_pct"),
    DataMapping("house_price_index", "FRED", "CSUSHPINSA", "monthly", "index"),
    DataMapping("unemployment", "FRED", "UNRATE", "monthly", "level"),
    DataMapping("credit", "FRED", "TOTALSL", "quarterly", "yoy_pct"),
    DataMapping("vix", "YAHOO", "^VIX", "daily", "level"),
    DataMapping("sp500", "YAHOO", "^GSPC", "daily", "level"),
]

EU_CORE_MAPPINGS = [
    DataMapping("gdp", "IMF", "NGDP_R", "annual", "yoy_pct"),
    DataMapping("policy_rate", "ECB", "MRO_RATE", "monthly", "level"),
    DataMapping("cpi", "ECB", "HICP", "monthly", "yoy_pct"),
    DataMapping("credit", "ECB", "CREDIT_PRIV", "monthly", "yoy_pct"),
    DataMapping("fx", "YAHOO", "EURUSD=X", "daily", "level"),
]

GLOBAL_MAPPINGS = [
    DataMapping("oil_price", "YAHOO", "CL=F", "daily", "level"),
    DataMapping("gold_price", "YAHOO", "GC=F", "daily", "level"),
    DataMapping("credit_gap", "BIS", "CREDIT_GAP", "quarterly", "level"),
]


# ── 23 Historical Scenarios ──────────────────────────────────────

SCENARIO_LIBRARY: dict[str, HistoricalScenario] = {}


def _register(s: HistoricalScenario) -> HistoricalScenario:
    SCENARIO_LIBRARY[s.id] = s
    return s


# ─── 1970s ────────────────────────────────────────────────────────

_register(HistoricalScenario(
    id="oil_shock_1973",
    name="1973 Oil Shock (OPEC Embargo)",
    description="OPEC oil embargo quadrupled oil prices. Stagflation: simultaneous "
                "inflation spike and GDP contraction. Tests energy-macro transmission.",
    date_range=("1972-01-01", "1975-12-31"),
    pre_crisis_end="1973-09-30",
    crisis_peak="1974-06-30",
    severity="high",
    region="Global",
    pillars_tested=[1, 6],
    data_mappings=US_CORE_MAPPINGS + GLOBAL_MAPPINGS,
    calibration_targets={"gdp_decline_pct": -3.2, "cpi_peak_pct": 12.3},
    acceptance_criteria=[
        AcceptanceCriterion("gdp_trough", "within", -3.2, 2.0,
                            "GDP decline within 2pp of observed -3.2%"),
        AcceptanceCriterion("inflation_peak", "within", 12.3, 3.0,
                            "CPI peak within 3pp of observed 12.3%"),
    ],
))

_register(HistoricalScenario(
    id="volcker_1979",
    name="1979 Volcker Shock",
    description="Fed Chair Volcker raised rates to 20% to break inflation. "
                "Induced severe recession. Tests monetary policy transmission.",
    date_range=("1978-01-01", "1982-12-31"),
    pre_crisis_end="1979-06-30",
    crisis_peak="1981-06-30",
    severity="high",
    region="US",
    pillars_tested=[1, 4, 6],
    data_mappings=US_CORE_MAPPINGS,
    calibration_targets={"peak_rate": 20.0, "gdp_decline_pct": -2.7},
    acceptance_criteria=[
        AcceptanceCriterion("gdp_trough", "within", -2.7, 2.0,
                            "GDP decline within 2pp of observed"),
    ],
))

_register(HistoricalScenario(
    id="oil_shock_1979",
    name="1979 Second Oil Shock (Iranian Revolution)",
    description="Iranian Revolution disrupted oil supply. Oil prices doubled. "
                "Combined with Volcker tightening to produce deep recession.",
    date_range=("1978-01-01", "1982-12-31"),
    pre_crisis_end="1978-12-31",
    crisis_peak="1980-06-30",
    severity="high",
    region="Global",
    pillars_tested=[1, 6],
    data_mappings=US_CORE_MAPPINGS + GLOBAL_MAPPINGS,
    calibration_targets={"oil_price_change_pct": 100.0},
    acceptance_criteria=[
        AcceptanceCriterion("gdp_trough", "lt", 0.0, 0.0, "GDP contraction occurs"),
    ],
))

# ─── 1980s ────────────────────────────────────────────────────────

_register(HistoricalScenario(
    id="latam_debt_1982",
    name="1982 Latin American Debt Crisis",
    description="Mexico defaulted Aug 1982. Contagion across EM. Tests sovereign "
                "debt dynamics and hierarchy tax under EM stress.",
    date_range=("1980-01-01", "1985-12-31"),
    pre_crisis_end="1982-06-30",
    crisis_peak="1983-06-30",
    severity="high",
    region="EM",
    pillars_tested=[1, 4, 6],
    data_mappings=US_CORE_MAPPINGS + GLOBAL_MAPPINGS,
    calibration_targets={"em_spread_widen_bps": 800},
    acceptance_criteria=[
        AcceptanceCriterion("hierarchy_tax_increase", "gt", 200.0, 0.0,
                            "Hierarchy tax rises >200bps during crisis"),
    ],
))

_register(HistoricalScenario(
    id="plaza_accord_1985",
    name="1985 Plaza Accord",
    description="G5 coordinated USD depreciation. Dollar fell 50% vs JPY/DEM in 2 years. "
                "Tests FX intervention and capital flow dynamics.",
    date_range=("1984-01-01", "1988-12-31"),
    pre_crisis_end="1985-09-22",
    crisis_peak="1987-12-31",
    severity="medium",
    region="Global",
    pillars_tested=[4, 6],
    data_mappings=US_CORE_MAPPINGS + GLOBAL_MAPPINGS,
    calibration_targets={"usd_depreciation_pct": 50.0},
    acceptance_criteria=[
        AcceptanceCriterion("fx_move", "gt", 20.0, 0.0,
                            "Exchange rate moves >20% from pre-accord"),
    ],
))

_register(HistoricalScenario(
    id="snl_crisis_1986",
    name="1986-1995 S&L Crisis",
    description="Savings & Loan crisis: 1,043 thrifts failed. Real estate "
                "bubble and regulatory failure. Tests banking system stress.",
    date_range=("1985-01-01", "1993-12-31"),
    pre_crisis_end="1986-06-30",
    crisis_peak="1990-06-30",
    severity="high",
    region="US",
    pillars_tested=[1, 2],
    data_mappings=US_CORE_MAPPINGS,
    calibration_targets={"bank_failures": 1043, "hpi_decline_pct": -8.0},
    acceptance_criteria=[
        AcceptanceCriterion("cet1_trough", "lt", 0.10, 0.0,
                            "System CET1 drops below 10%"),
    ],
))

_register(HistoricalScenario(
    id="black_monday_1987",
    name="1987 Black Monday",
    description="S&P 500 fell 22.6% on Oct 19, 1987. Largest single-day crash. "
                "Tests market microstructure and fire sale dynamics.",
    date_range=("1986-01-01", "1988-12-31"),
    pre_crisis_end="1987-09-30",
    crisis_peak="1987-10-19",
    severity="extreme",
    region="US",
    pillars_tested=[3, 5],
    data_mappings=US_CORE_MAPPINGS,
    calibration_targets={"sp500_decline_pct": -22.6},
    acceptance_criteria=[
        AcceptanceCriterion("yield_spike", "gt", 0.5, 0.0,
                            "Bond yield rises >50bps on flight to quality"),
    ],
))

# ─── 1990s ────────────────────────────────────────────────────────

_register(HistoricalScenario(
    id="erm_crisis_1992",
    name="1992 ERM Crisis",
    description="Soros 'broke the Bank of England'. GBP forced out of ERM. "
                "Tests FX hierarchy and speculative attack dynamics.",
    date_range=("1991-01-01", "1993-12-31"),
    pre_crisis_end="1992-08-31",
    crisis_peak="1992-09-16",
    severity="high",
    region="EU",
    pillars_tested=[4, 6],
    data_mappings=US_CORE_MAPPINGS + EU_CORE_MAPPINGS,
    calibration_targets={"gbp_devaluation_pct": 15.0},
    acceptance_criteria=[
        AcceptanceCriterion("fx_depreciation", "gt", 10.0, 0.0,
                            "Currency depreciates >10%"),
    ],
))

_register(HistoricalScenario(
    id="tequila_1994",
    name="1994 Mexican Peso Crisis (Tequila)",
    description="Mexico peso crisis. Capital flight, peso collapsed 50%. "
                "Tests EM sovereign risk and hierarchy tax.",
    date_range=("1993-01-01", "1996-12-31"),
    pre_crisis_end="1994-11-30",
    crisis_peak="1995-03-31",
    severity="high",
    region="EM",
    pillars_tested=[1, 4],
    data_mappings=US_CORE_MAPPINGS + GLOBAL_MAPPINGS,
    calibration_targets={"em_spread_widen_bps": 600},
    acceptance_criteria=[
        AcceptanceCriterion("hierarchy_tax_increase", "gt", 150.0, 0.0,
                            "EM hierarchy tax rises >150bps"),
    ],
))

_register(HistoricalScenario(
    id="asian_crisis_1997",
    name="1997 Asian Financial Crisis",
    description="Thailand baht collapse triggered contagion across Asia. "
                "Tests cross-country contagion and capital flight dynamics.",
    date_range=("1996-01-01", "1999-12-31"),
    pre_crisis_end="1997-06-30",
    crisis_peak="1998-01-31",
    severity="extreme",
    region="EM",
    pillars_tested=[1, 4, 6],
    data_mappings=US_CORE_MAPPINGS + GLOBAL_MAPPINGS,
    calibration_targets={"gdp_decline_asia_pct": -13.0},
    acceptance_criteria=[
        AcceptanceCriterion("hierarchy_tax_increase", "gt", 300.0, 0.0,
                            "EM hierarchy tax surges >300bps"),
    ],
))

_register(HistoricalScenario(
    id="ltcm_1998",
    name="1998 LTCM Crisis",
    description="Long-Term Capital Management near-collapse. $4.6B Fed-coordinated "
                "bailout. Tests hedge fund leverage and systemic contagion.",
    date_range=("1997-01-01", "1999-12-31"),
    pre_crisis_end="1998-07-31",
    crisis_peak="1998-09-30",
    severity="high",
    region="US",
    pillars_tested=[3, 5],
    data_mappings=US_CORE_MAPPINGS,
    calibration_targets={"spread_widen_bps": 400, "vix_peak": 45.0},
    acceptance_criteria=[
        AcceptanceCriterion("hf_leverage_spike", "gt", 5.0, 0.0,
                            "HF leverage exceeds 5x before forced unwind"),
    ],
))

_register(HistoricalScenario(
    id="russian_default_1998",
    name="1998 Russian Default",
    description="Russia defaulted on GKO bonds. Contagion via LTCM and EM spreads. "
                "Tests sovereign default transmission.",
    date_range=("1997-01-01", "1999-12-31"),
    pre_crisis_end="1998-07-31",
    crisis_peak="1998-08-17",
    severity="high",
    region="EM",
    pillars_tested=[1, 4],
    data_mappings=US_CORE_MAPPINGS + GLOBAL_MAPPINGS,
    calibration_targets={"em_spread_peak_bps": 1500},
    acceptance_criteria=[
        AcceptanceCriterion("hierarchy_tax_increase", "gt", 400.0, 0.0,
                            "EM spread surge >400bps"),
    ],
))

# ─── 2000s ────────────────────────────────────────────────────────

_register(HistoricalScenario(
    id="dotcom_2000",
    name="2000-2002 Dot-Com Bust",
    description="NASDAQ fell 78% from peak. Mild recession. "
                "Tests equity market crash transmission to real economy.",
    date_range=("1999-01-01", "2003-12-31"),
    pre_crisis_end="2000-03-10",
    crisis_peak="2002-10-09",
    severity="medium",
    region="US",
    pillars_tested=[1, 6],
    data_mappings=US_CORE_MAPPINGS,
    calibration_targets={"gdp_decline_pct": -0.3, "sp500_decline_pct": -49.0},
    acceptance_criteria=[
        AcceptanceCriterion("gdp_trough", "within", -0.3, 1.0,
                            "Mild recession: GDP decline within 1pp of -0.3%"),
    ],
))

_register(HistoricalScenario(
    id="gfc_2008",
    name="2007-2009 Global Financial Crisis",
    description="Subprime mortgage collapse → bank failures → global recession. "
                "THE primary validation scenario. Tests all 6 pillars simultaneously.",
    date_range=("2005-01-01", "2010-12-31"),
    pre_crisis_end="2007-06-30",
    crisis_peak="2009-03-09",
    severity="extreme",
    region="Global",
    pillars_tested=[1, 2, 3, 4, 5, 6],
    data_mappings=US_CORE_MAPPINGS + EU_CORE_MAPPINGS + GLOBAL_MAPPINGS,
    calibration_targets={
        "gdp_decline_pct": -4.3,
        "hpi_decline_pct": -27.0,
        "unemployment_peak": 10.0,
        "vix_peak": 80.86,
        "fed_funds_floor": 0.25,
    },
    acceptance_criteria=[
        AcceptanceCriterion("gdp_trough", "within", -4.3, 2.0,
                            "GDP decline within 2pp of observed -4.3%"),
        AcceptanceCriterion("hpi_bust", "gt", 15.0, 0.0,
                            "House price decline >15% from peak"),
        AcceptanceCriterion("credit_contraction", "lt", 0.0, 0.0,
                            "Credit growth turns negative"),
        AcceptanceCriterion("cet1_trough", "lt", 0.08, 0.0,
                            "System CET1 drops below 8%"),
    ],
    notes="Primary validation (VAL-010). Calibrate pre-crisis 2005-2007, "
          "predict 2007-2009 out-of-sample.",
))

# ─── 2010s ────────────────────────────────────────────────────────

_register(HistoricalScenario(
    id="euro_sovereign_2010",
    name="2010-2012 Euro Sovereign Crisis",
    description="Greek debt crisis → contagion to Ireland, Portugal, Spain, Italy. "
                "Sovereign-bank doom loop. Tests Pillar 2 privilege stack + hierarchy.",
    date_range=("2009-01-01", "2013-12-31"),
    pre_crisis_end="2010-04-30",
    crisis_peak="2012-07-26",
    severity="extreme",
    region="EU",
    pillars_tested=[1, 2, 4, 6],
    data_mappings=US_CORE_MAPPINGS + EU_CORE_MAPPINGS + GLOBAL_MAPPINGS,
    calibration_targets={
        "greek_spread_peak_bps": 3500,
        "italian_spread_peak_bps": 550,
    },
    acceptance_criteria=[
        AcceptanceCriterion("sovereign_spread_widen", "gt", 200.0, 0.0,
                            "Peripheral sovereign spreads widen >200bps"),
        AcceptanceCriterion("bank_sov_doom_loop", "gt", 0.0, 0.0,
                            "Bank sovereign holdings increase during crisis"),
    ],
    notes="Primary validation for VAL-001 (sovereign-bank doom loop).",
))

_register(HistoricalScenario(
    id="taper_tantrum_2013",
    name="2013 Taper Tantrum",
    description="Bernanke signaled QE tapering. EM bond selloff, USD strengthened. "
                "Tests monetary policy signaling and EM capital flows.",
    date_range=("2012-01-01", "2014-12-31"),
    pre_crisis_end="2013-05-22",
    crisis_peak="2013-09-30",
    severity="medium",
    region="EM",
    pillars_tested=[4, 6],
    data_mappings=US_CORE_MAPPINGS + GLOBAL_MAPPINGS,
    calibration_targets={"us10y_rise_bps": 130, "em_spread_widen_bps": 150},
    acceptance_criteria=[
        AcceptanceCriterion("bond_yield_rise", "gt", 0.5, 0.0,
                            "10Y yield rises >50bps"),
    ],
))

_register(HistoricalScenario(
    id="china_deval_2015",
    name="2015 China Devaluation",
    description="PBoC devalued yuan Aug 2015. Global equity selloff. "
                "Tests FX contagion and EM stress transmission.",
    date_range=("2014-01-01", "2016-12-31"),
    pre_crisis_end="2015-08-10",
    crisis_peak="2016-01-20",
    severity="medium",
    region="EM",
    pillars_tested=[4],
    data_mappings=US_CORE_MAPPINGS + GLOBAL_MAPPINGS,
    calibration_targets={"sp500_decline_pct": -13.0, "vix_peak": 40.7},
    acceptance_criteria=[
        AcceptanceCriterion("vix_spike", "gt", 25.0, 0.0,
                            "VIX rises above 25"),
    ],
))

_register(HistoricalScenario(
    id="volmageddon_2018",
    name="2018 Volmageddon",
    description="VIX spiked from 10 to 50 in one day (Feb 5). XIV ETN liquidated. "
                "Tests volatility feedback and NBFI stress.",
    date_range=("2017-01-01", "2019-12-31"),
    pre_crisis_end="2018-01-26",
    crisis_peak="2018-02-05",
    severity="medium",
    region="US",
    pillars_tested=[3, 5],
    data_mappings=US_CORE_MAPPINGS,
    calibration_targets={"vix_peak": 50.3, "sp500_decline_pct": -10.0},
    acceptance_criteria=[
        AcceptanceCriterion("vix_spike", "gt", 30.0, 0.0,
                            "VIX spikes above 30"),
    ],
))

# ─── 2020s ────────────────────────────────────────────────────────

_register(HistoricalScenario(
    id="covid_2020",
    name="2020 COVID Dash-for-Cash",
    description="March 2020: fastest equity crash in history, Treasury market "
                "dislocated, MMF stress. Fed deployed unlimited QE + swap lines.",
    date_range=("2019-01-01", "2021-12-31"),
    pre_crisis_end="2020-02-19",
    crisis_peak="2020-03-23",
    severity="extreme",
    region="Global",
    pillars_tested=[1, 2, 3, 4, 5, 6],
    data_mappings=US_CORE_MAPPINGS + EU_CORE_MAPPINGS + GLOBAL_MAPPINGS,
    calibration_targets={
        "sp500_decline_pct": -34.0,
        "gdp_decline_pct": -9.0,
        "vix_peak": 82.69,
    },
    acceptance_criteria=[
        AcceptanceCriterion("gdp_trough", "within", -9.0, 3.0,
                            "GDP decline within 3pp of observed -9%"),
        AcceptanceCriterion("vix_spike", "gt", 50.0, 0.0,
                            "VIX exceeds 50"),
        AcceptanceCriterion("mmf_nav_pressure", "lt", 1.0, 0.0,
                            "MMF NAV drops below $1.00"),
    ],
    notes="Primary validation for VAL-002 (dash-for-cash).",
))

_register(HistoricalScenario(
    id="inflation_2021",
    name="2021-2023 Inflation Surge",
    description="Post-COVID inflation hit 9.1% (Jun 2022). Fed raised from 0 to 5.5%. "
                "Tests monetary tightening cycle and bond market adjustment.",
    date_range=("2020-01-01", "2024-06-30"),
    pre_crisis_end="2021-03-31",
    crisis_peak="2022-06-30",
    severity="high",
    region="Global",
    pillars_tested=[1, 6],
    data_mappings=US_CORE_MAPPINGS + GLOBAL_MAPPINGS,
    calibration_targets={"cpi_peak_pct": 9.1, "fed_funds_peak": 5.50},
    acceptance_criteria=[
        AcceptanceCriterion("inflation_peak", "within", 9.1, 2.0,
                            "CPI peak within 2pp of 9.1%"),
    ],
))

_register(HistoricalScenario(
    id="uk_ldi_2022",
    name="2022 UK LDI Crisis (Mini-Budget)",
    description="Truss mini-budget triggered gilt collapse. LDI pension fund "
                "margin calls created doom loop. BoE emergency intervention.",
    date_range=("2021-01-01", "2023-06-30"),
    pre_crisis_end="2022-09-22",
    crisis_peak="2022-10-14",
    severity="extreme",
    region="UK",
    pillars_tested=[2, 6],
    data_mappings=US_CORE_MAPPINGS + EU_CORE_MAPPINGS + GLOBAL_MAPPINGS,
    calibration_targets={"gilt_30y_rise_bps": 160, "gbp_decline_pct": 8.0},
    acceptance_criteria=[
        AcceptanceCriterion("bond_yield_spike", "gt", 1.0, 0.0,
                            "Long gilt yields spike >100bps"),
        AcceptanceCriterion("pension_funding_drop", "lt", 0.9, 0.0,
                            "Pension funding ratio drops below 90%"),
    ],
    notes="Primary validation for VAL-004 (LDI spiral).",
))

_register(HistoricalScenario(
    id="svb_2023",
    name="2023 SVB/Banking Crisis",
    description="Silicon Valley Bank collapsed Mar 2023 from HTM bond losses. "
                "Contagion to Signature, First Republic. Tests bank run dynamics.",
    date_range=("2022-01-01", "2024-06-30"),
    pre_crisis_end="2023-03-08",
    crisis_peak="2023-03-13",
    severity="high",
    region="US",
    pillars_tested=[1, 2],
    data_mappings=US_CORE_MAPPINGS,
    calibration_targets={"bank_failures": 3, "deposit_flight_pct": 25.0},
    acceptance_criteria=[
        AcceptanceCriterion("cet1_pressure", "lt", 0.10, 0.0,
                            "System CET1 under pressure (below 10%)"),
    ],
))

_register(HistoricalScenario(
    id="tariff_war_2025",
    name="2025 Tariff War",
    description="US-China trade escalation. Broad tariffs on imports. "
                "Tests production network disruption and trade transmission.",
    date_range=("2024-01-01", "2026-06-30"),
    pre_crisis_end="2025-01-31",
    crisis_peak="2025-06-30",
    severity="medium",
    region="Global",
    pillars_tested=[1, 4],
    data_mappings=US_CORE_MAPPINGS + GLOBAL_MAPPINGS,
    calibration_targets={"gdp_impact_pct": -1.5},
    acceptance_criteria=[
        AcceptanceCriterion("gdp_slowdown", "lt", 1.5, 0.0,
                            "GDP growth falls below 1.5%"),
    ],
    notes="Still unfolding — use latest available data.",
))


def get_scenario(scenario_id: str) -> HistoricalScenario:
    """Get a scenario by ID."""
    if scenario_id not in SCENARIO_LIBRARY:
        raise KeyError(f"Unknown scenario: {scenario_id}. "
                       f"Available: {list(SCENARIO_LIBRARY.keys())}")
    return SCENARIO_LIBRARY[scenario_id]


def list_scenarios() -> list[dict]:
    """List all scenarios with summary info."""
    return [
        {
            "id": s.id,
            "name": s.name,
            "description": s.description,
            "date_range": s.date_range,
            "severity": s.severity,
            "region": s.region,
            "pillars_tested": s.pillars_tested,
            "acceptance_criteria_count": len(s.acceptance_criteria),
            "data_mapping_count": len(s.data_mappings),
        }
        for s in SCENARIO_LIBRARY.values()
    ]
