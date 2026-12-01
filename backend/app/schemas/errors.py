from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class ErrorDetail(BaseModel):
    """Structured error payload returned for all API failures."""

    code: str
    message: str
    details: Any | None = None


class ErrorResponse(BaseModel):
    """Standard API error envelope."""

    error: ErrorDetail
    timestamp: datetime = Field(...)
    path: str
