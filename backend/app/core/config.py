"""Application settings and constants."""

import os
from typing import List
from pydantic import BaseModel


def _parse_cors_origins(raw: str | None) -> List[str]:
    if not raw:
        return ["http://127.0.0.1:8000", "http://localhost:8000"]
    return [origin.strip() for origin in raw.split(",") if origin.strip()]


class Settings(BaseModel):
    app_name: str = "E-Commerce Real-Time Analytics Engine"
    app_version: str = "1.0.0"
    window_seconds: int = int(os.getenv("WINDOW_SECONDS", "60"))
    broadcast_interval_seconds: float = float(os.getenv("BROADCAST_INTERVAL_SECONDS", "1.0"))
    queue_max_size: int = int(os.getenv("QUEUE_MAX_SIZE", "20000"))
    max_ws_connections: int = int(os.getenv("MAX_WS_CONNECTIONS", "100"))
    cors_origins: List[str] = _parse_cors_origins(os.getenv("CORS_ORIGINS"))


settings = Settings()
