"""FastAPI Real-Time Analytics Server Entry Point."""

import asyncio
import sys
from contextlib import asynccontextmanager
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend.app.api.events import router as events_router
from backend.app.api.websockets import (
    event_queue_consumer_worker,
    metrics_broadcaster_worker,
    router as ws_router,
)
from backend.app.core.config import settings

BASE_DIR = Path(__file__).resolve().parent.parent
DASHBOARD_DIR = BASE_DIR / "dashboard"


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: spawn background async workers
    consumer_task = asyncio.create_task(event_queue_consumer_worker())
    broadcaster_task = asyncio.create_task(metrics_broadcaster_worker())
    print("=" * 60)
    print(f"✨ {settings.app_name} v{settings.app_version} is LIVE")
    print("🚀 In-Memory Pipeline & WebSocket Server Ready")
    print("📊 Dashboard URL: http://127.0.0.1:8000/")
    print("=" * 60)

    yield

    # Shutdown: cancel workers
    consumer_task.cancel()
    broadcaster_task.cancel()
    await asyncio.gather(consumer_task, broadcaster_task, return_exceptions=True)
    print("🛑 In-memory analytics workers stopped cleanly.")


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="Real-time e-commerce stream processing engine (Option C: Pure Python Prototype)",
    lifespan=lifespan,
)

# Enable CORS for configured origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)

# Register routers
app.include_router(events_router)
app.include_router(ws_router)

# Mount static files if dashboard directory exists
if DASHBOARD_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(DASHBOARD_DIR)), name="static")


@app.get("/", include_in_schema=False)
async def serve_dashboard():
    index_path = DASHBOARD_DIR / "index.html"
    if index_path.exists():
        return FileResponse(str(index_path))
    return {
        "status": "online",
        "service": settings.app_name,
        "docs_url": "/docs",
        "dashboard": "Place index.html in /dashboard directory",
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("backend.main:app", host="127.0.0.1", port=8000, reload=True)
