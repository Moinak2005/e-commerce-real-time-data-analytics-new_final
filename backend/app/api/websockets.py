"""WebSocket manager and streaming broadcaster for live analytics."""

import asyncio
import json
import logging
from typing import Set

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, status
from backend.app.core.config import settings
from backend.app.services.aggregator import aggregator
from backend.app.services.queue import get_next_event, mark_event_done

logger = logging.getLogger("analytics.websocket")
router = APIRouter(tags=["WebSocket Stream"])


class ConnectionManager:
    def __init__(self, max_connections: int = settings.max_ws_connections):
        self.active_connections: Set[WebSocket] = set()
        self.max_connections = max_connections
        self._lock = asyncio.Lock()

    async def connect(self, websocket: WebSocket) -> bool:
        async with self._lock:
            if len(self.active_connections) >= self.max_connections:
                await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
                logger.warning("Connection rejected: max WebSocket client limit reached.")
                return False

        await websocket.accept()
        async with self._lock:
            self.active_connections.add(websocket)
        logger.info(f"Client connected. Active clients: {len(self.active_connections)}")
        return True

    async def disconnect(self, websocket: WebSocket):
        async with self._lock:
            self.active_connections.discard(websocket)
        logger.info(f"Client disconnected. Active clients: {len(self.active_connections)}")

    async def broadcast_json(self, data: dict):
        async with self._lock:
            if not self.active_connections:
                return
            connections = list(self.active_connections)

        text = json.dumps(data)
        stale_connections = []

        for connection in connections:
            try:
                await asyncio.wait_for(connection.send_text(text), timeout=2.0)
            except Exception:
                stale_connections.append(connection)

        if stale_connections:
            async with self._lock:
                for stale in stale_connections:
                    self.active_connections.discard(stale)


manager = ConnectionManager()


@router.websocket("/ws/analytics")
async def websocket_analytics_endpoint(websocket: WebSocket):
    """Real-time bi-directional WebSocket connection for metrics and instant order feeds."""
    accepted = await manager.connect(websocket)
    if not accepted:
        return

    try:
        # Send initial snapshot immediately upon connection
        initial_snapshot = aggregator.get_snapshot()
        await websocket.send_text(json.dumps(initial_snapshot.model_dump()))

        # Keep alive loop
        while True:
            data = await websocket.receive_text()
            if data == "ping":
                await websocket.send_text(json.dumps({"type": "pong"}))
    except WebSocketDisconnect:
        await manager.disconnect(websocket)
    except Exception as exc:
        logger.warning(f"WebSocket error: {exc}")
        await manager.disconnect(websocket)


async def event_queue_consumer_worker():
    """Consumes incoming events from the in-memory queue and updates the aggregator."""
    logger.info("Event queue consumer worker started.")
    while True:
        try:
            event = await get_next_event()
            try:
                snapshot, is_ticker_event = aggregator.record_event(event)

                # Instant push to clients when a purchase or return occurs
                if is_ticker_event and manager.active_connections:
                    payload = snapshot.model_dump()
                    payload["trigger"] = "instant_return" if event.event_type == "return" else "instant_purchase"
                    await manager.broadcast_json(payload)
            finally:
                mark_event_done()

        except asyncio.CancelledError:
            logger.info("Event consumer worker cancelled.")
            raise
        except Exception as exc:
            logger.error(f"Error in event consumer: {exc}", exc_info=True)
            await asyncio.sleep(0.05)


async def metrics_broadcaster_worker():
    """Periodically broadcasts latest metrics snapshot to all connected dashboards."""
    logger.info("Periodic metrics broadcaster worker started.")
    while True:
        try:
            await asyncio.sleep(settings.broadcast_interval_seconds)
            if manager.active_connections:
                snapshot = aggregator.get_snapshot()
                payload = snapshot.model_dump()
                payload["trigger"] = "periodic_refresh"
                await manager.broadcast_json(payload)
        except asyncio.CancelledError:
            logger.info("Metrics broadcaster worker cancelled.")
            raise
        except Exception as exc:
            logger.error(f"Error in metrics broadcaster: {exc}", exc_info=True)
