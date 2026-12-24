from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from pydantic import BaseModel, Field

from app.models.common import InvestigationState, ToolCallStatus


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class ToolCall(BaseModel):
    id: str
    investigation_id: str
    sequence: int
    tool_name: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    reason: str
    hypothesis_id: str | None = None
    result_summary: str = ""
    evidence_ids: list[str] = Field(default_factory=list)
    duration_ms: int = 0
    status: ToolCallStatus = ToolCallStatus.SUCCESS
    created_at: datetime = Field(default_factory=utc_now)
class TraceEvent(BaseModel):
    id: str
    investigation_id: str
    sequence: int
    event_type: str  # STATE_CHANGE, AGENT_STATUS, TOOL_CALL, HYPOTHESIS_UPDATE, EVIDENCE_ADDED, VERIFICATION, ERROR, COMPLETED
    state: InvestigationState
    message: str
    payload: dict[str, Any] = Field(default_factory=dict)
    timestamp: datetime = Field(default_factory=utc_now)


class AgentExecution(BaseModel):
    id: str
    investigation_id: str
    agent_name: str  # "OBSERVE & DETECT" | "INVESTIGATE" | "DIAGNOSE"
    cycle: int = 1
    status: str = "IDLE"  # IDLE, RUNNING, COMPLETED, FAILED, WAITING_FOR_INPUT
    current_task: str = ""
    tools_called: list[str] = Field(default_factory=list)
    evidence_discovered: list[str] = Field(default_factory=list)
    output_summary: str = ""
    output_json: dict[str, Any] = Field(default_factory=dict)
    error_message: str | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
