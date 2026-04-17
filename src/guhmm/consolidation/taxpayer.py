"""Taxpayer transfer accounting for bank resolution events.

Quantifies the public cost of bank failures: fire sale losses absorbed by
the financial system, deposit insurance payouts, and the implicit TBTF subsidy.

Theory:
    - Noss & Sowerbutts (2012, BoE): rating uplift method
    - Ueda & Weder di Mauro (2013, IMF): 60-80 bps funding advantage
    - Gandhi & Lustig (2015): ~4% equity value from guarantee
    - FDIC (2017): Crisis and Response, 2008-2013
    - Demirguc-Kunt & Huizinga (2013): too big to save threshold
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class TaxpayerTransferRecord:
    """Record of taxpayer costs from a single resolution event."""

    failed_bank_code: str
    acquirer_code: str  # "NONE" if proportional redistribution
    failed_assets: float  # Total assets of failed bank at failure
    fire_sale_discount: float  # e.g., 0.80 = 20% loss
    fire_sale_loss: float  # = assets * (1 - discount)
    deposits_transferred: float
    loans_transferred: float
    deposit_insurance_payout: float  # Typically 0 if acquirer absorbs deposits
    total_taxpayer_cost: float  # fire_sale_loss + deposit_insurance

    @property
    def loss_rate(self) -> float:
        """Loss as fraction of failed bank's assets."""
        if self.failed_assets < 1e-10:
            return 0.0
        return self.total_taxpayer_cost / self.failed_assets


def compute_resolution_cost(
    failed_assets: float,
    fire_sale_discount: float = 0.80,
    deposit_insurance: float = 0.0,
) -> TaxpayerTransferRecord:
    """Compute taxpayer cost from a bank resolution.

    Args:
        failed_assets: Total assets of failed bank.
        fire_sale_discount: Recovery rate on liquidated assets (0-1).
        deposit_insurance: Additional deposit insurance payout (typically 0
            when acquirer absorbs all deposits).

    Returns:
        TaxpayerTransferRecord with computed costs.
    """
    fire_sale_loss = failed_assets * (1.0 - fire_sale_discount)
    total = fire_sale_loss + deposit_insurance

    return TaxpayerTransferRecord(
        failed_bank_code="",
        acquirer_code="",
        failed_assets=failed_assets,
        fire_sale_discount=fire_sale_discount,
        fire_sale_loss=fire_sale_loss,
        deposits_transferred=0.0,
        loans_transferred=0.0,
        deposit_insurance_payout=deposit_insurance,
        total_taxpayer_cost=total,
    )


def compute_tbtf_subsidy(
    cet1_ratio: float,
    gsib_surcharge: float,
    total_liabilities: float,
    sovereign_gdp: float = 1.0,
    is_c6: bool = True,
) -> float:
    """CET1-based TBTF subsidy proxy (D3 decision).

    Simplified version of Noss & Sowerbutts (2012) rating uplift.
    Full credit rating agency module deferred to future sprint.

    The subsidy increases when:
    - Bank is undercapitalized relative to buffers
    - Bank is in C6 (sovereign can credibly backstop)
    - Bank liabilities are small relative to sovereign GDP (not "too big to save")

    Args:
        cet1_ratio: Current CET1 ratio.
        gsib_surcharge: G-SIB buffer surcharge.
        total_liabilities: Total bank liabilities.
        sovereign_gdp: Home country GDP (for too-big-to-save threshold).
        is_c6: Whether bank's home country is in C6 swap line network.

    Returns:
        Estimated annual TBTF subsidy in same units as liabilities.
    """
    # Buffer threshold = 4.5% minimum + 2.5% conservation + G-SIB surcharge
    buffer_threshold = 0.07 + gsib_surcharge
    shortfall = max(0.0, buffer_threshold - cet1_ratio)

    # C6 membership multiplier (Ueda & Weder di Mauro 2013)
    c6_factor = 1.0 if is_c6 else 0.4

    # Too-big-to-save dampener (Demirguc-Kunt & Huizinga 2013)
    # When liabilities > 50% of sovereign GDP, guarantee weakens
    if sovereign_gdp > 0:
        size_ratio = total_liabilities / sovereign_gdp
        tbtfs_dampener = max(0.0, 1.0 - max(0.0, size_ratio - 0.5))
    else:
        tbtfs_dampener = 1.0

    # Subsidy in bps, calibrated to 60-80 bps range for large C6 banks
    subsidy_bps = shortfall * 1000.0 * c6_factor * tbtfs_dampener

    # Convert to monetary units
    return subsidy_bps * total_liabilities / 10_000.0


def cumulative_taxpayer_burden(
    records: list[TaxpayerTransferRecord],
) -> dict[str, float]:
    """Aggregate taxpayer costs across all resolution events.

    Returns:
        Dictionary with:
            total_fire_sale_loss: Sum of fire sale losses
            total_deposit_insurance: Sum of deposit insurance payouts
            total_taxpayer_cost: Grand total
            n_resolutions: Number of resolution events
            mean_loss_rate: Average loss as fraction of failed assets
    """
    if not records:
        return {
            "total_fire_sale_loss": 0.0,
            "total_deposit_insurance": 0.0,
            "total_taxpayer_cost": 0.0,
            "n_resolutions": 0,
            "mean_loss_rate": 0.0,
        }

    total_fsl = sum(r.fire_sale_loss for r in records)
    total_di = sum(r.deposit_insurance_payout for r in records)
    loss_rates = [r.loss_rate for r in records if r.failed_assets > 1e-10]

    return {
        "total_fire_sale_loss": total_fsl,
        "total_deposit_insurance": total_di,
        "total_taxpayer_cost": total_fsl + total_di,
        "n_resolutions": len(records),
        "mean_loss_rate": sum(loss_rates) / len(loss_rates) if loss_rates else 0.0,
    }
