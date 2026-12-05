"""Automated unit and integration tests for PulseStream."""

import argparse
import asyncio
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
import uuid

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

import httpx

from backend.app.api.websockets import ConnectionManager, event_queue_consumer_worker
from backend.app.models.event import EventPayload
from backend.app.services.aggregator import LiveAnalyticsAggregator
from backend.app.services.queue import event_queue, push_event
from backend.main import app
from data_generator.generator import generate_event, positive_rate


def make_event(**overrides) -> dict:
    base = {
        "event_id": str(uuid.uuid4()),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "event_type": "view",
        "user_id": "usr_1001",
        "product_id": "prod_101",
        "product_name": "Ultra-Slim 4K Monitor",
        "category": "Electronics",
        "price": 24999.00,
        "quantity": 1,
        "device": "desktop",
        "location": {"city": "Bengaluru", "country": "India"},
    }
    base.update(overrides)
    return base


class FakeWebSocket:
    """Lightweight mock WebSocket for testing multi-client broadcasts."""

    def __init__(self, should_fail: bool = False):
        self.accepted = False
        self.closed = False
        self.should_fail = should_fail
        self.sent_messages: list[dict] = []

    async def accept(self):
        self.accepted = True

    async def close(self, code: int = 1000):
        self.closed = True

    async def send_text(self, data: str):
        if self.should_fail:
            raise RuntimeError("Simulated slow/broken WebSocket client")
        self.sent_messages.append(json.loads(data))


class TestAggregatorLogic(unittest.TestCase):
    def test_50_generated_events(self):
        agg = LiveAnalyticsAggregator(window_seconds=60)
        for _ in range(50):
            ev = EventPayload(**generate_event())
            agg.record_event(ev)

        snap = agg.get_snapshot()
        self.assertEqual(snap.total_events_lifetime, 50)
        self.assertGreater(snap.events_per_second, 0.0)

    def test_purchase_and_view_metrics(self):
        agg = LiveAnalyticsAggregator(window_seconds=60)
        agg.record_event(EventPayload(**make_event(event_type="view")))
        agg.record_event(EventPayload(**make_event(event_type="purchase", price=1500.0, quantity=2)))

        snap = agg.get_snapshot()
        self.assertEqual(snap.views_count, 1)
        self.assertEqual(snap.purchases_count, 1)
        self.assertEqual(snap.total_revenue_lifetime, 3000.0)
        self.assertEqual(snap.rolling_revenue_60s, 3000.0)
        self.assertEqual(snap.conversion_rate_percent, 100.0)

    def test_expired_purchase_adjusts_rolling_but_keeps_lifetime(self):
        with patch("backend.app.services.aggregator.time.monotonic") as mock_mono:
            mock_mono.return_value = 100.0
            agg = LiveAnalyticsAggregator(window_seconds=60)
            agg.record_event(EventPayload(**make_event(event_type="purchase", price=2000.0, quantity=1)))

            snap_initial = agg.get_snapshot()
            self.assertEqual(snap_initial.rolling_revenue_60s, 2000.0)
            self.assertEqual(snap_initial.total_revenue_lifetime, 2000.0)

            # Advance time past the 60s window
            mock_mono.return_value = 165.0
            snap_after_expiry = agg.get_snapshot()
            self.assertEqual(snap_after_expiry.rolling_revenue_60s, 0.0)
            self.assertEqual(snap_after_expiry.total_revenue_lifetime, 2000.0)

    def test_return_subtracts_revenue_and_expires_from_window(self):
        with patch("backend.app.services.aggregator.time.monotonic") as mock_mono:
            mock_mono.return_value = 100.0
            agg = LiveAnalyticsAggregator(window_seconds=60)
            agg.record_event(
                EventPayload(**make_event(event_type="purchase", category="Electronics", price=1500.0, quantity=2))
            )

            mock_mono.return_value = 110.0
            agg.record_event(
                EventPayload(**make_event(event_type="return", category="Electronics", price=500.0, quantity=1))
            )

            snap = agg.get_snapshot()
            self.assertEqual(snap.purchases_count, 1)
            self.assertEqual(snap.returns_count, 1)
            self.assertEqual(snap.total_revenue_lifetime, 2500.0)
            self.assertEqual(snap.rolling_revenue_60s, 2500.0)
            self.assertEqual(snap.category_revenue["Electronics"], 2500.0)
            self.assertEqual(snap.recent_purchases[0].event_type, "return")
            self.assertEqual(snap.recent_purchases[0].amount, -500.0)
            self.assertEqual(len(snap.top_products), 1)
            self.assertEqual(snap.top_products[0].units_sold, 1)
            self.assertEqual(snap.top_products[0].revenue, 2500.0)

            # Advance time so purchase expires while return remains in window
            mock_mono.return_value = 165.0
            snap_mid = agg.get_snapshot()
            self.assertEqual(snap_mid.rolling_revenue_60s, -500.0)
            self.assertEqual(snap_mid.total_revenue_lifetime, 2500.0)

            # Advance time so return also expires from window (adds back 500.0)
            mock_mono.return_value = 175.0
            snap_end = agg.get_snapshot()
            self.assertEqual(snap_end.rolling_revenue_60s, 0.0)
            self.assertEqual(snap_end.total_revenue_lifetime, 2500.0)

    def test_generator_return_uses_recent_purchase_when_available(self):
        from data_generator import generator as gen

        gen.RECENT_PURCHASES.clear()
        with patch("data_generator.generator.random.choices") as mock_choices:
            mock_choices.side_effect = [
                ["purchase"],
                ["Electronics"],
                ["desktop"],
                [{"city": "Bengaluru", "country": "India"}],
                [2],
            ]
            purchase_ev = gen.generate_event()
            self.assertEqual(purchase_ev["event_type"], "purchase")
            self.assertEqual(len(gen.RECENT_PURCHASES), 1)

            mock_choices.side_effect = [["return"]]
            return_ev = gen.generate_event()
            self.assertEqual(return_ev["event_type"], "return")
            self.assertEqual(return_ev["product_id"], purchase_ev["product_id"])
            self.assertEqual(return_ev["price"], purchase_ev["price"])
            self.assertLessEqual(return_ev["quantity"], purchase_ev["quantity"])
            self.assertGreaterEqual(return_ev["quantity"], 1)


