"""In-memory event queue manager (asyncio.Queue).

Acts as the lightweight message broker for the pure-Python Option C prototype.
"""

import asyncio
from backend.app.core.config import settings
from backend.app.models.event import EventPayload

event_queue: asyncio.Queue[EventPayload] = asyncio.Queue(maxsize=settings.queue_max_size)


async def push_event(event: EventPayload) -> None:
    """Add an event, waiting if the queue is full."""
    try:
        event_queue.put_nowait(event)
    except asyncio.QueueFull:
        await event_queue.put(event)


async def get_next_event() -> EventPayload:
    """Retrieve the next event from the queue."""
    return await event_queue.get()


def mark_event_done() -> None:
    """Mark a retrieved event as processed."""
    event_queue.task_done()
