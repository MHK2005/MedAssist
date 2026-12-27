"""Response models shared across endpoints."""

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str = Field(description="ok when the process is serving requests")
    app: str
    version: str
    environment: str
    database: str = Field(
        description="connected, unreachable, or not_configured",
    )


class ErrorResponse(BaseModel):
    detail: str
