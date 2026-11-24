"""Application settings and constants."""

from pydantic import BaseModel


class Settings(BaseModel):
    app_name: str = "E-Commerce Real-Time Analytics Engine"
    app_version: str = "1.0.0"
    window_seconds: int = 60
    broadcast_interval_seconds: float = 1.0
    queue_max_size: int = 20000


settings = Settings()

