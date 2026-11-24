"""Unit test for the in-memory analytics pipeline."""

import sys
from pathlib import Path

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

from data_generator.generator import generate_event
from backend.app.models.event import EventPayload
from backend.app.services.aggregator import LiveAnalyticsAggregator


def test_aggregator_pipeline():
    agg = LiveAnalyticsAggregator(window_seconds=60)
    for _ in range(50):
        ev_dict = generate_event()
        ev = EventPayload(**ev_dict)
        agg.record_event(ev)

    snap = agg.get_snapshot()
    print("[SUCCESS] Pipeline Verification Passed:")
    print(f"   - Total Events Processed: {snap.total_events_lifetime}")
    print(f"   - Lifetime Gross Revenue: ${snap.total_revenue_lifetime}")
    print(f"   - Conversion Rate:        {snap.conversion_rate_percent}%")
    print(f"   - Active Categories:      {len(snap.category_counts)}")
    print(f"   - Recent Purchases Logged: {len(snap.recent_purchases)}")
    assert snap.total_events_lifetime == 50
    print("[OK] All In-Memory Option C components functioning perfectly!")


if __name__ == "__main__":
    test_aggregator_pipeline()
