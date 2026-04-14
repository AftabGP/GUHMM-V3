"""Pydantic models for macro data pipeline — Sprint 30."""

from datetime import UTC, date, datetime
from typing import Optional

from pydantic import BaseModel, Field


class SeriesMetadata(BaseModel):
    """Metadata for a macro time series."""

    series_id: str = Field(..., description="Unique ID, e.g. 'FRED:GDPC1'")
    source: str = Field(..., description="Data source: fred, bis, ecb, imf, yahoo")
    country: Optional[str] = Field(None, description="ISO 3166-1 alpha-2")
    unit: Optional[str] = Field(None, description="pct, bps, usd_bn, index, etc.")
    frequency: str = Field("quarterly", description="daily, monthly, quarterly, annual")
    description: Optional[str] = None


class MacroSeries(BaseModel):
    """A single macro time series with metadata and observations."""

    metadata: SeriesMetadata
    dates: list[date]
    values: list[float]
    vintage_date: date = Field(
        default_factory=lambda: date.today(),
        description="Download date (data revisions matter)",
    )

    def to_records(self) -> list[dict]:
        """Convert to list of dicts for DB insertion."""
        return [
            {
                "series_id": self.metadata.series_id,
                "source": self.metadata.source,
                "country": self.metadata.country,
                "date": d,
                "value": v,
                "unit": self.metadata.unit,
                "frequency": self.metadata.frequency,
                "vintage_date": self.vintage_date,
            }
            for d, v in zip(self.dates, self.values, strict=True)
        ]


class FetchResult(BaseModel):
    """Result of a fetch operation."""

    success: bool
    series: Optional[MacroSeries] = None
    error: Optional[str] = None
    fetch_time: datetime = Field(default_factory=lambda: datetime.now(UTC))
