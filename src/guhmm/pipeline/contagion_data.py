"""Cross-country contagion data structures — Sprint 40.

Provides exposure matrices, trade weights, and global cycle data
for the 4-channel contagion engine.

Data sources:
    - BIS CBS Table B4: Cross-border bank claims (financial channel)
    - UN Comtrade: Bilateral trade flows (trade channel)
    - Yahoo Finance: VIX, EMBI+ proxy (portfolio/FX channels)

References:
    - Allen & Gale (2000) — Financial Contagion
    - Eichengreen, Rose & Wyplosz (1996) — Contagious Currency Crises
    - Rey (2015) — Dilemma not Trilemma
    - Calvo (1998) — Capital Flows and Capital-Market Crises
"""

import logging
from dataclasses import dataclass, field
from typing import Optional

import numpy as np

logger = logging.getLogger(__name__)

# GUHMM's 20 country codes (matching DEFAULT_COUNTRIES in multi_country.jl)
COUNTRY_CODES = [
    "US", "GB", "EU", "JP", "CA", "CH",  # C6
    "AU", "KR", "SE",                      # G20
    "SG", "HK", "NO",                      # Financial centers
    "CN", "IN", "BR", "MX", "ZA", "TR", "SA", "EM",  # EM
]

C6_CODES = {"US", "GB", "EU", "JP", "CA", "CH"}
N_COUNTRIES = len(COUNTRY_CODES)


def country_index(code: str) -> int:
    """Get index of country code in COUNTRY_CODES list."""
    return COUNTRY_CODES.index(code)


@dataclass
class ExposureMatrix:
    """Cross-border bank exposure matrix (BIS CBS Table B4).

    matrix[i][j] = bank claims from country i on country j,
    as fraction of country i's total bank assets.
    Calibrated from BIS consolidated banking statistics.
    """

    matrix: np.ndarray  # shape (N_COUNTRIES, N_COUNTRIES)
    country_codes: list[str] = field(default_factory=lambda: COUNTRY_CODES.copy())

    def exposure(self, from_code: str, to_code: str) -> float:
        """Get exposure from country `from_code` to country `to_code`."""
        i = country_index(from_code)
        j = country_index(to_code)
        return float(self.matrix[i, j])


@dataclass
class TradeMatrix:
    """Bilateral trade flow matrix (UN Comtrade / CEPII BACI).

    matrix[i][j] = exports from country i to country j,
    as share of country i's GDP.
    """

    matrix: np.ndarray  # shape (N_COUNTRIES, N_COUNTRIES)
    country_codes: list[str] = field(default_factory=lambda: COUNTRY_CODES.copy())

    def trade_share(self, from_code: str, to_code: str) -> float:
        """Get trade share (exports from i to j / i's GDP)."""
        i = country_index(from_code)
        j = country_index(to_code)
        return float(self.matrix[i, j])


@dataclass
class ContagionData:
    """Complete contagion data bundle for the Julia engine.

    Contains all cross-country data needed by the 4-channel
    contagion mechanism.
    """

    exposure_matrix: ExposureMatrix
    trade_matrix: TradeMatrix
    # Global cycle parameters (Rey 2015)
    vix_baseline: float = 20.0  # long-run VIX mean
    vix_sensitivity: float = 0.02  # capital flow sensitivity to VIX
    # Sudden stop parameters (Calvo 1998)
    sudden_stop_threshold: float = 0.03  # 3% of GDP outflow triggers stop
    sudden_stop_duration: int = 2  # quarters of frozen flows
    # FX pass-through coefficients
    fx_passthrough: dict[str, float] = field(default_factory=dict)


