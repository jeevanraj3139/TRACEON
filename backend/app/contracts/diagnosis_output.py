from __future__ import annotations

from enum import Enum
from typing import Any
from pydantic import BaseModel, Field, field_validator

from app.contracts.investigation_request import InvestigationRequest
from app.models.common import FailureClass, Severity
from app.models.report import CausalLink, ConfidenceBreakdown, RejectedHypothesisSummary, TimelineEntry


class DiagnosticStatus(str, Enum):
    CONFIRMED = "CONFIRMED"
    PROBABLE = "PROBABLE"
    INCONCLUSIVE = "INCONCLUSIVE"
    FALSE_ALARM = "FALSE_ALARM"


class DiagnoseOutput(BaseModel):
    incident_id: str
    diagnostic_status: DiagnosticStatus
    root_cause: str
    root_cause_evidence_ids: list[str] = Field(default_factory=list)
    failure_domain: FailureClass = FailureClass.UNKNOWN
    severity: Severity = Severity.SEV3
    first_affected_component: str
    causal_chain: list[CausalLink] = Field(default_factory=list)
    supporting_evidence: list[str] = Field(default_factory=list)
    contradicting_evidence: list[str] = Field(default_factory=list)
    rejected_hypotheses: list[RejectedHypothesisSummary] = Field(default_factory=list)
    unresolved_hypotheses: list[str] = Field(default_factory=list)
    confidence_score: float = Field(default=0.0, ge=0.0, le=1.0)
    confidence_breakdown: ConfidenceBreakdown = Field(default_factory=ConfidenceBreakdown)
    evidence_coverage: float = Field(default=0.0, ge=0.0, le=1.0)
    missing_evidence: list[str] = Field(default_factory=list)
    dependency_path: list[str] = Field(default_factory=list)
    incident_timeline: list[TimelineEntry] = Field(default_factory=list)
    diagnostic_summary: str = ""
    needs_more_investigation: bool = False
    investigation_request: InvestigationRequest | None = None

    @field_validator("confidence_score", "evidence_coverage", mode="before")
    @classmethod
    def _normalize_unit_float(cls, v: Any) -> float:
        if v is None:
            return 0.0
        if isinstance(v, dict):
            for k in ("score", "value", "coverage", "ratio"):
                if k in v and isinstance(v[k], (int, float)):
                    v = v[k]
                    break
            else:
                return 0.0
        try:
            val = float(v)
        except (TypeError, ValueError):
            return 0.0
        if val > 1.0:
            val = val / 100.0
        return max(0.0, min(1.0, val))
