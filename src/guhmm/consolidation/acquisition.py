"""Acquisition probability model for crisis-driven bank consolidation.

Models who acquires whom during bank failures, calibrated to FDIC 2008-2013
patterns (Bear→JPM, WaMu→JPM, Wachovia→Wells, Merrill→BofA).

Theory:
    - Berger & Bouwman (2013): pre-crisis capital predicts acquirers
    - Molyneux, Schaeck & Zhou (2014): SIFIs acquire more, pay lower premiums
    - D5 decision: CET1 > 7% eligibility, max(CET1 × assets) selection
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class AcquisitionProbability:
    """Probability assessment for a potential acquirer."""

    bank_code: str
    eligible: bool
    cet1_ratio: float
    total_assets: float
    score: float  # CET1 × assets — selection criterion
    rank: int  # 1 = most likely acquirer


def acquisition_eligibility(
    cet1_ratio: float,
    is_active: bool = True,
    min_cet1: float = 0.07,
) -> bool:
    """Check if a bank is eligible to acquire a failed institution.

    D5 decision criteria:
    - Must be active (not failed)
    - CET1 must exceed conservation buffer (7% = 4.5% min + 2.5% conservation)

    Args:
        cet1_ratio: Current CET1 ratio.
        is_active: Whether bank is active (equity > 0).
        min_cet1: Minimum CET1 threshold for eligibility.

    Returns:
        True if eligible to acquire.
    """
    return is_active and cet1_ratio >= min_cet1


def acquisition_score(cet1_ratio: float, total_assets: float) -> float:
    """Compute acquisition likelihood score.

    Score = CET1 ratio × total assets.
    The strongest (well-capitalized) and largest bank is most likely to acquire.
    Calibrated to FDIC patterns: JPMorgan (highest score) acquired both
    Bear Stearns and Washington Mutual in 2008.

    Args:
        cet1_ratio: Current CET1 ratio.
        total_assets: Total bank assets.

    Returns:
        Acquisition score (higher = more likely to acquire).
    """
    return cet1_ratio * total_assets


def predict_acquirer(
    banks: list[dict[str, float]],
    failed_index: int,
    min_cet1: float = 0.07,
) -> AcquisitionProbability | None:
    """Predict which bank would acquire a failed institution.

    Args:
        banks: List of bank dicts with keys: code, cet1_ratio, total_assets, is_active.
        failed_index: Index of the failed bank in the list.
        min_cet1: Minimum CET1 for eligibility.

    Returns:
        AcquisitionProbability for the most likely acquirer, or None if no eligible bank.
    """
    candidates: list[AcquisitionProbability] = []

    for i, bank in enumerate(banks):
        if i == failed_index:
            continue

        eligible = acquisition_eligibility(
            cet1_ratio=bank["cet1_ratio"],
            is_active=bank.get("is_active", True),
            min_cet1=min_cet1,
        )

        if eligible:
            score = acquisition_score(bank["cet1_ratio"], bank["total_assets"])
            candidates.append(
                AcquisitionProbability(
                    bank_code=str(bank.get("code", f"BANK_{i}")),
                    eligible=True,
                    cet1_ratio=bank["cet1_ratio"],
                    total_assets=bank["total_assets"],
                    score=score,
                    rank=0,
                )
            )

    if not candidates:
        return None

    # Sort by score descending, assign ranks
    candidates.sort(key=lambda c: c.score, reverse=True)
    for rank, c in enumerate(candidates, 1):
        c.rank = rank

    return candidates[0]
