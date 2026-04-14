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
    xbrl_concept: str  # US-GAAP XBRL concept
    display_name: str  # Human-readable label
    category: str  # 'capital', 'assets', 'liabilities', 'income', 'risk'
    unit: str  # Default unit
    tier: int  # 1 = core financials, 2 = granular facts
    default_confidence: float  # Expected extraction confidence
    extraction_source: str  # 'balance_sheet', 'income_statement', 'facts'
    alternative_concepts: tuple[str, ...] = ()  # Fallback XBRL concepts
    julia_field: Optional[str] = None  # Corresponding Julia agent field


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


# ── Fields deferred to Sprint 51 (FFIEC MDRM codes) ──────────────
# These are NOT in standard US-GAAP XBRL taxonomy.
# FFIEC Call Reports use standardized MDRM codes across all US banks.

DEFERRED_FIELDS: dict[str, str] = {
    "cet1_ratio": "RCFAP793",
    "tier1_ratio": "RCFAP794",
    "total_capital_ratio": "RCFAP795",
    "rwa": "RCFAA223",
    "leverage_ratio": "RCFD7204",
    "lcr": "N/A — LCR not in Call Reports, separate FR 2052a",
    "sovereign_holdings": "Schedule RC-B item 2 (US Treasury + agencies)",
}
