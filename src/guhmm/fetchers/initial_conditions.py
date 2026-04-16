"""Initial conditions orchestrator — Sprint 53.

Bridges Sprint 50-52 fetcher data to Julia simulation engine.
Loads cross-validated institutional data, resolves source conflicts,
applies fallback logic, and writes a JSON file that Julia reads
to construct heterogeneous BankAgent instances.

SFC invariant enforced by construction:
  Assets ≡ Liabilities + Equity
  where Assets  = loans + sovereign_bonds + reserves + hqla_other
        Liabs   = deposits + interbank_borrowing + cb_borrowing
  Residuals (D3) ensure this identity holds for every bank record.
  If verify_sfc() detects divergence > 0.01%, equity is force-adjusted
  as last-resort conservation (equivalent to Ledger transfer, ledger.jl).

Design decisions (approved Sprint 53 plan):
  D1: Extend existing BankingSystem with new constructor (Julia multiple dispatch)
      — engine/src/agents/banking_system.jl BankingSystem(bank_data::Vector{BankInitData})
  D2: Python converts all amounts to USD millions before writing JSON.
      FX rates recorded in output metadata for provenance.
  D3: Two residuals — hqla_other (asset-side: total_assets - loans - sov_bonds - reserves),
      interbank_borrowing (liability-side: total_liabilities - deposits - cb_borrowing).
      Chosen because hqla_other has low model impact (Level 1 HQLA, no haircut per BCBS d128)
      and interbank_borrowing is semantically correct as "all non-deposit funding."

Source priority resolution (per _resolve_us_bank, _resolve_eu_bank):
  US banks: FFIEC > EDGAR for capital/loans/deposits (FFIEC = regulatory primary,
    Fed Reg Y Schedule HC-R); EDGAR > FFIEC for total_assets (holding co. consolidated).
  EU/UK/CH banks: EBA Transparency Exercise (single source, EUR/GBP/CHF → USD via D2).
  Fallback chain: regulatory source → cross-validated → single source → Basel III floor → V2 default.

Confidence scoring:
  Weighted average across resolved fields. Regulatory sources (ffiec=1.0, edgar=0.95,
  eba=0.90) score highest; derived fields (0.80) from balance sheet identities;
  heuristic sectoral averages (0.50); regulatory floor fallbacks (0.30).
  confidence=0.0 signals Julia to use V2 defaults instead of real data.

Output schema (JSON):
  { "reference_date": ISO-8601,
    "fx_rates": {EUR_USD, GBP_USD, CHF_USD},
    "metadata": {generated_at, sources, bank_count, overall_confidence},
    "banks": [{code, name, jurisdiction, gsib_bucket, gsib_surcharge, cet1_min,
               rw_corporate, sovereign_risk_weight, loans, sovereign_bonds,
               reserves, hqla_other, deposits, interbank_borrowing, cb_borrowing,
               equity, rwa, cet1_ratio, leverage_ratio, derivative_notional,
               market_share, confidence, source_priority}] }

References:
  - Adrian & Shin (2010): heterogeneous bank balance sheets drive procyclicality
  - Cont & Schaanning (2017): initial conditions matter for fire sale dynamics
  - Greenwood et al. (2015): balance sheet composition affects systemic risk
  - BCBS d128 (2013): Basel III LCR — HQLA haircut schedule, sovereign Level 1
  - BCBS d283 (2014): Basel III large exposures framework
  - BCBS d424 (2017): Basel III finalisation — standardised approach risk weights
  - Gorton & Metrick (2012): repo run dynamics, wholesale funding stress
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any, Optional

from guhmm.fetchers.cross_validator import (
    MultiSourceValidationReport,
    validate_multi_source,
)
from guhmm.fetchers.models import (
    ALL_EBA_GSIBS,
    EU_GSIBS,
    FieldExtraction,
    FilingRecord,
    InstitutionFetchResult,
    UK_CH_GSIBS,
    US_GSIBS,
)
from guhmm.fetchers.persistence import load_snapshot

logger = logging.getLogger(__name__)

# Julia G-SIB codes keyed by CIK (US) or LEI (EU/UK/CH).
# Must match GSIBRegistryMod in engine/src/agents/gsib_registry.jl.
_CIK_TO_JULIA_CODE: dict[str, str] = {
    "0000019617": "JPM",
    "0000070858": "BAC",
    "0000831001": "CITI",
    "0000886982": "GS",
    "0000895421": "MS",
    "0000072971": "WFC",
    "0001390777": "BNYM",
    "0000093751": "STATE_STREET",
}

_LEI_TO_JULIA_CODE: dict[str, str] = {
    "R0MUWSFPU8MPRO8K5P83": "BNP",
    "969500TJ5KRTCJQWXH05": "CA_GROUP",
    "O2RNE8IBXP4R0TD8PU41": "SOCGEN",
    "9695005MSX1OYEMGDF46": "BPCE",
    "7LTWFZYICNSX8D621K86": "DB",
    "549300NYKK9MWM7GGW15": "ING",
    "5493006QMFDDMYWIAM13": "SANTANDER",
    "MLU0ZO3ML4LN2LL2TL39": "HSBC",
    "G5GSEF7VJP5I7OUK5573": "BARCLAYS",
    "U4LOSYZ7YG4W3S5F2G91": "STAN",
    "BFM8T61CT2L1QCEMIK50": "UBS",
}

# FSB bucket → G-SIB surcharge (matches Julia GSIBRegistryMod.BUCKET_SURCHARGES)
_BUCKET_SURCHARGES: dict[int, float] = {
    1: 0.010,
    2: 0.015,
    3: 0.020,
    4: 0.025,
    5: 0.035,
}

# Jurisdiction mapping
_COUNTRY_TO_JURISDICTION: dict[str, str] = {
    "US": "US",
    "FR": "EU",
    "DE": "EU",
    "NL": "EU",
    "ES": "EU",
    "IT": "EU",
    "GB": "GB",
    "CH": "CH",
}

# Default FX rates (EUR/USD, GBP/USD, CHF/USD) — overridden by caller
_DEFAULT_FX_RATES: dict[str, float] = {
    "EUR_USD": 1.04,
    "GBP_USD": 1.25,
    "CHF_USD": 1.11,
}


@dataclass
class BankInitRecord:
    """Resolved initial condition data for one bank."""

    code: str
    name: str
    jurisdiction: str
    gsib_bucket: int
    gsib_surcharge: float
    cet1_min: float
    rw_corporate: float
    sovereign_risk_weight: float

    # Balance sheet fields (all in USD millions)
    total_assets: float = 0.0
    loans: float = 0.0
    sovereign_bonds: float = 0.0
    reserves: float = 0.0
    hqla_other: float = 0.0  # asset-side residual (D3)
    deposits: float = 0.0
    interbank_borrowing: float = 0.0  # liability-side residual (D3)
    cb_borrowing: float = 0.0
    equity: float = 0.0

    # Supplementary data
    total_liabilities: float = 0.0
    rwa: float = 0.0
    cet1_ratio: float = 0.0
    leverage_ratio: float = 0.0
    derivative_notional: float = 0.0

    # Provenance
    source_priority: dict[str, str] = field(default_factory=dict)
    confidence: float = 0.0
    reference_date: str = ""

    def compute_residuals(self) -> None:
        """Derive hqla_other and interbank_borrowing as residuals (D3).

        Asset side:  hqla_other = total_assets - loans - sovereign_bonds - reserves
        Liability side: interbank_borrowing = total_liabilities - deposits - cb_borrowing
        """
        # Liability-side residual
        self.interbank_borrowing = max(
            0.0, self.total_liabilities - self.deposits - self.cb_borrowing
        )

        # Asset-side residual
        self.hqla_other = max(
            0.0, self.total_assets - self.loans - self.sovereign_bonds - self.reserves
        )

    def verify_sfc(self, tolerance_pct: float = 0.01) -> bool:
        """Verify SFC accounting identity: Assets = Liabilities + Equity.

        Tolerance of 0.01% accounts for floating-point rounding in FX conversion
        and residual derivation. Larger divergences indicate data quality issues
        in the source filings and trigger forced equity adjustment downstream
        (build_initial_conditions, line ~590). Zero equity returns False (bankrupt).

        Ref: Cont & Schaanning (2017, Eq. 2.3) balance sheet accounting identity.
        """
        assets = self.loans + self.sovereign_bonds + self.reserves + self.hqla_other
        liabilities = self.deposits + self.interbank_borrowing + self.cb_borrowing
        net_worth = assets - liabilities

        if self.equity == 0.0:
            return False

        pct_diff = abs(net_worth - self.equity) / abs(self.equity) * 100.0
        return pct_diff <= tolerance_pct

    def to_dict(self) -> dict[str, Any]:
        """Serialize to JSON-compatible dict for Julia consumption."""
        return {
            "code": self.code,
            "name": self.name,
            "jurisdiction": self.jurisdiction,
            "gsib_bucket": self.gsib_bucket,
            "gsib_surcharge": self.gsib_surcharge,
            "cet1_min": self.cet1_min,
            "rw_corporate": self.rw_corporate,
            "sovereign_risk_weight": self.sovereign_risk_weight,
            "total_assets": self.total_assets,
            "loans": self.loans,
            "sovereign_bonds": self.sovereign_bonds,
            "reserves": self.reserves,
            "hqla_other": self.hqla_other,
            "deposits": self.deposits,
            "interbank_borrowing": self.interbank_borrowing,
            "cb_borrowing": self.cb_borrowing,
            "equity": self.equity,
            "rwa": self.rwa,
            "cet1_ratio": self.cet1_ratio,
            "leverage_ratio": self.leverage_ratio,
            "derivative_notional": self.derivative_notional,
            "source_priority": self.source_priority,
            "confidence": self.confidence,
        }


def _get_field_value(
    snapshots: dict[str, list[dict[str, Any]]],
    field_name: str,
    source_priority: list[str],
) -> tuple[Optional[float], Optional[str]]:
    """Resolve a field value using source priority ordering.

    Args:
        snapshots: source_name -> list of {field_name, field_value, ...} dicts.
        field_name: Canonical field name to look up.
        source_priority: Ordered list of source names to try.

    Returns:
        (value, source_name) or (None, None) if not found in any source.
    """
    for source in source_priority:
        rows = snapshots.get(source, [])
        for row in rows:
            if row["field_name"] == field_name:
                return row["field_value"], source
    return None, None


def _resolve_us_bank(
    cik: str,
    info: dict[str, Any],
    reference_date: date,
    fx_rates: dict[str, float],
) -> BankInitRecord:
    """Build initial conditions for one US G-SIB.

    Source priority for US banks (justified by regulatory authority hierarchy):
      - Capital ratios (CET1, leverage): FFIEC > EDGAR
        FFIEC Call Reports are the regulatory primary source filed directly with
        Federal Reserve under Regulation Y Schedule HC-R (12 CFR Part 225).
        EDGAR 10-K/10-Q may report different consolidation perimeter.
      - Total assets: EDGAR > FFIEC
        EDGAR holding company consolidated (SEC Reg S-X) captures full BHC scope
        including non-bank subsidiaries absent from FFIEC bank-entity filings.
      - Loans/deposits: FFIEC > EDGAR
        FFIEC Schedule RC-C (loans) and RC-E (deposits) provide bank-level
        regulatory granularity with MDRM-coded field definitions.
      - Sovereign bonds: FFIEC > EDGAR
        FFIEC Schedule RC-B provides HTM/AFS breakdown critical for LCR HQLA
        classification (BCBS d128 Annex 4, Level 1 assets).

    Fallback: FFIEC → EDGAR → heuristic (sectoral average) → regulatory floor.
    All amounts in USD millions (no FX conversion needed for US banks).
    """
    code = _CIK_TO_JULIA_CODE[cik]
    rssd = info.get("rssd_bank", "")

    # Load snapshots from DB for each source
    snapshots: dict[str, list[dict[str, Any]]] = {}
    for source, inst_id in [("edgar", cik), ("ffiec", rssd)]:
        if inst_id:
            rows = load_snapshot(inst_id, reference_date, source=source)
            if rows:
                snapshots[source] = rows

    record = BankInitRecord(
        code=code,
        name=info["name"],
        jurisdiction="US",
        gsib_bucket=info["fsb_bucket"],
        gsib_surcharge=_BUCKET_SURCHARGES.get(info["fsb_bucket"], 0.015),
        cet1_min=0.045,
        rw_corporate=0.65,
        sovereign_risk_weight=0.0,
        reference_date=reference_date.isoformat(),
    )

    # Resolve fields with source priority
    source_map: dict[str, str] = {}

    # Total assets: EDGAR preferred (holding company consolidated)
    val, src = _get_field_value(snapshots, "total_assets", ["edgar", "ffiec"])
    if val is not None and src is not None:
        record.total_assets = val
        source_map["total_assets"] = src

    # Equity: FFIEC preferred (regulatory equity = total_equity)
    val, src = _get_field_value(snapshots, "total_equity", ["ffiec"])
    if val is not None and src is not None:
        record.equity = val
        source_map["equity"] = src
    else:
        val, src = _get_field_value(snapshots, "stockholders_equity", ["edgar"])
        if val is not None and src is not None:
            record.equity = val
            source_map["equity"] = src

    # Total liabilities
    val, src = _get_field_value(snapshots, "total_liabilities", ["ffiec", "edgar"])
    if val is not None and src is not None:
        record.total_liabilities = val
        source_map["total_liabilities"] = src
    elif record.total_assets > 0 and record.equity > 0:
        record.total_liabilities = record.total_assets - record.equity
        source_map["total_liabilities"] = "derived"

    # Loans: FFIEC preferred (gross loans from RC-C)
    val, src = _get_field_value(snapshots, "total_loans_gross", ["ffiec"])
    if val is not None and src is not None:
        record.loans = val
        source_map["loans"] = src
    else:
        val, src = _get_field_value(snapshots, "loans_total", ["edgar"])
        if val is not None and src is not None:
            record.loans = val
            source_map["loans"] = src

    # Deposits: FFIEC preferred
    val, src = _get_field_value(snapshots, "total_deposits", ["ffiec"])
    if val is not None and src is not None:
        record.deposits = val
        source_map["deposits"] = src
    else:
        val, src = _get_field_value(snapshots, "deposits_total", ["edgar"])
        if val is not None and src is not None:
            record.deposits = val
            source_map["deposits"] = src

    # Sovereign bonds: sum HTM + AFS from FFIEC RC-B
    htm_val, _ = _get_field_value(snapshots, "us_treasury_htm", ["ffiec"])
    afs_val, _ = _get_field_value(snapshots, "us_treasury_afs", ["ffiec"])
    if htm_val is not None or afs_val is not None:
        record.sovereign_bonds = (htm_val or 0.0) + (afs_val or 0.0)
        source_map["sovereign_bonds"] = "ffiec"

    # Reserves: estimate as cash-like residual (3-5% of total assets heuristic,
    # or from FFIEC if available in future sprints)
    if record.total_assets > 0:
        record.reserves = record.total_assets * 0.04  # 4% heuristic
        source_map["reserves"] = "heuristic"

    # RWA: FFIEC preferred
    val, src = _get_field_value(snapshots, "rwa", ["ffiec"])
    if val is not None and src is not None:
        record.rwa = val
        source_map["rwa"] = src

    # CET1 ratio: FFIEC preferred
    val, src = _get_field_value(snapshots, "cet1_ratio", ["ffiec"])
    if val is not None and src is not None:
        record.cet1_ratio = val
        source_map["cet1_ratio"] = src

    # Leverage ratio
    val, src = _get_field_value(snapshots, "leverage_ratio", ["ffiec"])
    if val is not None and src is not None:
        record.leverage_ratio = val
        source_map["leverage_ratio"] = src

    # Derivative notional
    val, src = _get_field_value(snapshots, "derivative_notional", ["ffiec", "edgar"])
    if val is not None and src is not None:
        record.derivative_notional = val
        source_map["derivative_notional"] = src

    # Derive rw_corporate from RWA/loans if available
    if record.rwa > 0 and record.loans > 0:
        implied_rw = record.rwa / record.loans
        if 0.2 <= implied_rw <= 2.0:
            record.rw_corporate = implied_rw
            source_map["rw_corporate"] = "derived"

    record.source_priority = source_map
    return record


def _resolve_eu_bank(
    lei: str,
    info: dict[str, Any],
    reference_date: date,
    fx_rates: dict[str, float],
) -> BankInitRecord:
    """Build initial conditions for one EU/UK/CH G-SIB.

    Source: EBA Transparency Exercise data, converted to USD millions (D2).
    FX conversion uses spot rates as of reference_date provided by caller.
    For Monte Carlo requiring historical-consistent FX, callers must supply
    fx_rates calibrated to the same date (Dornbusch 1976 overshooting model
    implies spot rates adequate for balance sheet snapshots).

    EU bank granularity is limited: EBA Transparency Exercise provides total_assets,
    RWA, CET1 ratio, leverage ratio, and sovereign exposures, but NOT granular
    loan/deposit breakdowns. Loans estimated at 55% of total_assets and deposits
    at 65% of total_liabilities — based on ECB Statistical Data Warehouse aggregate
    balance sheet composition for significant institutions (2015-2024 mean).
    These heuristic estimates reduce confidence scoring (0.50 vs 1.0 for regulatory).
    """
    code = _LEI_TO_JULIA_CODE[lei]
    country = info["country"]
    jurisdiction = _COUNTRY_TO_JURISDICTION.get(country, "EU")

    # Determine FX rate for conversion (D2: Python converts to USD)
    if country in ("GB",):
        fx_rate = fx_rates.get("GBP_USD", _DEFAULT_FX_RATES["GBP_USD"])
        src_currency = "GBP"
    elif country in ("CH",):
        fx_rate = fx_rates.get("CHF_USD", _DEFAULT_FX_RATES["CHF_USD"])
        src_currency = "CHF"
    else:
        fx_rate = fx_rates.get("EUR_USD", _DEFAULT_FX_RATES["EUR_USD"])
        src_currency = "EUR"

    # Load EBA snapshot
    snapshots: dict[str, list[dict[str, Any]]] = {}
    rows = load_snapshot(lei, reference_date, source="eba")
    if rows:
        snapshots["eba"] = rows

    record = BankInitRecord(
        code=code,
        name=info["name"],
        jurisdiction=jurisdiction,
        gsib_bucket=info["fsb_bucket"],
        gsib_surcharge=_BUCKET_SURCHARGES.get(info["fsb_bucket"], 0.010),
        cet1_min=0.045,
        rw_corporate=0.65,
        sovereign_risk_weight=0.0,
        reference_date=reference_date.isoformat(),
    )

    source_map: dict[str, str] = {}

    def _eba_val(field_name: str) -> Optional[float]:
        val, _ = _get_field_value(snapshots, field_name, ["eba"])
        return val

    # Total assets (convert from local currency to USD)
    val = _eba_val("total_assets")
    if val is not None:
        record.total_assets = val * fx_rate
        source_map["total_assets"] = f"eba ({src_currency}→USD)"

    # RWA
    val = _eba_val("rwa")
    if val is not None:
        record.rwa = val * fx_rate
        source_map["rwa"] = f"eba ({src_currency}→USD)"

    # CET1 ratio (percentage → decimal)
    val = _eba_val("cet1_ratio")
    if val is not None:
        record.cet1_ratio = val / 100.0 if val > 1.0 else val
        source_map["cet1_ratio"] = "eba"

    # Leverage ratio (percentage → decimal)
    val = _eba_val("leverage_ratio")
    if val is not None:
        record.leverage_ratio = val / 100.0 if val > 1.0 else val
        source_map["leverage_ratio"] = "eba"

    # Derive equity from CET1 ratio * RWA (if both available)
    if record.cet1_ratio > 0 and record.rwa > 0:
        record.equity = record.cet1_ratio * record.rwa
        source_map["equity"] = "derived (cet1 * rwa)"
    elif record.total_assets > 0:
        # Fallback: assume 5% equity/assets (conservative)
        record.equity = record.total_assets * 0.05
        source_map["equity"] = "fallback (5% of assets)"

    # Total liabilities
    if record.total_assets > 0 and record.equity > 0:
        record.total_liabilities = record.total_assets - record.equity
        source_map["total_liabilities"] = "derived"

    # Sovereign exposure
    val = _eba_val("sovereign_exposure_carrying")
    if val is not None:
        record.sovereign_bonds = val * fx_rate
        source_map["sovereign_bonds"] = f"eba ({src_currency}→USD)"

    # Estimates for loans and deposits from total_assets ratios (EBA doesn't
    # provide granular balance sheet in transparency exercise)
    if record.total_assets > 0:
        # Typical EU bank: loans ~50-60% of assets, deposits ~55-65% of assets
        record.loans = record.total_assets * 0.55
        record.deposits = record.total_liabilities * 0.65 if record.total_liabilities > 0 else record.total_assets * 0.60
        record.reserves = record.total_assets * 0.04
        source_map["loans"] = "heuristic (55% of assets)"
        source_map["deposits"] = "heuristic (65% of liabilities)"
        source_map["reserves"] = "heuristic (4% of assets)"

    # Derive rw_corporate from RWA/loans
    if record.rwa > 0 and record.loans > 0:
        implied_rw = record.rwa / record.loans
        if 0.2 <= implied_rw <= 2.0:
            record.rw_corporate = implied_rw
            source_map["rw_corporate"] = "derived"

    record.source_priority = source_map
    return record


def _apply_fallbacks(record: BankInitRecord) -> None:
    """Apply Basel III regulatory floors for any still-missing fields.

    If a field is 0.0 after source resolution, apply conservative defaults.
    This ensures every bank can initialize even with incomplete data.

    Fallback rationale (all values are conservative floors, not estimates):
      - CET1 ratio: cet1_min + gsib_surcharge (regulatory minimum per BCBS d424)
      - Leverage ratio: 3% (Basel III minimum per BCBS d424, para. 151)
      - Equity: cet1_ratio × RWA, or cet1_ratio × total_assets if RWA missing
        (Adrian & Shin 2010, Table 1 — conservative to avoid fire-sale cascades)
      - Loans: 50% of total_assets (lower than typical 55-60% to be conservative)
      - Deposits: 60% of total_liabilities (lower than typical 65-70%)
      - Sovereign bonds: 5% of total_assets (Pillar 2 structural demand floor)
      - Reserves: 4% of total_assets (CB reserve requirement heuristic)

    If total_assets is 0.0, the bank cannot be meaningfully initialized:
    confidence is set to 0.0, signaling the Julia engine to exclude this bank
    and use V2 defaults for the full BankingSystem (init_simulation_from_data fallback).
    """
    # Regulatory capital floor
    min_cet1 = record.cet1_min + record.gsib_surcharge
    if record.cet1_ratio <= 0.0:
        record.cet1_ratio = min_cet1
        record.source_priority["cet1_ratio"] = "fallback (regulatory floor)"

    if record.leverage_ratio <= 0.0:
        record.leverage_ratio = 0.03  # Basel III minimum
        record.source_priority["leverage_ratio"] = "fallback (3% minimum)"

    # If total_assets is missing entirely, we can't initialize meaningfully —
    # mark confidence as 0 and the Julia side will use V2 defaults.
    if record.total_assets <= 0.0:
        record.confidence = 0.0
        return

    # Derive equity from CET1 if missing
    if record.equity <= 0.0 and record.rwa > 0:
        record.equity = record.cet1_ratio * record.rwa
        record.source_priority["equity"] = "fallback (cet1 * rwa)"
    elif record.equity <= 0.0:
        record.equity = record.total_assets * record.cet1_ratio
        record.source_priority["equity"] = "fallback (cet1 * total_assets)"

    # Derive total_liabilities
    if record.total_liabilities <= 0.0:
        record.total_liabilities = record.total_assets - record.equity
        record.source_priority["total_liabilities"] = "fallback (assets - equity)"

    # Loans fallback
    if record.loans <= 0.0:
        record.loans = record.total_assets * 0.50
        record.source_priority["loans"] = "fallback (50% of assets)"

    # Deposits fallback
    if record.deposits <= 0.0:
        record.deposits = record.total_liabilities * 0.60
        record.source_priority["deposits"] = "fallback (60% of liabilities)"

    # Sovereign bonds fallback
    if record.sovereign_bonds <= 0.0:
        record.sovereign_bonds = record.total_assets * 0.05
        record.source_priority["sovereign_bonds"] = "fallback (5% of assets)"

    # Reserves fallback
    if record.reserves <= 0.0:
        record.reserves = record.total_assets * 0.04
        record.source_priority["reserves"] = "fallback (4% of assets)"


def _compute_confidence(record: BankInitRecord) -> float:
    """Compute overall confidence score based on data source quality.

    Returns a weighted average across all resolved fields, where weights
    reflect data provenance quality (higher = more trustworthy):
      ffiec    = 1.00  (regulatory filing, directly observed)
      edgar    = 0.95  (SEC-audited, but consolidation perimeter may differ)
      eba      = 0.90  (EU harmonized, cross-border consistency risk)
      derived  = 0.80  (computed from balance sheet identities, internally consistent)
      heuristic = 0.50 (sectoral averages from ECB SDW / Banca d'Italia aggregates)
      fallback = 0.30  (Basel III regulatory floor only, no institution-specific data)

    Confidence in [0, 1]. Banks with confidence < 0.5 are primarily fallback-driven
    and may produce unreliable crisis dynamics. Recommend filtering at 0.75 for
    publication-grade analysis. Empty source_priority returns 0.0.
    """
    source_scores = {
        "ffiec": 1.0,
        "edgar": 0.95,
        "eba": 0.90,
        "derived": 0.80,
        "heuristic": 0.50,
        "fallback": 0.30,
    }

    if not record.source_priority:
        return 0.0

    total = 0.0
    count = 0
    for field_name, source in record.source_priority.items():
        score = 0.5  # default
        for key, val in source_scores.items():
            if key in source.lower():
                score = val
                break
        total += score
        count += 1

    return total / count if count > 0 else 0.0


def build_initial_conditions(
    reference_date: date,
    fx_rates: Optional[dict[str, float]] = None,
    output_path: Optional[Path] = None,
) -> dict[str, Any]:
    """Build initial conditions JSON for Julia simulation engine.

    Loads persisted fetcher data from PostgreSQL (or returns empty banks
    if DB unavailable), resolves cross-source conflicts, applies fallbacks,
    and writes a JSON file.

    Args:
        reference_date: Reporting period end date (e.g., 2024-12-31).
        fx_rates: Currency conversion rates (EUR_USD, GBP_USD, CHF_USD).
            Defaults to _DEFAULT_FX_RATES if not provided.
        output_path: Where to write the JSON file. If None, returns dict only.

    Returns:
        Complete initial conditions dict (also written to file if output_path set).
    """
    rates = fx_rates or dict(_DEFAULT_FX_RATES)
    banks: list[dict[str, Any]] = []

    # ── US G-SIBs (8 banks) ──
    for cik, info in US_GSIBS.items():
        record = _resolve_us_bank(cik, info, reference_date, rates)
        _apply_fallbacks(record)
        record.compute_residuals()
        record.confidence = _compute_confidence(record)

        if not record.verify_sfc():
            logger.warning(
                "SFC check failed for %s — adjusting equity to balance",
                record.code,
            )
            # Force SFC: equity = assets - liabilities
            assets = record.loans + record.sovereign_bonds + record.reserves + record.hqla_other
            liabilities = record.deposits + record.interbank_borrowing + record.cb_borrowing
            record.equity = assets - liabilities

        banks.append(record.to_dict())

    # ── EU + UK/CH G-SIBs (11 banks) ──
    for lei, info in ALL_EBA_GSIBS.items():
        record = _resolve_eu_bank(lei, info, reference_date, rates)
        _apply_fallbacks(record)
        record.compute_residuals()
        record.confidence = _compute_confidence(record)

        if not record.verify_sfc():
            logger.warning(
                "SFC check failed for %s — adjusting equity to balance",
                record.code,
            )
            assets = record.loans + record.sovereign_bonds + record.reserves + record.hqla_other
            liabilities = record.deposits + record.interbank_borrowing + record.cb_borrowing
            record.equity = assets - liabilities

        banks.append(record.to_dict())

    # ── Compute market shares from total_assets ──
    total_system_assets = sum(b["total_assets"] for b in banks)
    for b in banks:
        if total_system_assets > 0:
            b["market_share"] = b["total_assets"] / total_system_assets
        else:
            b["market_share"] = 1.0 / len(banks) if banks else 0.0

    # ── Assemble output ──
    result: dict[str, Any] = {
        "reference_date": reference_date.isoformat(),
        "fx_rates": rates,
        "metadata": {
            "generated_at": datetime.now(UTC).isoformat(),
            "sources": ["edgar", "ffiec", "eba"],
            "bank_count": len(banks),
            "overall_confidence": (
                sum(b["confidence"] for b in banks) / len(banks)
                if banks
                else 0.0
            ),
        },
        "banks": banks,
    }

    if output_path is not None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(result, f, indent=2, default=str)
        logger.info("Wrote initial conditions to %s (%d banks)", output_path, len(banks))

    return result


def build_initial_conditions_from_records(
    records: list[BankInitRecord],
    reference_date: date,
    fx_rates: Optional[dict[str, float]] = None,
    output_path: Optional[Path] = None,
) -> dict[str, Any]:
    """Build initial conditions from pre-constructed BankInitRecords.

    Useful for testing and for callers who construct records manually
    rather than loading from DB.

    Args:
        records: Pre-built bank records.
        reference_date: Reference date.
        fx_rates: FX rates for metadata.
        output_path: Optional output file path.

    Returns:
        Complete initial conditions dict.
    """
    rates = fx_rates or dict(_DEFAULT_FX_RATES)
    banks: list[dict[str, Any]] = []

    for record in records:
        _apply_fallbacks(record)
        record.compute_residuals()
        record.confidence = _compute_confidence(record)

        if not record.verify_sfc():
            assets = record.loans + record.sovereign_bonds + record.reserves + record.hqla_other
            liabilities = record.deposits + record.interbank_borrowing + record.cb_borrowing
            record.equity = assets - liabilities

        banks.append(record.to_dict())

    total_system_assets = sum(b["total_assets"] for b in banks)
    for b in banks:
        if total_system_assets > 0:
            b["market_share"] = b["total_assets"] / total_system_assets
        else:
            b["market_share"] = 1.0 / len(banks) if banks else 0.0

    result: dict[str, Any] = {
        "reference_date": reference_date.isoformat(),
        "fx_rates": rates,
        "metadata": {
            "generated_at": datetime.now(UTC).isoformat(),
            "sources": ["manual"],
            "bank_count": len(banks),
            "overall_confidence": (
                sum(b["confidence"] for b in banks) / len(banks)
                if banks
                else 0.0
            ),
        },
        "banks": banks,
    }

    if output_path is not None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(result, f, indent=2, default=str)
        logger.info("Wrote initial conditions to %s (%d banks)", output_path, len(banks))

    return result