def build_default_exposure_matrix() -> ExposureMatrix:
    """Build default cross-border exposure matrix.

    Calibrated from BIS CBS data patterns (2019 reporting).
    G-SIBs concentrate exposures in C6; EM exposures are smaller.
    Diagonal is zero (no self-exposure).
    """
    mat = np.zeros((N_COUNTRIES, N_COUNTRIES))

    for i, from_code in enumerate(COUNTRY_CODES):
        for j, to_code in enumerate(COUNTRY_CODES):
            if i == j:
                continue  # no self-exposure

            from_c6 = from_code in C6_CODES
            to_c6 = to_code in C6_CODES

            if from_c6 and to_c6:
                # C6-to-C6: highest bilateral exposures (10-25% of bank assets)
                base = 0.08
                # US↔EU and US↔GB are the largest bilateral pairs
                if {from_code, to_code} == {"US", "EU"}:
                    base = 0.15
                elif {from_code, to_code} == {"US", "GB"}:
                    base = 0.12
                elif {from_code, to_code} == {"GB", "EU"}:
                    base = 0.10
                mat[i, j] = base
            elif from_c6 and not to_c6:
                # C6 banks lending to non-C6: moderate (2-8%)
                if to_code in {"CN", "AU", "KR", "SG", "HK"}:
                    mat[i, j] = 0.04
                elif to_code in {"BR", "MX", "IN"}:
                    mat[i, j] = 0.03
                else:
                    mat[i, j] = 0.02
            elif not from_c6 and to_c6:
                # Non-C6 banks holding C6 sovereign bonds: modest (1-5%)
                if to_code == "US":
                    mat[i, j] = 0.05  # everyone holds Treasuries
                else:
                    mat[i, j] = 0.02
            else:
                # Non-C6 to non-C6: small (0.5-2%)
                mat[i, j] = 0.01

    return ExposureMatrix(matrix=mat)


def build_default_trade_matrix() -> TradeMatrix:
    """Build default bilateral trade matrix.

    Calibrated from UN Comtrade patterns. Values are exports/GDP ratios.
    Major trade corridors: US↔EU, US↔CN, EU↔GB, intra-Asian.
    """
    mat = np.zeros((N_COUNTRIES, N_COUNTRIES))

    for i, from_code in enumerate(COUNTRY_CODES):
        for j, to_code in enumerate(COUNTRY_CODES):
            if i == j:
                continue

            # Default small bilateral trade
            base = 0.005

            # Major trade corridors
            pair = frozenset({from_code, to_code})
            if pair == frozenset({"US", "CN"}):
                base = 0.03
            elif pair == frozenset({"US", "EU"}):
                base = 0.025
            elif pair == frozenset({"US", "CA"}):
                base = 0.04  # NAFTA
            elif pair == frozenset({"US", "MX"}):
                base = 0.035  # NAFTA
            elif pair == frozenset({"EU", "GB"}):
                base = 0.03
            elif pair == frozenset({"EU", "CH"}):
                base = 0.02
            elif pair == frozenset({"CN", "KR"}):
                base = 0.025
            elif pair == frozenset({"CN", "JP"}):
                base = 0.02
            elif pair == frozenset({"CN", "AU"}):
                base = 0.02
            elif pair == frozenset({"JP", "KR"}):
                base = 0.015
            elif pair == frozenset({"SG", "HK"}):
                base = 0.02  # intra-Asian finance
            elif pair == frozenset({"SA", "CN"}):
                base = 0.015  # energy trade
            elif pair == frozenset({"SA", "IN"}):
                base = 0.015  # energy trade

            mat[i, j] = base

    return TradeMatrix(matrix=mat)


def build_default_fx_passthrough() -> dict[str, float]:
    """Default FX pass-through coefficients by country.

    Advanced economies: 0.1-0.2 (low pass-through, anchored inflation expectations).
    EM: 0.3-0.6 (higher pass-through, less anchored expectations).

    Reference: Campa & Goldberg (2005), Gopinath (2015).
    """
    passthrough: dict[str, float] = {}
    for code in COUNTRY_CODES:
        if code in C6_CODES:
            passthrough[code] = 0.15
        elif code in {"AU", "KR", "SE", "SG", "HK", "NO"}:
            passthrough[code] = 0.20
        elif code in {"CN"}:
            passthrough[code] = 0.25  # managed float
        elif code in {"TR"}:
            passthrough[code] = 0.55  # high pass-through
        else:
            passthrough[code] = 0.40  # typical EM
    return passthrough


def build_default_contagion_data() -> ContagionData:
    """Build complete default contagion data bundle."""
    return ContagionData(
        exposure_matrix=build_default_exposure_matrix(),
        trade_matrix=build_default_trade_matrix(),
        vix_baseline=20.0,
        vix_sensitivity=0.02,
        sudden_stop_threshold=0.03,
        sudden_stop_duration=2,
        fx_passthrough=build_default_fx_passthrough(),
    )
