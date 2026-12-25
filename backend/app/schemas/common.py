"""Common response schemas (health, status, AI readiness)."""

from typing import List

from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str
    app_name: str
    environment: str
    database: str
    redis: str
    configured_ai_providers: List[str]
    available_connectors: List[str]
