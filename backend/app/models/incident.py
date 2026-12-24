from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from pydantic import BaseModel, Field


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class IncidentCreate(BaseModel):
    signal_title: str = Field(..., min_length=3, max_length=200)
    signal_source: str = Field(default="monitoring_alert", min_length=2, max_length=100)
    signal_payload: dict[str, Any] = Field(default_factory=dict)
    bundle_id: str = Field(..., min_length=1, max_length=128)


class Incident(BaseModel):
    id: str
    signal_title: str
    signal_source: str
    signal_payload: dict[str, Any] = Field(default_factory=dict)
    bundle_id: str
    bundle_hash: str = ""
    status: str = "OPEN"
    created_at: datetime = Field(default_factory=utc_now)


class ScenarioInfo(BaseModel):
    bundle_id: str
    name: str
    description: str
    fault_type: str
    seed: int
    simulated: bool = True
    held_out: bool = False
    bundle_hash: str = ""
    created_at: datetime | None = None


class ScenarioGenerateRequest(BaseModel):
    fault_type: str = Field(..., min_length=2, max_length=64)
    seed: int = Field(default=42, ge=0, le=999999)
    bundle_id: str | None = Field(default=None, max_length=128)
