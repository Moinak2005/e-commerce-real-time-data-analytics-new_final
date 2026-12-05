"""Real-time sliding-window analytics aggregator.

Maintains rolling 60-second window metrics, lifetime KPIs, category breakdowns,
and high-frequency ticker feeds completely in-memory using pure Python.
"""

from collections import defaultdict, deque
from datetime import datetime, timezone
import time
from typing import Dict, Tuple

from backend.app.core.config import settings
from backend.app.models.event import EventPayload, MetricsSnapshot, TickerItem, TopProductItem


class LiveAnalyticsAggregator:
    def __init__(self, window_seconds: int = 60):
        self.window_seconds = window_seconds
        self._started_at = time.monotonic()

        # Sliding window buffer: deque of (monotonic_timestamp, EventPayload)
        self._sliding_window: deque[Tuple[float, EventPayload]] = deque()

        # Lifetime and incremental rolling counters
        self.total_events_lifetime: int = 0
        self.total_revenue_lifetime: float = 0.0
        self.rolling_revenue: float = 0.0
        self.views_count: int = 0
        self.cart_additions_count: int = 0
        self.purchases_count: int = 0
        self.returns_count: int = 0

        # Breakdowns
        self.category_counts: Dict[str, int] = defaultdict(int)
        self.category_revenue: Dict[str, float] = defaultdict(float)
        self.device_counts: Dict[str, int] = defaultdict(int)

        # Recent high-value purchase ticker (last 20 purchases)
        self.recent_purchases: deque[TickerItem] = deque(maxlen=20)
        # Per-product sales & revenue stats for top-selling products
        self.product_stats: Dict[str, dict] = {}

    def record_event(self, event: EventPayload) -> Tuple[MetricsSnapshot, bool]:
        """Ingests an event synchronously into in-memory structures and returns (snapshot, is_ticker_event)."""
        is_ticker_event = event.event_type in ("purchase", "return")
        now_mono = time.monotonic()

        self.total_events_lifetime += 1
        self._sliding_window.append((now_mono, event))

        self.device_counts[event.device] += 1
        self.category_counts[event.category] += 1

        if event.event_type == "view":
            self.views_count += 1
        elif event.event_type == "add_to_cart":
            self.cart_additions_count += 1
        elif event.event_type in ("purchase", "return"):
            amount = round(event.price * event.quantity, 2)
            signed_amount = amount if event.event_type == "purchase" else -amount
            signed_qty = event.quantity if event.event_type == "purchase" else -event.quantity
            if event.event_type == "purchase":
                self.purchases_count += 1
            else:
                self.returns_count += 1

            self.total_revenue_lifetime = round(self.total_revenue_lifetime + signed_amount, 2)
            self.rolling_revenue = round(self.rolling_revenue + signed_amount, 2)
            self.category_revenue[event.category] = round(self.category_revenue[event.category] + signed_amount, 2)

            prod_entry = self.product_stats.get(event.product_id)
            if prod_entry is None:
                prod_entry = {
                    "product_id": event.product_id,
                    "product_name": event.product_name,
                    "category": event.category,
                    "units_sold": 0,
                    "revenue": 0.0,
                }
                self.product_stats[event.product_id] = prod_entry
            prod_entry["units_sold"] += signed_qty
            prod_entry["revenue"] = round(prod_entry["revenue"] + signed_amount, 2)

            ticker_item = TickerItem(
                event_id=event.event_id,
                timestamp=event.timestamp,
                event_type=event.event_type,
                product_name=event.product_name,
                category=event.category,
                amount=signed_amount,
                quantity=event.quantity,
                city=event.location.city,
                country=event.location.country,
                device=event.device,
            )
            self.recent_purchases.appendleft(ticker_item)

        self._prune_expired(now_mono)
        snapshot = self._build_snapshot(now_mono)
        return snapshot, is_ticker_event

    def _prune_expired(self, now_mono: float) -> None:
        """Remove expired events from the sliding window and adjust rolling revenue."""
        cutoff = now_mono - self.window_seconds
        while self._sliding_window and self._sliding_window[0][0] < cutoff:
            _, expired_event = self._sliding_window.popleft()
            if expired_event.event_type == "purchase":
                expired_amount = round(expired_event.price * expired_event.quantity, 2)
                self.rolling_revenue = round(self.rolling_revenue - expired_amount, 2)
            elif expired_event.event_type == "return":
                expired_amount = round(expired_event.price * expired_event.quantity, 2)
                self.rolling_revenue = round(self.rolling_revenue + expired_amount, 2)
        if not self._sliding_window:
            self.rolling_revenue = 0.0

    def _build_snapshot(self, now_mono: float | None = None) -> MetricsSnapshot:
        """Constructs the metrics snapshot from in-memory state."""
        if now_mono is None:
            now_mono = time.monotonic()

        rolling_events_count = len(self._sliding_window)
        elapsed = now_mono - self._started_at
        effective_window = min(float(self.window_seconds), max(elapsed, 1.0))
        eps = round(rolling_events_count / effective_window, 2)

        purchase_to_view_ratio = 0.0
        if self.views_count > 0:
            purchase_to_view_ratio = round((self.purchases_count / self.views_count) * 100.0, 2)

        top_products = [
            TopProductItem(**entry)
            for entry in sorted(
                (p for p in self.product_stats.values() if p["units_sold"] > 0 or p["revenue"] > 0),
                key=lambda p: (p["revenue"], p["units_sold"]),
                reverse=True,
            )[:5]
        ]

        return MetricsSnapshot(
            timestamp=datetime.now(timezone.utc).isoformat(),
            window_seconds=self.window_seconds,
            total_events_lifetime=self.total_events_lifetime,
            events_per_second=eps,
            total_revenue_lifetime=round(self.total_revenue_lifetime, 2),
            rolling_revenue_60s=round(self.rolling_revenue, 2),
            views_count=self.views_count,
            cart_additions_count=self.cart_additions_count,
            purchases_count=self.purchases_count,
            returns_count=self.returns_count,
            conversion_rate_percent=purchase_to_view_ratio,
            category_counts=dict(self.category_counts),
            category_revenue={k: round(v, 2) for k, v in self.category_revenue.items()},
            device_counts=dict(self.device_counts),
            recent_purchases=list(self.recent_purchases),
            top_products=top_products,
        )

    def get_snapshot(self) -> MetricsSnapshot:
        now_mono = time.monotonic()
        self._prune_expired(now_mono)
        return self._build_snapshot(now_mono)


# Singleton aggregator instance
aggregator = LiveAnalyticsAggregator(window_seconds=settings.window_seconds)
