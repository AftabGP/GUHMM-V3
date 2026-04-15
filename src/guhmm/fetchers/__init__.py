"""Institution-level data fetchers for GUHMM V3 Live Intelligence System.

Sprint 50: SEC EDGAR fetcher (8 US G-SIBs, 2009-present).
Sprint 51: FFIEC Call Reports + EBA Pillar 3 + cross-source validation.
Sprint 52: DFAST, BIS CBS, IMF FSI, persistence, multi-source validation.
"""

from guhmm.fetchers.bis_cbs_fetcher import BISCBSFetcher, ExposureMatrix
from guhmm.fetchers.cross_validator import (
    CrossValidationReport,
    FSISanityCheck,
    FieldComparison,
    MultiSourceValidationReport,
    compute_discrepancy,
    validate_cross_source,
    validate_ffiec_vs_dfast,
    validate_institution_vs_fsi,
    validate_multi_source,
)
from guhmm.fetchers.dfast_fetcher import DFASTFetcher
from guhmm.fetchers.eba_fetcher import EBAFetcher
from guhmm.fetchers.ffiec_fetcher import FFIECFetcher
from guhmm.fetchers.imf_fsi_fetcher import IMFFSIFetcher
from guhmm.fetchers.persistence import (
    load_latest_position,
    load_panel,
    load_snapshot,
    persist_fetch_result,
)

__all__ = [
    # Fetchers
    "FFIECFetcher",
    "EBAFetcher",
    "DFASTFetcher",
    "BISCBSFetcher",
    "IMFFSIFetcher",
    # Models
    "ExposureMatrix",
    # Validation
    "CrossValidationReport",
    "FieldComparison",
    "FSISanityCheck",
    "MultiSourceValidationReport",
    "compute_discrepancy",
    "validate_cross_source",
    "validate_ffiec_vs_dfast",
    "validate_institution_vs_fsi",
    "validate_multi_source",
    # Persistence
    "persist_fetch_result",
    "load_latest_position",
    "load_snapshot",
    "load_panel",
]
