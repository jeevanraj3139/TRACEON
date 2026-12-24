from __future__ import annotations

from datetime import datetime, timezone
from pydantic import BaseModel, Field


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class TrustFlag(BaseModel):
    flag_type: str  # e.g., "PROMPT_INJECTION_DETECTED", "REDACTED_SECRET", "REDACTED_PII"
    severity: str = "WARNING"
    detail: str


class Evidence(BaseModel):
    id: str  # EV-<investigation>-<n>
    investigation_id: str
    source_type: str
    source_reference: str  # file:line_range, commit_hash, row_range
    event_timestamp: str | None = None
    retrieved_at: datetime = Field(default_factory=utc_now)
    tool_call_id: str
    redacted_content: str
    content_hash: str
    simulated: bool = True
    trust_flags: list[TrustFlag] = Field(default_factory=list)
    metadata: dict[str, str | int | float | bool] = Field(default_factory=dict)
