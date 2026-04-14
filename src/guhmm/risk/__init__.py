"""GUHMM Risk Analytics — Sprint 35.

Zone 3 post-processing modules. Read FROM engine output, zero SFC risk.
Commercial security: output perturbation (differential privacy), watermarking.
"""

from guhmm.risk.output_perturbation import (
    EpsilonTracker,
    laplace_noise,
    perturb_output,
    track_epsilon,
)
from guhmm.risk.watermarking import (
    WatermarkConfig,
    WatermarkResult,
    compute_mark_positions,
    detect_watermark,
    embed_watermark,
)

__all__ = [
    "EpsilonTracker",
    "laplace_noise",
    "perturb_output",
    "track_epsilon",
    "WatermarkConfig",
    "WatermarkResult",
    "compute_mark_positions",
    "detect_watermark",
    "embed_watermark",
]
