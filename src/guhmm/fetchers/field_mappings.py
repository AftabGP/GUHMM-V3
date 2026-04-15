"""XBRL concept → V3 field_dictionary mapping table — Sprint 50.

Maps US-GAAP XBRL concepts to canonical GUHMM field names.
Two tiers:
  Tier 1: Core financial statements via edgartools get_financials()
  Tier 2: Granular XBRL facts via edgartools get_facts()

Regulatory capital fields (CET1, RWA, LCR) are NOT in standard US-GAAP XBRL.
Deferred to Sprint 51 (FFIEC Call Reports with standardized MDRM codes).

References:
  - Zhu & Wu (2014): ~21% custom XBRL extensions in SEC filings
  - US-GAAP 2024 Taxonomy: https://xbrl.us/xbrl-taxonomy/
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class FieldMapping:
    """Mapping from XBRL concept to canonical V3 field."""

    field_name: str  # Canonical name in field_dictionary
    xbrl_concept: str  # US-GAAP XBRL concept (empty for non-XBRL sources)
    display_name: str  # Human-readable label
    category: str  # 'capital', 'assets', 'liabilities', 'income', 'risk'
    unit: str  # Default unit: 'usd_mn', 'ratio', 'pct', 'count'
    tier: int  # 1 = core financials, 2 = granular facts, 3 = supplementary
    default_confidence: float  # Expected extraction confidence
    extraction_source: str  # 'balance_sheet', 'income_statement', 'facts', 'ffiec_bulk', 'eba_csv'
    alternative_concepts: tuple[str, ...] = ()  # Fallback XBRL concepts
    julia_field: Optional[str] = None  # Corresponding Julia agent field
    mdrm_code: Optional[str] = None  # FFIEC MDRM code (Sprint 51)
    ffiec_schedule: Optional[str] = None  # FFIEC schedule name (RC, RC-R, RC-B, etc.)
    eba_template: Optional[str] = None  # EBA COREP/FINREP template (C 01.00, F 01.01, etc.)
    eba_csv_file: Optional[str] = None  # EBA CSV file (tr_oth, tr_sov, tr_cre, tr_mrk)


# ── Tier 1: Core financial statement fields (get_financials) ──────

TIER_1_MAPPINGS: list[FieldMapping] = [
    FieldMapping(
        field_name="total_assets",
        xbrl_concept="us-gaap:Assets",
        display_name="Total Assets",
        category="assets",
        unit="usd_mn",
        tier=1,
        default_confidence=1.0,
        extraction_source="balance_sheet",
    ),
    FieldMapping(
        field_name="total_liabilities",
        xbrl_concept="us-gaap:Liabilities",
        display_name="Total Liabilities",
        category="liabilities",
        unit="usd_mn",
        tier=1,
        default_confidence=1.0,
        extraction_source="balance_sheet",
    ),
    FieldMapping(
        field_name="stockholders_equity",
        xbrl_concept="us-gaap:StockholdersEquity",
        display_name="Stockholders Equity",
        category="capital",
        unit="usd_mn",
        tier=1,
        default_confidence=1.0,
        extraction_source="balance_sheet",
        alternative_concepts=(
            "us-gaap:StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest",
        ),
        julia_field="equity",
    ),
    FieldMapping(
        field_name="loans_total",
        xbrl_concept="us-gaap:LoansAndLeasesReceivableNetReportedAmount",
        display_name="Total Loans",
        category="assets",
        unit="usd_mn",
        tier=1,
        default_confidence=0.9,
        extraction_source="balance_sheet",
        alternative_concepts=(
            "us-gaap:LoansAndLeasesReceivableNetOfDeferredIncome",
            "us-gaap:NotesReceivableNet",
        ),
        julia_field="loans",
    ),
    FieldMapping(
        field_name="deposits_total",
        xbrl_concept="us-gaap:Deposits",
        display_name="Total Deposits",
        category="liabilities",
        unit="usd_mn",
        tier=1,
        default_confidence=0.9,
        extraction_source="balance_sheet",
        julia_field="deposits",
    ),
    FieldMapping(
        field_name="net_income",
        xbrl_concept="us-gaap:NetIncomeLoss",
        display_name="Net Income",
        category="income",
        unit="usd_mn",
        tier=1,
        default_confidence=1.0,
        extraction_source="income_statement",
    ),
    FieldMapping(
        field_name="interest_income",
        xbrl_concept="us-gaap:InterestAndDividendIncomeOperating",
        display_name="Interest Income",
        category="income",
        unit="usd_mn",
        tier=1,
        default_confidence=0.9,
        extraction_source="income_statement",
        alternative_concepts=("us-gaap:InterestIncomeExpenseNet",),
    ),
    FieldMapping(
        field_name="interest_expense",
        xbrl_concept="us-gaap:InterestExpense",
        display_name="Interest Expense",
        category="income",
        unit="usd_mn",
        tier=1,
        default_confidence=0.9,
        extraction_source="income_statement",
    ),
]

# ── Tier 2: Granular XBRL facts (get_facts) ──────────────────────

TIER_2_MAPPINGS: list[FieldMapping] = [
    FieldMapping(
        field_name="trading_assets",
        xbrl_concept="us-gaap:TradingSecurities",
        display_name="Trading Assets",
        category="assets",
        unit="usd_mn",
        tier=2,
        default_confidence=0.8,
        extraction_source="facts",
        alternative_concepts=(
            "us-gaap:TradingAccountAssets",
            "us-gaap:TradingSecuritiesDebt",
        ),
    ),
    FieldMapping(
        field_name="repo_assets",
        xbrl_concept="us-gaap:SecuritiesPurchasedUnderAgreementsToResell",
        display_name="Repo Assets",
        category="assets",
        unit="usd_mn",
        tier=2,
        default_confidence=0.8,
        extraction_source="facts",
        alternative_concepts=(
            "us-gaap:FederalFundsSoldAndSecuritiesPurchasedUnderAgreementsToResell",
        ),
    ),
    FieldMapping(
        field_name="repo_liabilities",
        xbrl_concept="us-gaap:SecuritiesSoldUnderAgreementsToRepurchase",
        display_name="Repo Liabilities",
        category="liabilities",
        unit="usd_mn",
        tier=2,
        default_confidence=0.8,
        extraction_source="facts",
        alternative_concepts=(
            "us-gaap:FederalFundsPurchasedAndSecuritiesSoldUnderAgreementsToRepurchase",
        ),
    ),
    FieldMapping(
        field_name="derivative_notional",
        xbrl_concept="us-gaap:DerivativeNotionalAmount",
        display_name="Derivative Notional",
        category="risk",
        unit="usd_mn",
        tier=2,
        default_confidence=0.7,
        extraction_source="facts",
        alternative_concepts=(
            "us-gaap:NotionalAmountOfDerivatives",
            "us-gaap:DerivativeAssetNotionalAmount",
        ),
    ),
]

# ── Combined mapping registry ─────────────────────────────────────

ALL_MAPPINGS: list[FieldMapping] = TIER_1_MAPPINGS + TIER_2_MAPPINGS

MAPPING_BY_FIELD: dict[str, FieldMapping] = {m.field_name: m for m in ALL_MAPPINGS}

MAPPING_BY_CONCEPT: dict[str, FieldMapping] = {m.xbrl_concept: m for m in ALL_MAPPINGS}


def get_mapping(field_name: str) -> Optional[FieldMapping]:
    """Look up mapping by canonical field name."""
    return MAPPING_BY_FIELD.get(field_name)


def get_all_xbrl_concepts() -> list[str]:
    """Return all XBRL concepts (primary + alternatives) we attempt to extract."""
    concepts: list[str] = []
    for m in ALL_MAPPINGS:
        concepts.append(m.xbrl_concept)
        concepts.extend(m.alternative_concepts)
    return concepts


# ── FFIEC Call Report mappings (Sprint 51) ───────────────────────
# MDRM = Micro Data Reference Manual (Federal Reserve).
# RCFD = consolidated (foreign + domestic), RCON = domestic only.
# Capital ratios stored as DECIMAL FRACTIONS (0.125 = 12.5%).
# Dollar amounts in THOUSANDS (divide by 1000 for millions).
# References:
#   - Kashyap & Stein (2000): Call Report panel extraction gold standard
#   - Den Haan (2006): RCFD/RCON mapping manual
#   - FDIC Schedule RC-R Part I instructions (2024)

FFIEC_MAPPINGS: list[FieldMapping] = [
    # ── Schedule RC: Balance Sheet ──
    FieldMapping(
        field_name="total_assets",
        xbrl_concept="",
        display_name="Total Assets",
        category="assets",
        unit="usd_mn",
        tier=1,
        default_confidence=1.0,
        extraction_source="ffiec_bulk",
        mdrm_code="RCFD2170",
        ffiec_schedule="RC",
    ),
    FieldMapping(
        field_name="total_liabilities",
        xbrl_concept="",
        display_name="Total Liabilities",
        category="liabilities",
        unit="usd_mn",
        tier=1,
        default_confidence=1.0,
        extraction_source="ffiec_bulk",
        mdrm_code="RCFD2948",
        ffiec_schedule="RC",
    ),
    FieldMapping(
        field_name="total_equity",
        xbrl_concept="",
        display_name="Total Bank Equity Capital",
        category="capital",
        unit="usd_mn",
        tier=1,
        default_confidence=1.0,
        extraction_source="ffiec_bulk",
        mdrm_code="RCFD3210",
        ffiec_schedule="RC",
        julia_field="equity",
    ),
    # ── Schedule RC-R Part I: Regulatory Capital ──
    FieldMapping(
        field_name="cet1_capital",
        xbrl_concept="",
        display_name="CET1 Capital",
        category="capital",
        unit="usd_mn",
        tier=1,
        default_confidence=1.0,
        extraction_source="ffiec_bulk",
        mdrm_code="RCFAP742",
        ffiec_schedule="RC-R",
    ),
    FieldMapping(
        field_name="cet1_ratio",
        xbrl_concept="",
        display_name="CET1 Capital Ratio",
        category="capital",
        unit="ratio",
        tier=1,
        default_confidence=1.0,
        extraction_source="ffiec_bulk",
        mdrm_code="RCON7273",
        ffiec_schedule="RC-R",
        julia_field="cet1_ratio",
    ),
    FieldMapping(
        field_name="tier1_capital",
        xbrl_concept="",
        display_name="Tier 1 Capital",
        category="capital",
        unit="usd_mn",
        tier=1,
        default_confidence=1.0,
        extraction_source="ffiec_bulk",
        mdrm_code="RCFAP794",
        ffiec_schedule="RC-R",
    ),
    FieldMapping(
        field_name="tier1_ratio",
        xbrl_concept="",
        display_name="Tier 1 Capital Ratio",
        category="capital",
        unit="ratio",
        tier=1,
        default_confidence=1.0,
        extraction_source="ffiec_bulk",
        mdrm_code="RCON7274",
        ffiec_schedule="RC-R",
    ),
    FieldMapping(
        field_name="total_capital",
        xbrl_concept="",
        display_name="Total Regulatory Capital",
        category="capital",
        unit="usd_mn",
        tier=1,
        default_confidence=1.0,
        extraction_source="ffiec_bulk",
        mdrm_code="RCFAP795",
        ffiec_schedule="RC-R",
    ),
    FieldMapping(
        field_name="total_capital_ratio",
        xbrl_concept="",
        display_name="Total Capital Ratio",
        category="capital",
        unit="ratio",
        tier=1,
        default_confidence=1.0,
        extraction_source="ffiec_bulk",
        mdrm_code="RCON7275",
        ffiec_schedule="RC-R",
    ),
    FieldMapping(
        field_name="rwa",
        xbrl_concept="",
        display_name="Total Risk-Weighted Assets",
        category="capital",
        unit="usd_mn",
        tier=1,
        default_confidence=1.0,
        extraction_source="ffiec_bulk",
        mdrm_code="RCFAA223",
        ffiec_schedule="RC-R",
        julia_field="risk_weighted_assets",
    ),
    FieldMapping(
        field_name="leverage_ratio",
        xbrl_concept="",
        display_name="Tier 1 Leverage Ratio",
        category="capital",
        unit="ratio",
        tier=1,
        default_confidence=1.0,
        extraction_source="ffiec_bulk",
        mdrm_code="RCON7204",
        ffiec_schedule="RC-R",
    ),
    # ── Schedule RC-C: Loans ──
    FieldMapping(
        field_name="total_loans_gross",
        xbrl_concept="",
        display_name="Total Loans and Leases (Gross)",
        category="assets",
        unit="usd_mn",
        tier=2,
        default_confidence=0.95,
        extraction_source="ffiec_bulk",
        mdrm_code="RCFD2122",
        ffiec_schedule="RC-C",
        julia_field="loans",
    ),
    FieldMapping(
        field_name="total_loans_net",
        xbrl_concept="",
        display_name="Total Loans and Leases (Net)",
        category="assets",
        unit="usd_mn",
        tier=2,
        default_confidence=0.95,
        extraction_source="ffiec_bulk",
        mdrm_code="RCFD2125",
        ffiec_schedule="RC-C",
    ),
    # ── Schedule RC-E: Deposits ──
    FieldMapping(
        field_name="total_deposits",
        xbrl_concept="",
        display_name="Total Deposits (Consolidated)",
        category="liabilities",
        unit="usd_mn",
        tier=2,
        default_confidence=0.95,
        extraction_source="ffiec_bulk",
        mdrm_code="RCFD2200",
        ffiec_schedule="RC-E",
        julia_field="deposits",
    ),
    # ── Schedule RI: Income Statement ──
    FieldMapping(
        field_name="net_income",
        xbrl_concept="",
        display_name="Net Income",
        category="income",
        unit="usd_mn",
        tier=2,
        default_confidence=0.95,
        extraction_source="ffiec_bulk",
        mdrm_code="RIAD4340",
        ffiec_schedule="RI",
    ),
    # ── Schedule RC: Trading Assets ──
    FieldMapping(
        field_name="trading_assets",
        xbrl_concept="",
        display_name="Trading Account Assets",
        category="assets",
        unit="usd_mn",
        tier=2,
        default_confidence=0.9,
        extraction_source="ffiec_bulk",
        mdrm_code="RCFD3545",
        ffiec_schedule="RC",
    ),
    # ── Schedule RC-B: Securities (Sovereign Holdings) ──
    FieldMapping(
        field_name="us_treasury_htm",
        xbrl_concept="",
        display_name="US Treasury Securities (HTM Amortized Cost)",
        category="assets",
        unit="usd_mn",
        tier=2,
        default_confidence=0.9,
        extraction_source="ffiec_bulk",
        mdrm_code="RCFD0211",
        ffiec_schedule="RC-B",
        julia_field="sovereign_bonds",
    ),
    FieldMapping(
        field_name="us_treasury_afs",
        xbrl_concept="",
        display_name="US Treasury Securities (AFS Fair Value)",
        category="assets",
        unit="usd_mn",
        tier=2,
        default_confidence=0.9,
        extraction_source="ffiec_bulk",
        mdrm_code="RCFD1287",
        ffiec_schedule="RC-B",
    ),
    FieldMapping(
        field_name="total_securities_htm",
        xbrl_concept="",
        display_name="Total HTM Securities (Amortized Cost)",
        category="assets",
        unit="usd_mn",
        tier=2,
        default_confidence=0.9,
        extraction_source="ffiec_bulk",
        mdrm_code="RCFD1754",
        ffiec_schedule="RC-B",
    ),
    FieldMapping(
        field_name="total_securities_afs",
        xbrl_concept="",
        display_name="Total AFS Securities (Fair Value)",
        category="assets",
        unit="usd_mn",
        tier=2,
        default_confidence=0.9,
        extraction_source="ffiec_bulk",
        mdrm_code="RCFD1773",
        ffiec_schedule="RC-B",
    ),
    # ── Schedule RC-L: Derivatives ──
    FieldMapping(
        field_name="derivative_notional",
        xbrl_concept="",
        display_name="Derivative Notional Amount",
        category="risk",
        unit="usd_mn",
        tier=3,
        default_confidence=0.85,
        extraction_source="ffiec_bulk",
        mdrm_code="RCFDA126",
        ffiec_schedule="RC-L",
    ),
]

# ── EBA Transparency Exercise mappings (Sprint 51) ──────────────
# EBA publishes 4 CSV files per exercise year: tr_oth, tr_sov, tr_cre, tr_mrk.
# Capital ratios in PERCENTAGE format (12.5 = 12.5%).
# Dollar amounts in MILLIONS of reporting currency (EUR for most).
# References:
#   - Poledna et al. (2019): ABM calibrated to 286 EU banks using EBA data
#   - ECB BEAST model WP 2469 (2020): stress test calibrated to EBA data
#   - EBA Staff Paper No. 21 (2025): distress prediction from TE data

EBA_MAPPINGS: list[FieldMapping] = [
    # ── tr_oth.csv: Capital, leverage, P&L ──
    FieldMapping(
        field_name="cet1_ratio",
        xbrl_concept="",
        display_name="CET1 Ratio",
        category="capital",
        unit="pct",
        tier=1,
        default_confidence=1.0,
        extraction_source="eba_csv",
        eba_template="C 03.00",
        eba_csv_file="tr_oth",
    ),
    FieldMapping(
        field_name="tier1_ratio",
        xbrl_concept="",
        display_name="Tier 1 Ratio",
        category="capital",
        unit="pct",
        tier=1,
        default_confidence=1.0,
        extraction_source="eba_csv",
        eba_template="C 03.00",
        eba_csv_file="tr_oth",
    ),
    FieldMapping(
        field_name="total_capital_ratio",
        xbrl_concept="",
        display_name="Total Capital Ratio",
        category="capital",
        unit="pct",
        tier=1,
        default_confidence=1.0,
        extraction_source="eba_csv",
        eba_template="C 03.00",
        eba_csv_file="tr_oth",
    ),
    FieldMapping(
        field_name="rwa",
        xbrl_concept="",
        display_name="Total Risk Exposure Amount",
        category="capital",
        unit="eur_mn",
        tier=1,
        default_confidence=1.0,
        extraction_source="eba_csv",
        eba_template="C 02.00",
        eba_csv_file="tr_oth",
    ),
    FieldMapping(
        field_name="leverage_ratio",
        xbrl_concept="",
        display_name="Leverage Ratio",
        category="capital",
        unit="pct",
        tier=1,
        default_confidence=1.0,
        extraction_source="eba_csv",
        eba_template="C 47.00",
        eba_csv_file="tr_oth",
    ),
    FieldMapping(
        field_name="total_assets",
        xbrl_concept="",
        display_name="Total Assets",
        category="assets",
        unit="eur_mn",
        tier=1,
        default_confidence=1.0,
        extraction_source="eba_csv",
        eba_template="F 01.01",
        eba_csv_file="tr_oth",
    ),
    FieldMapping(
        field_name="cet1_capital",
        xbrl_concept="",
        display_name="CET1 Capital",
        category="capital",
        unit="eur_mn",
        tier=2,
        default_confidence=0.95,
        extraction_source="eba_csv",
        eba_template="C 01.00",
        eba_csv_file="tr_oth",
    ),
    FieldMapping(
        field_name="total_own_funds",
        xbrl_concept="",
        display_name="Total Own Funds",
        category="capital",
        unit="eur_mn",
        tier=2,
        default_confidence=0.95,
        extraction_source="eba_csv",
        eba_template="C 01.00",
        eba_csv_file="tr_oth",
    ),
    FieldMapping(
        field_name="rwa_credit",
        xbrl_concept="",
        display_name="Credit Risk RWA",
        category="capital",
        unit="eur_mn",
        tier=2,
        default_confidence=0.9,
        extraction_source="eba_csv",
        eba_template="C 02.00",
        eba_csv_file="tr_oth",
    ),
    FieldMapping(
        field_name="rwa_market",
        xbrl_concept="",
        display_name="Market Risk RWA",
        category="capital",
        unit="eur_mn",
        tier=2,
        default_confidence=0.9,
        extraction_source="eba_csv",
        eba_template="C 02.00",
        eba_csv_file="tr_oth",
    ),
    FieldMapping(
        field_name="net_income",
        xbrl_concept="",
        display_name="Net Income",
        category="income",
        unit="eur_mn",
        tier=2,
        default_confidence=0.9,
        extraction_source="eba_csv",
        eba_template="F 02.00",
        eba_csv_file="tr_oth",
    ),
    FieldMapping(
        field_name="npl_ratio",
        xbrl_concept="",
        display_name="Non-Performing Loans Ratio",
        category="risk",
        unit="pct",
        tier=2,
        default_confidence=0.9,
        extraction_source="eba_csv",
        eba_template="F 18.00",
        eba_csv_file="tr_oth",
    ),
    # ── tr_sov.csv: Sovereign exposures by counterparty country ──
    FieldMapping(
        field_name="sovereign_exposure_carrying",
        xbrl_concept="",
        display_name="Sovereign Exposure (Carrying Amount)",
        category="assets",
        unit="eur_mn",
        tier=2,
        default_confidence=0.9,
        extraction_source="eba_csv",
        eba_template="sovereign",
        eba_csv_file="tr_sov",
    ),
    FieldMapping(
        field_name="sovereign_exposure_net",
        xbrl_concept="",
        display_name="Sovereign Exposure (Net Direct Position)",
        category="assets",
        unit="eur_mn",
        tier=2,
        default_confidence=0.9,
        extraction_source="eba_csv",
        eba_template="sovereign",
        eba_csv_file="tr_sov",
    ),
    FieldMapping(
        field_name="sovereign_exposure_rwa",
        xbrl_concept="",
        display_name="Sovereign Exposure (Risk Exposure Amount)",
        category="risk",
        unit="eur_mn",
        tier=2,
        default_confidence=0.9,
        extraction_source="eba_csv",
        eba_template="sovereign",
        eba_csv_file="tr_sov",
    ),
]


# ── Deferred fields documentation (Sprint 50) ─────────────────────
# These fields were deferred from EDGAR XBRL to FFIEC Call Reports.
# Now implemented via FFIEC_MAPPINGS above. Kept for backward
# compatibility with existing tests.

DEFERRED_FIELDS: dict[str, str] = {
    "cet1_ratio": "RCON7273",
    "rwa": "RCFAA223",
    "leverage_ratio": "RCON7204",
    "lcr": "N/A — LCR not in Call Reports, separate FR 2052a",
    "sovereign_holdings": "Schedule RC-B item 2 (US Treasury + agencies)",
}


# ── Fed DFAST Stress Test mappings (Sprint 52) ────────────────────
# DFAST results published annually as Excel workbooks.
# Values are in PERCENT for ratios, USD BILLIONS for dollar amounts.
# Key use: validation benchmark for GUHMM crisis simulations.
# References:
#   - Hirtle & Lehnert (2015): DFAST field-by-field data availability catalog
#   - Guerrieri & Welch (2024): model-implied capital depletion vs DFAST
#   - Flannery, Hirtle & Kovner (2017): extracting bank-level CET1 from workbooks

DFAST_MAPPINGS: list[FieldMapping] = [
    FieldMapping(
        field_name="dfast_starting_cet1",
        xbrl_concept="",
        display_name="DFAST Starting CET1 Ratio",
        category="capital",
        unit="pct",
        tier=1,
        default_confidence=1.0,
        extraction_source="dfast_excel",
    ),
    FieldMapping(
        field_name="dfast_min_cet1",
        xbrl_concept="",
        display_name="DFAST Minimum CET1 Ratio (Severely Adverse)",
        category="capital",
        unit="pct",
        tier=1,
        default_confidence=1.0,
        extraction_source="dfast_excel",
    ),
    FieldMapping(
        field_name="dfast_ending_cet1",
        xbrl_concept="",
        display_name="DFAST Ending CET1 Ratio",
        category="capital",
        unit="pct",
        tier=1,
        default_confidence=1.0,
        extraction_source="dfast_excel",
    ),
    FieldMapping(
        field_name="dfast_ppnr",
        xbrl_concept="",
        display_name="DFAST Cumulative PPNR",
        category="income",
        unit="usd_bn",
        tier=1,
        default_confidence=0.95,
        extraction_source="dfast_excel",
    ),
    FieldMapping(
        field_name="dfast_loan_losses_total",
        xbrl_concept="",
        display_name="DFAST Total Projected Loan Losses",
        category="risk",
        unit="usd_bn",
        tier=1,
        default_confidence=0.95,
        extraction_source="dfast_excel",
    ),
    FieldMapping(
        field_name="dfast_loan_losses_cre",
        xbrl_concept="",
        display_name="DFAST CRE Loan Losses",
        category="risk",
        unit="usd_bn",
        tier=2,
        default_confidence=0.9,
        extraction_source="dfast_excel",
    ),
    FieldMapping(
        field_name="dfast_loan_losses_residential",
        xbrl_concept="",
        display_name="DFAST Residential Mortgage Losses",
        category="risk",
        unit="usd_bn",
        tier=2,
        default_confidence=0.9,
        extraction_source="dfast_excel",
    ),
    FieldMapping(
        field_name="dfast_trading_losses",
        xbrl_concept="",
        display_name="DFAST Trading and Counterparty Losses",
        category="risk",
        unit="usd_bn",
        tier=2,
        default_confidence=0.9,
        extraction_source="dfast_excel",
    ),
    FieldMapping(
        field_name="dfast_other_losses",
        xbrl_concept="",
        display_name="DFAST Other Losses/Gains",
        category="risk",
        unit="usd_bn",
        tier=2,
        default_confidence=0.85,
        extraction_source="dfast_excel",
    ),
    FieldMapping(
        field_name="dfast_starting_leverage",
        xbrl_concept="",
        display_name="DFAST Starting Tier 1 Leverage Ratio",
        category="capital",
        unit="pct",
        tier=1,
        default_confidence=1.0,
        extraction_source="dfast_excel",
    ),
]

DFAST_MAPPING_BY_FIELD: dict[str, FieldMapping] = {
    m.field_name: m for m in DFAST_MAPPINGS
}


# ── Combined mapping registries ──────────────────────────────────

FFIEC_MAPPING_BY_MDRM: dict[str, FieldMapping] = {
    m.mdrm_code: m for m in FFIEC_MAPPINGS if m.mdrm_code
}

FFIEC_MAPPING_BY_FIELD: dict[str, FieldMapping] = {
    m.field_name: m for m in FFIEC_MAPPINGS
}

EBA_MAPPING_BY_FIELD: dict[str, FieldMapping] = {
    m.field_name: m for m in EBA_MAPPINGS
}
