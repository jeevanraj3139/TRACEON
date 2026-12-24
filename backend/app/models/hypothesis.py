from __future__ import annotations

from datetime import datetime, timezone
from pydantic import BaseModel, Field

from app.models.common import EvidenceStance, FailureClass, HypothesisStatus


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class HypothesisStatusChange(BaseModel):
    from_status: HypothesisStatus | None = None
    to_status: HypothesisStatus
    reason: str
    timestamp: datetime = Field(default_factory=utc_now)


class HypothesisEvidenceLink(BaseModel):
    evidence_id: str
    stance: EvidenceStance
    rationale: str


class Hypothesis(BaseModel):
    id: str
    investigation_id: str
    statement: str
    failure_class: FailureClass
    component: str
    confirming_predictions: list[str] = Field(default_factory=list)
    refuting_predictions: list[str] = Field(default_factory=list)
    supporting_evidence_ids: list[str] = Field(default_factory=list)
    contradicting_evidence_ids: list[str] = Field(default_factory=list)
    neutral_evidence_ids: list[str] = Field(default_factory=list)
    evidence_links: list[HypothesisEvidenceLink] = Field(default_factory=list)
    status: HypothesisStatus = HypothesisStatus.PROPOSED
    score: float = Field(default=0.35, ge=0.0, le=1.0)
    status_history: list[HypothesisStatusChange] = Field(default_factory=list)
    challenge_run: bool = False
    challenge_survived: bool | None = None
