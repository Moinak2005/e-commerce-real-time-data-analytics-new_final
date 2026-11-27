"""Pydantic schemas for event validation and analytics snapshots."""

from datetime import datetime
from typing import Dict, List, Literal
from pydantic import BaseModel, Field, field_validator


class Location(BaseModel):
    city: str = Field(min_length=1, max_length=100)
    country: str = Field(min_length=1, max_length=100)


class EventPayload(BaseModel):
    event_id: str = Field(min_length=1, max_length=64)
    timestamp: str = Field(min_length=1, max_length=64)
    event_type: Literal["view", "add_to_cart", "purchase"]
    user_id: str = Field(min_length=1, max_length=64)
    product_id: str = Field(min_length=1, max_length=64)
    product_name: str = Field(min_length=1, max_length=150)
    category: str = Field(min_length=1, max_length=60)
    price: float = Field(ge=0.0, le=10000000.0)
    quantity: int = Field(default=1, ge=1, le=1000)
    device: Literal["desktop", "mobile", "tablet"]
    location: Location

    @field_validator("timestamp")
    @classmethod
    def validate_iso_timestamp(cls, value: str) -> str:
        try:
            datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValueError("Invalid ISO-8601 timestamp format.") from exc
        return value


class IngestResponse(BaseModel):
    status: str = "queued"
    event_id: str


class TickerItem(BaseModel):
    event_id: str
    timestamp: str
    product_name: str
    category: str
    amount: float
    quantity: int
    city: str
    country: str
    device: str


class MetricsSnapshot(BaseModel):
    timestamp: str
    status: str = "active"
    window_seconds: int = 60

    # High-level KPIs
    total_events_lifetime: int
    events_per_second: float
    total_revenue_lifetime: float
    rolling_revenue_60s: float

    # Event Breakdown
    views_count: int
    cart_additions_count: int
    purchases_count: int
    conversion_rate_percent: float

    # Category and Device Distribution
    category_counts: Dict[str, int]
    category_revenue: Dict[str, float]
    device_counts: Dict[str, int]

    # Recent Live Ticker Items
    recent_purchases: List[TickerItem]
