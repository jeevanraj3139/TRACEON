from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

from app.models.common import RecommendationType, RiskLevel
from app.models.remediation import (
    ImpactAssessment,
    ProposedChange,
    RemediationAlternative,
    RiskAssessment,
    RollbackPlan,
    ValidationPlan,
)


class RecommendOutput(BaseModel):
    """Structured LLM contract returned by the CrewAI RECOMMEND agent."""

    title: str
    summary: str
    root_cause_addressed: str
    recommendation_type: RecommendationType = RecommendationType.MORE_INVESTIGATION
    evidence_refs: list[str] = Field(default_factory=list)
    affected_components: list[str] = Field(default_factory=list)
    proposed_changes: list[ProposedChange] = Field(default_factory=list)
    prerequisites: list[str] = Field(default_factory=list)
    recommended_steps: list[str] = Field(default_factory=list)
    alternatives: list[RemediationAlternative] = Field(default_factory=list)
    selection_rationale: str = ""
    risk_assessment: RiskAssessment = Field(default_factory=RiskAssessment)
    impact_assessment: ImpactAssessment = Field(default_factory=ImpactAssessment)
    validation_plan: ValidationPlan = Field(default_factory=ValidationPlan)
    rollback_plan: RollbackPlan = Field(default_factory=RollbackPlan)
    assumptions: list[str] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)
    confidence: float = Field(default=0.5, ge=0.0, le=1.0)
    limitations: list[str] = Field(default_factory=list)
    execution_allowed: Literal[False] = False

    @field_validator("execution_allowed", mode="before")
    @classmethod
    def _never_execute(cls, v: Any) -> bool:
        return False

    @field_validator("recommendation_type", mode="before")
    @classmethod
    def _safe_rec_type(cls, v: Any) -> RecommendationType:
        if isinstance(v, RecommendationType):
            return v
        if isinstance(v, str):
            low = v.strip().lower().replace(" ", "_").replace("-", "_")
            for m in RecommendationType:
                if m.value == low:
                    return m
        return RecommendationType.MORE_INVESTIGATION

    @field_validator("confidence", mode="before")
    @classmethod
    def _norm_conf(cls, v: Any) -> float:
        if v is None:
            return 0.5
        try:
            val = float(v)
        except (TypeError, ValueError):
            return 0.5
        if val > 1.0:
            val = val / 100.0
        return max(0.0, min(1.0, val))


def normalize_risk_level(v: Any) -> RiskLevel:
    if isinstance(v, RiskLevel):
        return v
    if isinstance(v, str):
        up = v.strip().upper()
        for m in RiskLevel:
            if m.value == up:
                return m
    return RiskLevel.UNKNOWN

