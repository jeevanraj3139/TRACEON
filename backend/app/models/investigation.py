from __future__ import annotations

from datetime import datetime, timezone
from pydantic import BaseModel, Field

from app.models.common import (
    BudgetConfig,
    BudgetUsage,
    FailureClass,
    InvestigationState,
    Severity,
    TriageClassification,
    Verdict,
)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Investigation(BaseModel):
    id: str
    incident_id: str
    bundle_id: str
    bundle_hash: str
    state: InvestigationState = InvestigationState.INTAKE
    classification: TriageClassification | None = None
    severity: Severity | None = None
    failure_domain: FailureClass | None = None
    first_affected_component: str | None = None
    verdict: Verdict | None = None
    budget_config: BudgetConfig = Field(default_factory=BudgetConfig)
    budget_usage: BudgetUsage = Field(default_factory=BudgetUsage)
    model_name: str = ""
    prompt_version: str = "v1.0"
    config_hash: str = ""
    replay_mode: bool = False
    recording_id: str | None = None
    error_message: str | None = None
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class GraphNode(BaseModel):
    id: str
    label: str
    layer: int = 0
    component_type: str = "service"
    status: str = "HEALTHY"  # ROOT_CAUSE, FIRST_AFFECTED, AFFECTED, HEALTHY
    evidence_ids: list[str] = Field(default_factory=list)


class GraphEdge(BaseModel):
    id: str
    source: str
    target: str
    relationship: str = "feeds"
    is_causal_path: bool = False
    evidence_ids: list[str] = Field(default_factory=list)
    mechanism: str = ""


class InvestigationGraph(BaseModel):
    investigation_id: str
    nodes: list[GraphNode] = Field(default_factory=list)
    edges: list[GraphEdge] = Field(default_factory=list)
