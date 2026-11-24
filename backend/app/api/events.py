"""Event ingestion endpoints."""

from fastapi import APIRouter, status
from backend.app.models.event import EventPayload, IngestResponse, MetricsSnapshot
from backend.app.services.aggregator import aggregator
from backend.app.services.queue import push_event

router = APIRouter(prefix="/api/v1", tags=["Events & Analytics"])


@router.post(
    "/events",
    response_model=IngestResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Ingest simulated e-commerce event",
)
async def ingest_event(event: EventPayload):
    """Ingests an event asynchronously into the in-memory broker queue."""
    await push_event(event)
    return IngestResponse(status="queued", event_id=event.event_id)


@router.get(
    "/metrics",
    response_model=MetricsSnapshot,
    summary="Get current analytics snapshot via REST",
)
def get_metrics():
    """Retrieve instant snapshot of in-memory real-time metrics."""
    return aggregator.get_snapshot()
