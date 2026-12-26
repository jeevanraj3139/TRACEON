from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from pydantic import BaseModel, Field, field_validator

from app.models.common import (
    ConfidenceLevel,
    HumanReviewDecision,
    Severity,
    TriageClassification,
    Verdict,
)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class SeverityRuleFired(BaseModel):
    rule_id: str
    description: str
    matched: bool
    detail: str


class Claim(BaseModel):
    id: str
    statement: str
    evidence_ids: list[str] = Field(default_factory=list)
    verified: bool = False
    verification_status: str = "PENDING"  # VERIFIED, UNVERIFIED, DOWNGRADED
    verification_notes: list[str] = Field(default_factory=list)


class CausalLink(BaseModel):
    source_component: str
    target_component: str
    mechanism: str
    source_timestamp: str | None = None
    target_timestamp: str | None = None
    dependency_path: list[str] = Field(default_factory=list)
    evidence_ids: list[str] = Field(default_factory=list)
    verified: bool = False
    verification_note: str = ""


class TimelineEntry(BaseModel):
    timestamp: str
    component: str
    event: str
    evidence_id: str


class ConfidenceBreakdown(BaseModel):
    note: str = "Heuristic score based on evidence coverage and verification checks, not a calibrated probability."
    level: ConfidenceLevel = ConfidenceLevel.INSUFFICIENT
    score: float = Field(default=0.0, ge=0.0, le=1.0)
    independent_sources_count: int = 0
    direct_mechanism_found: bool = False
    contradictions_count: int = 0
    alternatives_ruled_out: int = 0
    refutation_checks_survived: int = 0
    missing_data_penalties: int = 0
    factors: list[str] = Field(default_factory=list)

    @field_validator("score", mode="before")
    @classmethod
    def _normalize_score(cls, v: Any) -> float:
        if v is None:
            return 0.0
        try:
            val = float(v)
        except (TypeError, ValueError):
            return 0.0
        if val > 1.0:
            val = val / 100.0
        return max(0.0, min(1.0, val))

    @field_validator("level", mode="before")
    @classmethod
    def _normalize_level(cls, v: Any) -> ConfidenceLevel:
        if isinstance(v, ConfidenceLevel):
            return v
        if isinstance(v, str):
            low = v.strip().lower()
            for member in ConfidenceLevel:
                if member.value.lower() == low:
                    return member
        return ConfidenceLevel.INSUFFICIENT


class RejectedHypothesisSummary(BaseModel):
    hypothesis_id: str
    statement: str
    failure_class: str
    reason: str
    contradicting_evidence_ids: list[str] = Field(default_factory=list)


class MissingEvidenceItem(BaseModel):
    description: str
    how_to_obtain: str


class DiagnosticReport(BaseModel):
    investigation_id: str
    incident_id: str
    classification: TriageClassification
    severity: Severity
    severity_rules_fired: list[SeverityRuleFired] = Field(default_factory=list)
    first_affected_component: str
    verdict: Verdict
    root_causes: list[Claim] = Field(default_factory=list)
    symptom_vs_actual_cause: str
    causal_chain: list[CausalLink] = Field(default_factory=list)
    timeline: list[TimelineEntry] = Field(default_factory=list)
    blast_radius: list[str] = Field(default_factory=list)
    supporting_evidence: list[str] = Field(default_factory=list)
    contradicting_evidence: list[str] = Field(default_factory=list)
    rejected_hypotheses: list[RejectedHypothesisSummary] = Field(default_factory=list)
    unresolved_hypotheses: list[str] = Field(default_factory=list)
    missing_evidence: list[MissingEvidenceItem] = Field(default_factory=list)
    confidence: ConfidenceBreakdown = Field(default_factory=ConfidenceBreakdown)
    suggested_next_checks: list[str] = Field(default_factory=list)
    simulated: bool = True
    generated_at: datetime = Field(default_factory=utc_now)


class HumanReviewCreate(BaseModel):
    decision: HumanReviewDecision
    reviewer: str = Field(default="human-operator", min_length=1, max_length=100)
    note: str = Field(default="", max_length=2000)


class HumanReview(BaseModel):
    id: str
    investigation_id: str
    decision: HumanReviewDecision
    reviewer: str
    note: str
    created_at: datetime = Field(default_factory=utc_now)
