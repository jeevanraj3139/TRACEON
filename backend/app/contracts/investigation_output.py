from __future__ import annotations

from enum import Enum
from typing import Any
from pydantic import BaseModel, Field, field_validator


class InvestigateHypothesisStatus(str, Enum):
    PROPOSED = "PROPOSED"
    INVESTIGATING = "INVESTIGATING"
    SUPPORTED = "SUPPORTED"
    REJECTED = "REJECTED"
    UNRESOLVED = "UNRESOLVED"


class InvestigateHypothesis(BaseModel):
    hypothesis_id: str
    description: str
    failure_domain: str
    component: str = "unknown"
    supporting_evidence: list[str] = Field(default_factory=list)
    contradicting_evidence: list[str] = Field(default_factory=list)
    confidence_score: float = Field(default=0.35, ge=0.0, le=1.0)
    status: InvestigateHypothesisStatus = InvestigateHypothesisStatus.PROPOSED
    investigation_actions: list[str] = Field(default_factory=list)
    unresolved_questions: list[str] = Field(default_factory=list)

    @field_validator("confidence_score", mode="before")
    @classmethod
    def _normalize_score(cls, v: Any) -> float:
        if v is None:
            return 0.35
        if isinstance(v, dict):
            for k in ("score", "value", "confidence"):
                if k in v and isinstance(v[k], (int, float)):
                    v = v[k]
                    break
            else:
                return 0.35
        try:
            val = float(v)
        except (TypeError, ValueError):
            return 0.35
        if val > 1.0:
            val = val / 100.0
        return max(0.0, min(1.0, val))


class InvestigateOutput(BaseModel):
    investigation_id: str
    incident_id: str
    hypotheses: list[InvestigateHypothesis] = Field(default_factory=list)
    evidence_records: list[str] = Field(default_factory=list)
    investigation_timeline: list[str] = Field(default_factory=list)
    dependency_relationships: list[str] = Field(default_factory=list)
    tool_call_history: list[str] = Field(default_factory=list)
    supported_hypotheses: list[str] = Field(default_factory=list)
    rejected_hypotheses: list[str] = Field(default_factory=list)
    unresolved_hypotheses: list[str] = Field(default_factory=list)
    contradictory_evidence: list[str] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)
    suggested_diagnostic_focus: str = ""
