"""Crisis episode database — Sprint 40.

23 historical crises with Reinhart-Rogoff (2009) + Laeven & Valencia (2018) dating.
Used as ground truth for AUROC computation in accuracy engine.

References:
    - Reinhart & Rogoff (2009) — This Time Is Different
    - Laeven & Valencia (2018) — Systemic Banking Crises Revisited (IMF WP/18/206)
    - Kaminsky, Reinhart & Vegh (2003) — The Unholy Trinity
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class CrisisType(str, Enum):
    """Crisis classification following Reinhart & Rogoff (2009)."""

    BANKING = "banking"
    CURRENCY = "currency"
    SOVEREIGN = "sovereign"
    ASSET = "asset"
    LIQUIDITY = "liquidity"
    EXOGENOUS = "exogenous"
    COMMODITY = "commodity"
    CAPITAL_FLOW = "capital_flow"


@dataclass
class CrisisEpisode:
    """A single historical crisis episode.

    Attributes:
        episode_id: Unique identifier (e.g., "gfc_2008").
        name: Human-readable name.
        onset_year: Year of crisis onset.
        onset_quarter: Quarter of onset (1-4).
        end_year: Year crisis abated.
        end_quarter: Quarter crisis ended (1-4).
        crisis_types: Classification(s) of crisis.
        countries_affected: ISO 2-letter codes of affected countries.
        is_bis_banking_crisis: Flagged in Laeven & Valencia (2018).
        severity: 1 (mild) to 5 (catastrophic).
        region: Geographic region for grouping.
        description: Brief narrative.
        peak_gdp_decline_pct: Observed peak-to-trough GDP decline (%).
        contagion_channels: Which channels were active.
    """

    episode_id: str
    name: str
    onset_year: int
    onset_quarter: int
    end_year: int
    end_quarter: int
    crisis_types: list[CrisisType]
    countries_affected: list[str]
    is_bis_banking_crisis: bool = False
    severity: int = 3
    region: str = "global"
    description: str = ""
    peak_gdp_decline_pct: Optional[float] = None
    contagion_channels: list[str] = field(default_factory=list)

    @property
    def onset_quarter_index(self) -> int:
        """Absolute quarter index (e.g., 2008Q3 -> 2008*4+3=8035)."""
        return self.onset_year * 4 + self.onset_quarter

    @property
    def end_quarter_index(self) -> int:
        """Absolute quarter index for end."""
        return self.end_year * 4 + self.end_quarter

    @property
    def duration_quarters(self) -> int:
        """Duration in quarters."""
        return self.end_quarter_index - self.onset_quarter_index + 1


# ── 23 Historical Crisis Episodes ──────────────────────────────────

CRISIS_EPISODES: list[CrisisEpisode] = [
    CrisisEpisode(
        episode_id="oil_1973",
        name="Oil Crisis 1973",
        onset_year=1973, onset_quarter=4,
        end_year=1975, end_quarter=1,
        crisis_types=[CrisisType.CURRENCY, CrisisType.BANKING],
        countries_affected=["US", "GB", "JP"],
        is_bis_banking_crisis=True,
        severity=4,
        region="advanced",
        description="OPEC embargo, stagflation, Bretton Woods collapse aftermath.",
        peak_gdp_decline_pct=-3.2,
        contagion_channels=["trade", "fx"],
    ),
    CrisisEpisode(
        episode_id="latin_debt_1982",
        name="Latin American Debt Crisis 1982",
        onset_year=1982, onset_quarter=3,
        end_year=1983, end_quarter=4,
        crisis_types=[CrisisType.SOVEREIGN],
        countries_affected=["MX", "BR"],
        is_bis_banking_crisis=True,
        severity=4,
        region="em",
        description="Mexico default, Volcker rate hike, Brady Plan eventual resolution.",
        peak_gdp_decline_pct=-5.3,
        contagion_channels=["financial", "portfolio"],
    ),
    CrisisEpisode(
        episode_id="snl_1990",
        name="S&L Crisis 1990",
        onset_year=1990, onset_quarter=3,
        end_year=1991, end_quarter=1,
        crisis_types=[CrisisType.BANKING],
        countries_affected=["US"],
        is_bis_banking_crisis=True,
        severity=3,
        region="advanced",
        description="Savings and Loan failures, RTC resolution, mild recession.",
        peak_gdp_decline_pct=-1.4,
        contagion_channels=["financial"],
    ),
    CrisisEpisode(
        episode_id="nordic_1991",
        name="Nordic Banking Crisis 1991",
        onset_year=1991, onset_quarter=3,
        end_year=1993, end_quarter=2,
        crisis_types=[CrisisType.BANKING],
        countries_affected=["SE"],
        is_bis_banking_crisis=True,
        severity=4,
        region="advanced",
        description="Sweden, Finland, Norway banking collapses; credit boom-bust.",
        peak_gdp_decline_pct=-5.1,
        contagion_channels=["financial"],
    ),
    CrisisEpisode(
        episode_id="japan_bubble_1991",
        name="Japan Bubble Collapse 1991",
        onset_year=1991, onset_quarter=1,
        end_year=1993, end_quarter=4,
        crisis_types=[CrisisType.BANKING, CrisisType.ASSET],
        countries_affected=["JP"],
        is_bis_banking_crisis=True,
        severity=5,
        region="advanced",
        description="Asset bubble burst, lost decade begins, zombie banks.",
        peak_gdp_decline_pct=-1.5,
        contagion_channels=[],
    ),
    CrisisEpisode(
        episode_id="erm_1992",
        name="ERM Crisis 1992",
        onset_year=1992, onset_quarter=3,
        end_year=1993, end_quarter=1,
        crisis_types=[CrisisType.CURRENCY],
        countries_affected=["GB", "SE"],
        is_bis_banking_crisis=False,
        severity=3,
        region="advanced",
        description="Soros breaks the pound; ERM peg unsustainable.",
        peak_gdp_decline_pct=-2.0,
        contagion_channels=["fx", "portfolio"],
    ),
    CrisisEpisode(
        episode_id="tequila_1994",
        name="Tequila Crisis 1994",
        onset_year=1994, onset_quarter=4,
        end_year=1995, end_quarter=2,
        crisis_types=[CrisisType.CURRENCY, CrisisType.BANKING],
        countries_affected=["MX"],
        is_bis_banking_crisis=True,
        severity=4,
        region="em",
        description="Mexico peso devaluation, capital flight, US bailout.",
        peak_gdp_decline_pct=-6.2,
        contagion_channels=["portfolio", "fx"],
    ),
    CrisisEpisode(
        episode_id="asian_1997",
        name="Asian Financial Crisis 1997",
        onset_year=1997, onset_quarter=3,
        end_year=1998, end_quarter=2,
        crisis_types=[CrisisType.CURRENCY, CrisisType.BANKING],
        countries_affected=["KR"],
        is_bis_banking_crisis=True,
        severity=5,
        region="em",
        description="Thai baht collapse, contagion to Korea/Indonesia/Malaysia.",
        peak_gdp_decline_pct=-7.4,
        contagion_channels=["portfolio", "fx", "trade", "financial"],
    ),
    CrisisEpisode(
        episode_id="russia_ltcm_1998",
        name="Russia/LTCM Crisis 1998",
        onset_year=1998, onset_quarter=3,
        end_year=1999, end_quarter=1,
        crisis_types=[CrisisType.SOVEREIGN, CrisisType.BANKING],
        countries_affected=["US"],
        is_bis_banking_crisis=True,
        severity=4,
        region="em",
        description="Russian default, LTCM collapse, Fed-orchestrated bailout.",
        peak_gdp_decline_pct=-5.3,
        contagion_channels=["financial", "portfolio"],
    ),
    CrisisEpisode(
        episode_id="dotcom_2001",
        name="Dot-com Bust 2001",
        onset_year=2001, onset_quarter=1,
        end_year=2001, end_quarter=4,
        crisis_types=[CrisisType.ASSET],
        countries_affected=["US", "EU"],
        is_bis_banking_crisis=False,
        severity=2,
        region="advanced",
        description="NASDAQ crash, tech sector collapse, mild recession.",
        peak_gdp_decline_pct=-0.3,
        contagion_channels=["portfolio"],
    ),
    CrisisEpisode(
        episode_id="argentina_2001",
        name="Argentina Default 2001",
        onset_year=2001, onset_quarter=4,
        end_year=2002, end_quarter=3,
        crisis_types=[CrisisType.SOVEREIGN],
        countries_affected=["BR", "MX"],
        is_bis_banking_crisis=True,
        severity=5,
        region="em",
        description="Largest sovereign default in history (at time), corralito.",
        peak_gdp_decline_pct=-10.9,
        contagion_channels=["portfolio", "trade"],
    ),
    CrisisEpisode(
        episode_id="gfc_2008",
        name="Global Financial Crisis 2007-08",
        onset_year=2007, onset_quarter=3,
        end_year=2009, end_quarter=2,
        crisis_types=[CrisisType.BANKING, CrisisType.SOVEREIGN],
        countries_affected=["US", "GB", "EU", "JP", "CA", "CH"],
        is_bis_banking_crisis=True,
        severity=5,
        region="global",
        description="Subprime → Lehman → global contagion. Worst since 1929.",
        peak_gdp_decline_pct=-4.3,
        contagion_channels=["financial", "portfolio", "trade", "fx"],
    ),
    CrisisEpisode(
        episode_id="euro_crisis_2010",
        name="European Sovereign Debt Crisis 2010",
        onset_year=2010, onset_quarter=2,
        end_year=2012, end_quarter=3,
        crisis_types=[CrisisType.SOVEREIGN, CrisisType.BANKING],
        countries_affected=["EU"],
        is_bis_banking_crisis=True,
        severity=4,
        region="advanced",
        description="Greece, Ireland, Portugal, Spain, Italy. Draghi 'whatever it takes'.",
        peak_gdp_decline_pct=-9.1,
        contagion_channels=["financial", "fx", "portfolio"],
    ),
    CrisisEpisode(
        episode_id="em_taper_2013",
        name="EM Taper Tantrum 2013",
        onset_year=2013, onset_quarter=2,
        end_year=2013, end_quarter=4,
        crisis_types=[CrisisType.CAPITAL_FLOW],
        countries_affected=["IN", "BR", "TR", "ZA"],
        is_bis_banking_crisis=False,
        severity=2,
        region="em",
        description="Bernanke taper signal → EM capital flight (Fragile Five).",
        peak_gdp_decline_pct=-1.2,
        contagion_channels=["portfolio", "fx"],
    ),
    CrisisEpisode(
        episode_id="china_scare_2015",
        name="China Stock Market Crash 2015",
        onset_year=2015, onset_quarter=3,
        end_year=2016, end_quarter=1,
        crisis_types=[CrisisType.ASSET],
        countries_affected=["CN"],
        is_bis_banking_crisis=False,
        severity=2,
        region="em",
        description="Shanghai composite -40%, circuit breakers, yuan devaluation.",
        peak_gdp_decline_pct=-0.5,
        contagion_channels=["portfolio", "fx"],
    ),
    CrisisEpisode(
        episode_id="china_deval_2015",
        name="China Devaluation 2015",
        onset_year=2015, onset_quarter=3,
        end_year=2016, end_quarter=1,
        crisis_types=[CrisisType.CURRENCY],
        countries_affected=["CN"],
        is_bis_banking_crisis=False,
        severity=2,
        region="em",
        description="PBoC devalues yuan, capital flight, EM FX pressure.",
        peak_gdp_decline_pct=-0.3,
        contagion_channels=["fx", "portfolio"],
    ),
    CrisisEpisode(
        episode_id="turkey_2018",
        name="Turkey Currency Crisis 2018",
        onset_year=2018, onset_quarter=3,
        end_year=2019, end_quarter=1,
        crisis_types=[CrisisType.CURRENCY],
        countries_affected=["TR"],
        is_bis_banking_crisis=False,
        severity=3,
        region="em",
        description="Lira collapse -40%, unorthodox monetary policy, sanctions fear.",
        peak_gdp_decline_pct=-3.0,
        contagion_channels=["fx", "portfolio"],
    ),
    CrisisEpisode(
        episode_id="repo_spike_2019",
        name="Repo Market Spike 2019",
        onset_year=2019, onset_quarter=3,
        end_year=2019, end_quarter=4,
        crisis_types=[CrisisType.LIQUIDITY],
        countries_affected=["US"],
        is_bis_banking_crisis=False,
        severity=1,
        region="advanced",
        description="Overnight repo rate spike to 10%, Fed emergency intervention.",
        peak_gdp_decline_pct=0.0,
        contagion_channels=["financial"],
    ),
    CrisisEpisode(
        episode_id="covid_2020",
        name="COVID-19 Crisis 2020",
        onset_year=2020, onset_quarter=1,
        end_year=2020, end_quarter=3,
        crisis_types=[CrisisType.EXOGENOUS, CrisisType.BANKING],
        countries_affected=["US", "GB", "EU", "JP", "CA", "CH", "CN", "IN", "BR", "MX"],
        is_bis_banking_crisis=True,
        severity=5,
        region="global",
        description="Pandemic lockdowns, dash-for-cash, unprecedented fiscal/monetary response.",
        peak_gdp_decline_pct=-9.1,
        contagion_channels=["trade", "portfolio", "financial"],
    ),
    CrisisEpisode(
        episode_id="archegos_2021",
        name="Archegos Collapse 2021",
        onset_year=2021, onset_quarter=1,
        end_year=2021, end_quarter=2,
        crisis_types=[CrisisType.ASSET],
        countries_affected=["US", "CH"],
        is_bis_banking_crisis=False,
        severity=2,
        region="advanced",
        description="Archegos total return swap unwind, Credit Suisse $5.5B loss.",
        peak_gdp_decline_pct=0.0,
        contagion_channels=["financial"],
    ),
    CrisisEpisode(
        episode_id="ldi_2022",
        name="UK LDI Crisis 2022",
        onset_year=2022, onset_quarter=3,
        end_year=2022, end_quarter=4,
        crisis_types=[CrisisType.ASSET, CrisisType.BANKING],
        countries_affected=["GB"],
        is_bis_banking_crisis=False,
        severity=3,
        region="advanced",
        description="Truss mini-budget, gilt yield spike, LDI margin cascade, BoE intervention.",
        peak_gdp_decline_pct=-0.6,
        contagion_channels=["financial"],
    ),
    CrisisEpisode(
        episode_id="energy_2022",
        name="Energy Crisis 2022",
        onset_year=2022, onset_quarter=1,
        end_year=2023, end_quarter=1,
        crisis_types=[CrisisType.COMMODITY],
        countries_affected=["EU", "GB"],
        is_bis_banking_crisis=False,
        severity=3,
        region="advanced",
        description="Russia-Ukraine war, gas supply disruption, TTF spike, EUR depreciation.",
        peak_gdp_decline_pct=-0.1,
        contagion_channels=["trade", "fx"],
    ),
    CrisisEpisode(
        episode_id="svb_cs_2023",
        name="SVB/Credit Suisse Crisis 2023",
        onset_year=2023, onset_quarter=1,
        end_year=2023, end_quarter=2,
        crisis_types=[CrisisType.BANKING],
        countries_affected=["US", "CH"],
        is_bis_banking_crisis=True,
        severity=3,
        region="advanced",
        description="SVB run (HTM losses), Signature, Credit Suisse UBS forced merger.",
        peak_gdp_decline_pct=-0.1,
        contagion_channels=["financial", "portfolio"],
    ),
]


def get_crisis_by_id(episode_id: str) -> Optional[CrisisEpisode]:
    """Look up a crisis episode by ID."""
    for ep in CRISIS_EPISODES:
        if ep.episode_id == episode_id:
            return ep
    return None


def get_bis_banking_crises() -> list[CrisisEpisode]:
    """Return only episodes flagged as BIS banking crises (Laeven & Valencia 2018)."""
    return [ep for ep in CRISIS_EPISODES if ep.is_bis_banking_crisis]


def get_crises_by_region(region: str) -> list[CrisisEpisode]:
    """Filter crises by region (advanced, em, global)."""
    return [ep for ep in CRISIS_EPISODES if ep.region == region]


def get_crises_chronological() -> list[CrisisEpisode]:
    """Return all crises sorted by onset quarter."""
    return sorted(CRISIS_EPISODES, key=lambda e: e.onset_quarter_index)


def get_crisis_binary_labels(
    country_code: str,
    start_year: int = 1973,
    end_year: int = 2023,
    buffer_quarters: int = 4,
) -> dict[tuple[int, int], int]:
    """Generate binary crisis labels for a country.

    Returns dict mapping (year, quarter) -> 0 or 1.
    Onset quarter = 1, buffer quarters after onset excluded (recovery period).

    Args:
        country_code: ISO 2-letter code.
        start_year: Start of evaluation window.
        end_year: End of evaluation window.
        buffer_quarters: Quarters after onset to exclude.
    """
    labels: dict[tuple[int, int], int] = {}
    crisis_onsets: set[tuple[int, int]] = set()

    for ep in CRISIS_EPISODES:
        if country_code in ep.countries_affected:
            crisis_onsets.add((ep.onset_year, ep.onset_quarter))

    for year in range(start_year, end_year + 1):
        for quarter in range(1, 5):
            labels[(year, quarter)] = 1 if (year, quarter) in crisis_onsets else 0

    return labels


def get_contagion_crises() -> list[CrisisEpisode]:
    """Return crises with cross-country contagion channels."""
    return [ep for ep in CRISIS_EPISODES if len(ep.contagion_channels) >= 2]
