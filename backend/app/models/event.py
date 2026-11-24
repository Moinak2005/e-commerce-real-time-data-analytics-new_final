"""Pydantic schemas for event validation and analytics snapshots."""

from typing import Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class Location(BaseModel):
    city: str
    country: str


class EventPayload(BaseModel):
    event_id: str
    timestamp: str
    event_type: Literal["view", "add_to_cart", "purchase"]
    user_id: str
    product_id: str
    product_name: str
    category: str
    price: float = Field(ge=0.0)
    quantity: int = Field(default=1, ge=1)
    device: Literal["desktop", "mobile", "tablet"]
    location: Location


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

