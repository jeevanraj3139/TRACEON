from __future__ import annotations

from typing import Any
from pydantic import BaseModel, Field

from app.models.common import EvidenceStance, FailureClass, TriageClassification


class TriageOutput(BaseModel):
    classification: TriageClassification
    failure_domain: FailureClass
    first_affected_component: str
    rationale: str
    cited_evidence_ids: list[str] = Field(default_factory=list)


class HypothesisDraft(BaseModel):
    statement: str
    failure_class: FailureClass
    component: str
    confirming_predictions: list[str] = Field(default_factory=list)
    refuting_predictions: list[str] = Field(default_factory=list)


class HypothesizeOutput(BaseModel):
    hypotheses: list[HypothesisDraft] = Field(..., min_length=1, max_length=6)


class PlanOutput(BaseModel):
    action: str = Field(default="CALL_TOOL", pattern=r"^(CALL_TOOL|CHALLENGE|STOP)$")
    tool_name: str = ""
    arguments: dict[str, Any] = Field(default_factory=dict)
    reason: str = ""
    hypothesis_id: str | None = None


class HypothesisAssessment(BaseModel):
    hypothesis_id: str
    stance: EvidenceStance
    rationale: str
    refutes_hypothesis: bool = False


class EvaluateOutput(BaseModel):
    assessments: list[HypothesisAssessment] = Field(default_factory=list)
    new_hypotheses: list[HypothesisDraft] = Field(default_factory=list)
    summary: str = ""


class ChallengeOutput(BaseModel):
    tool_name: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    reason: str
    hypothesis_id: str


class ClaimDraft(BaseModel):
    statement: str
    evidence_ids: list[str] = Field(default_factory=list)


class CausalLinkDraft(BaseModel):
    source_component: str
    target_component: str
    mechanism: str
    source_timestamp: str | None = None
    target_timestamp: str | None = None
    evidence_ids: list[str] = Field(default_factory=list)


class MissingEvidenceDraft(BaseModel):
    description: str
    how_to_obtain: str


class ReportSynthesisOutput(BaseModel):
    root_causes: list[ClaimDraft] = Field(default_factory=list)
    symptom_vs_actual_cause: str
    causal_chain: list[CausalLinkDraft] = Field(default_factory=list)
    missing_evidence: list[MissingEvidenceDraft] = Field(default_factory=list)
    suggested_next_checks: list[str] = Field(default_factory=list)


class ClaimAuditItem(BaseModel):
    claim_id: str
    supported: bool
    reason: str


class ClaimAuditOutput(BaseModel):
    audits: list[ClaimAuditItem] = Field(default_factory=list)
