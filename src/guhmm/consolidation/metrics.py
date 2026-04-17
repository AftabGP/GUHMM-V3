"""Concentration metrics for banking system consolidation analysis.

Zone 3 post-processing — reads FROM simulation output, zero SFC risk.

Theory:
    - HHI: Berger, Demsetz & Strahan (1999)
    - Theil entropy: Cetorelli (1999), decomposable by jurisdiction
    - CR-k: Bikker & Haaf (2002)
    - Consolidation ratchet: novel contribution (Sprint 54)
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Optional

import numpy as np


def compute_hhi(shares: list[float]) -> float:
    """Herfindahl-Hirschman Index: sum(s_i^2) * 10,000.

    DOJ/FRB thresholds:
        < 1,500 = unconcentrated
        1,500-2,500 = moderately concentrated
        > 2,500 = highly concentrated

    Args:
        shares: Market shares (absolute values, not necessarily normalized).

    Returns:
        HHI in [0, 10,000]. Returns 10,000 for degenerate cases.
    """
    active = [s for s in shares if s > 0.0]
    if not active:
        return 10_000.0
    total = sum(active)
    if total < 1e-15:
        return 10_000.0
    return sum((s / total) ** 2 for s in active) * 10_000.0


def compute_cr_k(shares: list[float], k: int = 5) -> float:
    """Concentration ratio: sum of top-k market shares.

    Args:
        shares: Market shares (absolute values).
        k: Number of top firms to include.

    Returns:
        CR-k in [0, 1].
    """
    active = [s for s in shares if s > 0.0]
    if not active:
        return 1.0
    total = sum(active)
    if total < 1e-15:
        return 1.0
    normalized = sorted([s / total for s in active], reverse=True)
    return sum(normalized[: min(k, len(normalized))])


def compute_theil(shares: list[float]) -> float:
    """Theil entropy index: sum(s_i * ln(s_i / (1/N))).

    Zero for perfectly equal shares, increasing with concentration.
    Cetorelli (1999): decomposable by jurisdiction.

    Args:
        shares: Market shares (absolute values).

    Returns:
        Theil index >= 0.
    """
    active = [s for s in shares if s > 0.0]
    n = len(active)
    if n <= 1:
        return 0.0
    total = sum(active)
    if total < 1e-15:
        return 0.0
    equal_share = 1.0 / n
    return sum((s / total) * math.log((s / total) / equal_share) for s in active)


def compute_theil_decomposition(
    shares: list[float], groups: list[int]
) -> tuple[float, float, float]:
    """Decompose Theil index into between-group and within-group components.

    Property: between + within = total (Cetorelli 1999).

    Args:
        shares: Market shares per bank.
        groups: Group assignment per bank (e.g., jurisdiction code).

    Returns:
        (between, within, total) Theil components.
    """
    if len(shares) != len(groups):
        raise ValueError("shares and groups must have same length")
    n = len(shares)
    if n == 0:
        return (0.0, 0.0, 0.0)

    total_val = sum(shares)
    if total_val < 1e-15:
        return (0.0, 0.0, 0.0)

    # Group-level aggregates
    unique_groups = sorted(set(groups))
    group_shares: dict[int, float] = {g: 0.0 for g in unique_groups}
    group_members: dict[int, list[float]] = {g: [] for g in unique_groups}

    for s, g in zip(shares, groups):
        if s > 0.0:
            group_shares[g] += s
            group_members[g].append(s)

    active_groups = [g for g in unique_groups if group_shares[g] > 0.0]
    n_active = len(active_groups)
    if n_active <= 1:
        return (0.0, compute_theil(shares), compute_theil(shares))

    group_total = sum(group_shares[g] for g in active_groups)

    # Between-group Theil
    equal_group = 1.0 / n_active
    between = 0.0
    for g in active_groups:
        sg = group_shares[g] / group_total
        if sg > 0.0:
            between += sg * math.log(sg / equal_group)

    # Within-group Theil (weighted)
    within = 0.0
    for g in active_groups:
        members = group_members[g]
        if len(members) <= 1:
            continue
        weight = group_shares[g] / group_total
        within += weight * compute_theil(members)

    total = compute_theil(shares)
    return (between, within, total)


@dataclass
class ConcentrationTimeSeries:
    """Time series of concentration metrics from simulation output."""

    quarters: list[int] = field(default_factory=list)
    hhi_assets: list[float] = field(default_factory=list)
    hhi_loans: list[float] = field(default_factory=list)
    hhi_deposits: list[float] = field(default_factory=list)
    cr5: list[float] = field(default_factory=list)
    theil: list[float] = field(default_factory=list)
    active_banks: list[int] = field(default_factory=list)

    def delta_hhi(self, start_q: int, end_q: int) -> Optional[float]:
        """Change in HHI (assets) between two quarters."""
        if start_q < 0 or end_q >= len(self.hhi_assets):
            return None
        return self.hhi_assets[end_q] - self.hhi_assets[start_q]


def compute_ratchet_index(
    hhi_series: list[float],
    crisis_windows: list[tuple[int, int]],
    recovery_windows: list[tuple[int, int]],
) -> dict[str, float]:
    """Compute consolidation ratchet index.

    The ratchet hypothesis: crises increase HHI, recoveries don't decrease it.

    Args:
        hhi_series: HHI values per quarter.
        crisis_windows: List of (start_q, end_q) for crisis periods.
        recovery_windows: List of (start_q, end_q) for recovery periods.

    Returns:
        Dictionary with:
            mean_delta_crisis: Average HHI change during crises
            mean_delta_recovery: Average HHI change during recoveries
            ratchet_ratio: crisis / |recovery| (>1 = ratchet confirmed)
            n_crises: Number of crisis windows
            n_recoveries: Number of recovery windows
    """
    delta_crisis = []
    for start, end in crisis_windows:
        if 0 <= start < len(hhi_series) and 0 <= end < len(hhi_series):
            delta_crisis.append(hhi_series[end] - hhi_series[start])

    delta_recovery = []
    for start, end in recovery_windows:
        if 0 <= start < len(hhi_series) and 0 <= end < len(hhi_series):
            delta_recovery.append(hhi_series[end] - hhi_series[start])

    mean_crisis = float(np.mean(delta_crisis)) if delta_crisis else 0.0
    mean_recovery = float(np.mean(delta_recovery)) if delta_recovery else 0.0

    # Ratchet ratio: how much crises concentrate vs recoveries deconcentrate
    if abs(mean_recovery) > 1e-10:
        ratchet_ratio = abs(mean_crisis / mean_recovery)
    else:
        # No deconsolidation at all — infinite ratchet
        ratchet_ratio = float("inf") if mean_crisis > 0.0 else 0.0

    return {
        "mean_delta_crisis": mean_crisis,
        "mean_delta_recovery": mean_recovery,
        "ratchet_ratio": ratchet_ratio,
        "n_crises": len(delta_crisis),
        "n_recoveries": len(delta_recovery),
    }