class TestGeneratorRateValidation(unittest.TestCase):
    def test_positive_rate_accepts_fraction(self):
        self.assertEqual(positive_rate("0.5"), 0.5)
        self.assertEqual(positive_rate("10"), 10.0)

    def test_positive_rate_rejects_zero_and_negative(self):
        with self.assertRaises(argparse.ArgumentTypeError):
            positive_rate("0")
        with self.assertRaises(argparse.ArgumentTypeError):
            positive_rate("-5")


class TestQueueAndWorker(unittest.TestCase):
    def test_queue_full_waits_for_space_and_task_done(self):
        async def run_queue_check():
            q: asyncio.Queue[int] = asyncio.Queue(maxsize=1)
            await q.put(1)

            put_task = asyncio.create_task(q.put(2))
            await asyncio.sleep(0.02)
            self.assertFalse(put_task.done())

            first = await q.get()
            self.assertEqual(first, 1)
            q.task_done()

            await asyncio.wait_for(put_task, timeout=1.0)
            second = await q.get()
            self.assertEqual(second, 2)
            q.task_done()
            await asyncio.wait_for(q.join(), timeout=1.0)

        asyncio.run(run_queue_check())


class TestAPIEndpointsAndWebSockets(unittest.TestCase):
    def test_ingest_validation_and_endpoints(self):
        async def run_api_checks():
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
                # Valid event
                res_ok = await client.post("/api/v1/events", json=make_event())
                self.assertEqual(res_ok.status_code, 202)
                self.assertEqual(res_ok.json()["status"], "queued")

                # Drain the queued test item
                _ = await event_queue.get()
                event_queue.task_done()

                # Valid return event
                res_return = await client.post("/api/v1/events", json=make_event(event_type="return", price=500.0))
                self.assertEqual(res_return.status_code, 202)
                self.assertEqual(res_return.json()["status"], "queued")

                _ = await event_queue.get()
                event_queue.task_done()

                # Invalid event type
                res_bad_type = await client.post("/api/v1/events", json=make_event(event_type="refund"))
                self.assertEqual(res_bad_type.status_code, 422)

                # Negative price
                res_neg_price = await client.post("/api/v1/events", json=make_event(price=-10.0))
                self.assertEqual(res_neg_price.status_code, 422)

                # Zero quantity
                res_zero_qty = await client.post("/api/v1/events", json=make_event(quantity=0))
                self.assertEqual(res_zero_qty.status_code, 422)

                # Oversized product_name
                res_long_name = await client.post("/api/v1/events", json=make_event(product_name="X" * 200))
                self.assertEqual(res_long_name.status_code, 422)

                # Invalid timestamp
                res_bad_ts = await client.post("/api/v1/events", json=make_event(timestamp="not-a-date"))
                self.assertEqual(res_bad_ts.status_code, 422)

                # Metrics endpoint
                res_metrics = await client.get("/api/v1/metrics")
                self.assertEqual(res_metrics.status_code, 200)
                self.assertIn("rolling_revenue_60s", res_metrics.json())
                self.assertIn("returns_count", res_metrics.json())

        asyncio.run(run_api_checks())

    def test_multiple_websocket_clients_and_stale_removal(self):
        async def run_ws_checks():
            mgr = ConnectionManager(max_connections=2)
            ws1 = FakeWebSocket()
            ws2 = FakeWebSocket()
            ws_broken = FakeWebSocket(should_fail=True)

            self.assertTrue(await mgr.connect(ws1))
            self.assertTrue(await mgr.connect(ws2))
            # Third client rejected because max_connections=2
            self.assertFalse(await mgr.connect(ws_broken))
            self.assertTrue(ws_broken.closed)

            await mgr.broadcast_json({"trigger": "instant_purchase", "amount": 999.0})
            self.assertEqual(len(ws1.sent_messages), 1)
            self.assertEqual(len(ws2.sent_messages), 1)
            self.assertEqual(ws1.sent_messages[0]["trigger"], "instant_purchase")

            # Disconnect ws2, add failing client, verify stale client is pruned
            await mgr.disconnect(ws2)
            ws_fail = FakeWebSocket(should_fail=True)
            self.assertTrue(await mgr.connect(ws_fail))
            await mgr.broadcast_json({"trigger": "periodic_refresh"})
            self.assertEqual(len(ws1.sent_messages), 2)
            self.assertNotIn(ws_fail, mgr.active_connections)

        asyncio.run(run_ws_checks())

    def test_consumer_worker_marks_task_done_and_broadcasts(self):
        async def run_worker_check():
            ws = FakeWebSocket()
            with patch("backend.app.api.websockets.manager") as mock_mgr:
                mock_mgr.active_connections = {ws}

                async def fake_broadcast(payload):
                    await ws.send_text(json.dumps(payload))

                mock_mgr.broadcast_json = fake_broadcast

                worker = asyncio.create_task(event_queue_consumer_worker())
                try:
                    await push_event(
                        EventPayload(
                            **make_event(
                                event_type="purchase",
                                product_name="<img src=x onerror=alert(1)>",
                                price=999.0,
                            )
                        )
                    )
                    await asyncio.wait_for(event_queue.join(), timeout=2.0)
                    self.assertEqual(len(ws.sent_messages), 1)
                    self.assertEqual(ws.sent_messages[0]["trigger"], "instant_purchase")
                    self.assertEqual(
                        ws.sent_messages[0]["recent_purchases"][0]["product_name"],
                        "<img src=x onerror=alert(1)>",
                    )

                    await push_event(
                        EventPayload(
                            **make_event(
                                event_type="return",
                                product_name="Returned Headphones",
                                price=499.0,
                                quantity=2,
                            )
                        )
                    )
                    await asyncio.wait_for(event_queue.join(), timeout=2.0)
                    self.assertEqual(len(ws.sent_messages), 2)
                    self.assertEqual(ws.sent_messages[1]["trigger"], "instant_return")
                    self.assertEqual(ws.sent_messages[1]["recent_purchases"][0]["event_type"], "return")
                    self.assertEqual(ws.sent_messages[1]["recent_purchases"][0]["amount"], -998.0)
                finally:
                    worker.cancel()
                    await asyncio.gather(worker, return_exceptions=True)

        asyncio.run(run_worker_check())


if __name__ == "__main__":
    unittest.main(verbosity=2)
