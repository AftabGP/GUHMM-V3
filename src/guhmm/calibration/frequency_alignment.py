"""Data frequency alignment for calibration pipeline — Sprint 36.

Converts heterogeneous-frequency macro data (daily, monthly, quarterly,
annual) to uniform quarterly frequency for GUHMM simulation input.

Methods:
    - Daily/monthly → quarterly: end-of-quarter sampling or mean aggregation
    - Annual → quarterly: cubic spline interpolation
    - Missing values: forward-fill then backward-fill
"""

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Optional


@dataclass
class QuarterlyPoint:
    """Single quarterly observation."""

    quarter_end: date
    value: float


@dataclass
class AlignedSeries:
    """Quarterly-aligned time series."""

    series_id: str
    source: str
    country: str
    frequency_original: str
    dates: list[date]
    values: list[float]
    method: str


def quarter_end_dates(start_year: int, end_year: int) -> list[date]:
    """Generate quarter-end dates (Mar 31, Jun 30, Sep 30, Dec 31)."""
    ends = []
    for year in range(start_year, end_year + 1):
        ends.extend([
            date(year, 3, 31),
            date(year, 6, 30),
            date(year, 9, 30),
            date(year, 12, 31),
        ])
    return ends


def _assign_quarter(d: date) -> date:
    """Map a date to its quarter-end date."""
    if d.month <= 3:
        return date(d.year, 3, 31)
    elif d.month <= 6:
        return date(d.year, 6, 30)
    elif d.month <= 9:
        return date(d.year, 9, 30)
    else:
        return date(d.year, 12, 31)


def aggregate_to_quarterly(
    dates: list[date],
    values: list[float],
    method: str = "last",
) -> tuple[list[date], list[float]]:
    """Aggregate higher-frequency data to quarterly.

    Args:
        dates: Observation dates (sorted ascending).
        values: Corresponding values.
        method: Aggregation method — "last" (end-of-quarter) or "mean".

    Returns:
        (quarter_dates, quarter_values) tuple.
    """
    if len(dates) != len(values):
        raise ValueError("dates and values must have same length")
    if not dates:
        return [], []

    # Group by quarter
    quarters: dict[date, list[float]] = {}
    for d, v in zip(dates, values):
        qe = _assign_quarter(d)
        quarters.setdefault(qe, []).append(v)

    # Aggregate
    q_dates = sorted(quarters.keys())
    q_values = []
    for qd in q_dates:
        vals = quarters[qd]
        if method == "mean":
            q_values.append(sum(vals) / len(vals))
        else:  # "last"
            q_values.append(vals[-1])

    return q_dates, q_values


def interpolate_annual_to_quarterly(
    dates: list[date],
    values: list[float],
) -> tuple[list[date], list[float]]:
    """Interpolate annual data to quarterly using linear interpolation.

    Args:
        dates: Annual observation dates.
        values: Annual values.

    Returns:
        (quarter_dates, quarter_values) with linear interpolation.
    """
    if len(dates) < 2:
        if len(dates) == 1:
            qe = _assign_quarter(dates[0])
            return [qe], [values[0]]
        return [], []

    # Generate quarterly grid spanning the annual range
    start_year = dates[0].year
    end_year = dates[-1].year
    q_dates = quarter_end_dates(start_year, end_year)

    # Convert annual dates to ordinals for interpolation
    annual_ordinals = [d.toordinal() for d in dates]
    q_ordinals = [d.toordinal() for d in q_dates]

    # Linear interpolation
    q_values = []
    for qo in q_ordinals:
        # Find bracketing annual points
        if qo <= annual_ordinals[0]:
            q_values.append(values[0])
        elif qo >= annual_ordinals[-1]:
            q_values.append(values[-1])
        else:
            for i in range(len(annual_ordinals) - 1):
                if annual_ordinals[i] <= qo <= annual_ordinals[i + 1]:
                    frac = (qo - annual_ordinals[i]) / (
                        annual_ordinals[i + 1] - annual_ordinals[i]
                    )
                    q_values.append(
                        values[i] + frac * (values[i + 1] - values[i])
                    )
                    break

    return q_dates, q_values


def fill_missing(values: list[float]) -> list[float]:
    """Forward-fill then backward-fill NaN/None values.

    Uses float('nan') detection. Returns new list.
    """
    import math

    result = list(values)
    n = len(result)

    # Forward fill
    for i in range(1, n):
        if math.isnan(result[i]):
            result[i] = result[i - 1]

    # Backward fill
    for i in range(n - 2, -1, -1):
        if math.isnan(result[i]):
            result[i] = result[i + 1]

    return result


def align_series(
    series_id: str,
    source: str,
    country: str,
    dates: list[date],
    values: list[float],
    frequency: str,
    method: str = "last",
) -> AlignedSeries:
    """Align a time series to quarterly frequency.

    Args:
        series_id: Identifier for the series.
        source: Data source (e.g., "FRED", "BIS").
        country: ISO country code.
        dates: Observation dates.
        values: Observation values.
        frequency: Original frequency — "daily", "monthly", "quarterly", "annual".
        method: Aggregation method for daily/monthly — "last" or "mean".

    Returns:
        AlignedSeries with uniform quarterly dates and values.
    """
    if frequency in ("daily", "monthly"):
        q_dates, q_values = aggregate_to_quarterly(dates, values, method)
        align_method = f"aggregate_{method}"
    elif frequency == "annual":
        q_dates, q_values = interpolate_annual_to_quarterly(dates, values)
        align_method = "linear_interpolation"
    elif frequency == "quarterly":
        q_dates = [_assign_quarter(d) for d in dates]
        q_values = list(values)
        align_method = "passthrough"
    else:
        raise ValueError(f"Unknown frequency: {frequency}")

    return AlignedSeries(
        series_id=series_id,
        source=source,
        country=country,
        frequency_original=frequency,
        dates=q_dates,
        values=q_values,
        method=align_method,
    )
