"""In-memory event queue manager (asyncio.Queue).

Acts as the lightweight message broker for the pure-Python Option C prototype.
"""

import asyncio
from backend.app.core.config import settings
from backend.app.models.event import EventPayload

event_queue: asyncio.Queue[EventPayload] = asyncio.Queue(maxsize=settings.queue_max_size)


async def push_event(event: EventPayload) -> None:
    """Non-blocking put if space allows, or wait if full."""
    try:
        event_queue.put_nowait(event)
    except asyncio.QueueFull:
        await event_queue.put(event)


async def get_next_event() -> EventPayload:
    """Consume the next event from the queue."""
    return await event_queue.get()

