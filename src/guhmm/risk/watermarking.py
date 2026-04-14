"""Numerical watermarking for commercial outputs — Agrawal-Kiernan (2002).

Embed client-specific bits in low-significance digits of numeric outputs.
Blind detection: verify watermark without original data.

References:
    Agrawal, R. & Kiernan, J. (2002) "Watermarking Relational Databases", VLDB
    Sion, R., Atallah, M. & Prabhakar, S. (2004) "Rights Protection for
        Relational Data", IEEE TKDE, 16(6), 1509-1525
"""

import hashlib
import hmac
from dataclasses import dataclass


@dataclass
class WatermarkConfig:
    """Watermarking configuration.

    Args:
        server_key: secret server key for HMAC computation.
        significance_digits: number of significant digits to preserve.
            Watermark is embedded AFTER this many digits.
        mark_fraction: fraction of fields to watermark (0.0-1.0).
    """

    server_key: bytes
    significance_digits: int = 4
    mark_fraction: float = 0.3


@dataclass
class WatermarkResult:
    """Result of watermark embedding."""

    watermark_id: str
    fields_marked: int
    total_fields: int


def _hmac_select(server_key: bytes, client_id: str, field_id: str) -> int:
    """HMAC-based deterministic selection for a (client, field) pair."""
    msg = f"{client_id}|{field_id}".encode()
    h = hmac.new(server_key, msg, hashlib.sha256).digest()
    return int.from_bytes(h[:4], "big")


def compute_mark_positions(
    server_key: bytes,
    client_id: str,
    field_ids: list[str],
    mark_fraction: float,
) -> set[str]:
    """Select which fields to mark using HMAC-based selection.

    Uses HMAC(server_key, client_id || field_id) to deterministically
    select a fraction of fields for watermarking.

    Args:
        server_key: secret server key.
        client_id: unique client identifier.
        field_ids: list of all output field names.
        mark_fraction: target fraction to mark.

    Returns:
        Set of field_ids selected for watermarking.
    """
    threshold = int(mark_fraction * (2**32))
    marked: set[str] = set()
    for fid in field_ids:
        h_val = _hmac_select(server_key, client_id, fid)
        if h_val < threshold:
            marked.add(fid)
    return marked


def _embed_bit(value: float, bit: int, significance_digits: int) -> float:
    """Embed a single bit into the low-significance digits of a value.

    Modifies the digit at position (significance_digits + 1) to encode the bit.
    """
    if value == 0.0:
        return value
    # Scale to significance_digits
    import math

    magnitude = math.floor(math.log10(abs(value))) + 1 if value != 0 else 0
    scale = 10 ** (significance_digits - magnitude)
    scaled = round(value * scale)
    # Modify last digit to encode bit (even = 0, odd = 1)
    if scaled % 2 != bit:
        scaled += 1 if bit == 1 else -1
    return scaled / scale


def _extract_bit(value: float, significance_digits: int) -> int:
    """Extract the embedded bit from a watermarked value."""
    if value == 0.0:
        return 0
    import math

    magnitude = math.floor(math.log10(abs(value))) + 1 if value != 0 else 0
    scale = 10 ** (significance_digits - magnitude)
    scaled = round(value * scale)
    return int(scaled % 2)


def embed_watermark(
    data: dict[str, float],
    client_id: str,
    config: WatermarkConfig,
) -> tuple[dict[str, float], WatermarkResult]:
    """Embed client-specific watermark in numeric output data.

    Args:
        data: dict of field_name -> numeric value.
        client_id: unique client identifier (embedded in mark).
        config: watermarking configuration.

    Returns:
        Tuple of (watermarked_data, WatermarkResult).
    """
    field_ids = sorted(data.keys())
    marked_fields = compute_mark_positions(
        config.server_key, client_id, field_ids, config.mark_fraction
    )

    # Generate client-specific bit sequence
    watermark_id = hmac.new(
        config.server_key, client_id.encode(), hashlib.sha256
    ).hexdigest()[:16]

    result_data: dict[str, float] = {}
    fields_marked = 0

    for key, value in data.items():
        if key in marked_fields and isinstance(value, (int, float)) and value != 0.0:
            # Determine the bit to embed for this field
            bit_hash = _hmac_select(config.server_key, watermark_id, key)
            bit = bit_hash % 2
            result_data[key] = _embed_bit(float(value), bit, config.significance_digits)
            fields_marked += 1
        else:
            result_data[key] = value

    return result_data, WatermarkResult(
        watermark_id=watermark_id,
        fields_marked=fields_marked,
        total_fields=len(data),
    )


def detect_watermark(
    data: dict[str, float],
    client_id: str,
    config: WatermarkConfig,
) -> tuple[bool, float]:
    """Blind detection: verify watermark without original data.

    Args:
        data: potentially watermarked output data.
        client_id: client to check for.
        config: watermarking configuration (must use same server_key).

    Returns:
        Tuple of (detected: bool, confidence: float).
        Confidence is the fraction of marked fields with correct bits.
    """
    field_ids = sorted(data.keys())
    marked_fields = compute_mark_positions(
        config.server_key, client_id, field_ids, config.mark_fraction
    )

    watermark_id = hmac.new(
        config.server_key, client_id.encode(), hashlib.sha256
    ).hexdigest()[:16]

    matches = 0
    total_checked = 0

    for key in marked_fields:
        if key not in data or data[key] == 0.0:
            continue
        expected_bit_hash = _hmac_select(config.server_key, watermark_id, key)
        expected_bit = expected_bit_hash % 2
        actual_bit = _extract_bit(float(data[key]), config.significance_digits)
        if actual_bit == expected_bit:
            matches += 1
        total_checked += 1

    if total_checked == 0:
        return False, 0.0

    confidence = matches / total_checked
    # Detection threshold: significantly better than chance (50%)
    detected = confidence > 0.7 and total_checked >= 3
    return detected, confidence
