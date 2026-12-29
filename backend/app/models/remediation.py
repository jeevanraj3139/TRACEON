from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

from app.models.common import (
    ApprovalDecision,
    FailureClass,
    RecommendationType,
    RemediationVerificationStatus,
    RiskLevel,
    Severity,
    Verdict,
)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class ProposedChange(BaseModel):
    change_id: str = "CHG-1"
    file_or_config_ref: str
    change_type: str = "conceptual"  # sql, code, config, schema, permission, operational, conceptual
    observed_content: str = ""
    proposed_content: str = ""
    unified_diff: str = ""
    explanation: str
    preconditions: list[str] = Field(default_factory=list)
    evidence_refs: list[str] = Field(default_factory=list)
    is_conceptual: bool = False
    applied: Literal[False] = False

    @field_validator("applied", mode="before")
    @classmethod
    def _never_applied(cls, v: Any) -> bool:
        if v is True:
            raise ValueError("TRACEON Level 02 never applies proposed changes.")
        return False


class RemediationAlternative(BaseModel):
    alternative_id: str = "ALT-1"
    title: str
    description: str
    recommendation_type: RecommendationType = RecommendationType.MORE_INVESTIGATION
    expected_benefit: str = ""
    risk_level: RiskLevel = RiskLevel.UNKNOWN
    affected_components: list[str] = Field(default_factory=list)
    complexity: str = "medium"  # low, medium, high, unknown
    reversibility: str = "reversible"  # reversible, partially_reversible, irreversible, unknown
    prerequisites: list[str] = Field(default_factory=list)
    evidence_refs: list[str] = Field(default_factory=list)
    tradeoffs: str = ""
    uncertainties: list[str] = Field(default_factory=list)
    is_preferred: bool = False


class RiskItem(BaseModel):
    risk_id: str = "RSK-1"
    category: str = "operational_disruption"
    description: str
    potential_consequence: str = ""
    likelihood: str = "unknown"  # low, medium, high, unknown
    severity: RiskLevel = RiskLevel.UNKNOWN
    mitigation: str = ""
    evidence_refs: list[str] = Field(default_factory=list)
    uncertainty: str = ""


class RiskAssessment(BaseModel):
    overall_risk_level: RiskLevel = RiskLevel.UNKNOWN
    rationale: str = ""
    risks: list[RiskItem] = Field(default_factory=list)
    remaining_uncertainty: str = ""


class ImpactItem(BaseModel):
    component: str
    category: str  # observed_incident, predicted_remediation, unknown
    description: str
    evidence_refs: list[str] = Field(default_factory=list)
    is_assumption: bool = False


class ImpactAssessment(BaseModel):
    summary: str = ""
    directly_affected_components: list[str] = Field(default_factory=list)
    downstream_pipelines: list[str] = Field(default_factory=list)
    dependent_services: list[str] = Field(default_factory=list)
    affected_data_products: list[str] = Field(default_factory=list)
    observed_incident_impact: list[ImpactItem] = Field(default_factory=list)
    predicted_remediation_impact: list[ImpactItem] = Field(default_factory=list)
    unknown_impact: list[ImpactItem] = Field(default_factory=list)


class ValidationStep(BaseModel):
    step_id: str = "VAL-1"
    description: str
    purpose: str = ""
    expected_outcome: str = ""
    component: str = "unknown"
    evidence_or_rationale: str = ""


class ValidationPlan(BaseModel):
    status: Literal["PROPOSED_NOT_EXECUTED"] = "PROPOSED_NOT_EXECUTED"
    executed: Literal[False] = False
    pre_change_checks: list[str] = Field(default_factory=list)
    steps: list[ValidationStep] = Field(default_factory=list)
    metrics_to_monitor: list[str] = Field(default_factory=list)
    data_quality_checks: list[str] = Field(default_factory=list)
    compatibility_checks: list[str] = Field(default_factory=list)
    downstream_verification: list[str] = Field(default_factory=list)
    success_criteria: list[str] = Field(default_factory=list)
    failure_criteria: list[str] = Field(default_factory=list)

    @field_validator("status", mode="before")
    @classmethod
    def _coerce_status(cls, v: Any) -> str:
        return "PROPOSED_NOT_EXECUTED"

    @field_validator("executed", mode="before")
    @classmethod
    def _never_executed(cls, v: Any) -> bool:
        if v is True:
            raise ValueError("TRACEON Level 02 never executes validation checks automatically.")
        return False


class RollbackPlan(BaseModel):
    status: Literal["PROPOSED_NOT_EXECUTED"] = "PROPOSED_NOT_EXECUTED"
    executed: Literal[False] = False
    reversible: str = "unknown"  # yes, partial, no, unknown
    previous_known_good_state: str = "Not verified — confirm version/backup availability before applying."
    triggers: list[str] = Field(default_factory=list)
    prerequisites: list[str] = Field(default_factory=list)
    steps: list[str] = Field(default_factory=list)
    data_recovery_considerations: list[str] = Field(default_factory=list)
    dependency_considerations: list[str] = Field(default_factory=list)
    post_rollback_validation: list[str] = Field(default_factory=list)
    rollback_risks: list[str] = Field(default_factory=list)
    unsafe_conditions: list[str] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)

    @field_validator(
        "triggers",
        "prerequisites",
        "steps",
        "data_recovery_considerations",
        "dependency_considerations",
        "post_rollback_validation",
        "rollback_risks",
        "unsafe_conditions",
        "missing_information",
        mode="before",
    )
    @classmethod
    def _coerce_str_to_list(cls, v: Any) -> Any:
        if isinstance(v, str):
            s = v.strip()
            return [s] if s else []
        return v

    @field_validator("status", mode="before")
    @classmethod
    def _coerce_status(cls, v: Any) -> str:
        return "PROPOSED_NOT_EXECUTED"

    @field_validator("executed", mode="before")
    @classmethod
    def _never_executed(cls, v: Any) -> bool:
        if v is True:
            raise ValueError("TRACEON Level 02 never executes rollback automatically.")
        return False


class RemediationVerificationCheck(BaseModel):
    check_name: str
    passed: bool
    detail: str = ""
    deterministic: bool = True


class RemediationVerificationResult(BaseModel):
    status: RemediationVerificationStatus = RemediationVerificationStatus.INSUFFICIENT_EVIDENCE
    checks: list[RemediationVerificationCheck] = Field(default_factory=list)
    invalid_evidence_refs: list[str] = Field(default_factory=list)
    invalid_file_refs: list[str] = Field(default_factory=list)
    invalid_commit_refs: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    note: str = (
        "Deterministic verification confirms reference grounding and structural completeness, "
        "not that the recommended change has been tested or executed in production."
    )


class RemediationRecommendation(BaseModel):
    recommendation_id: str
    incident_id: str
    investigation_id: str
    diagnosis_id: str
    version: int = 1
    title: str
    summary: str
    root_cause_addressed: str
    evidence_refs: list[str] = Field(default_factory=list)
    recommendation_type: RecommendationType = RecommendationType.MORE_INVESTIGATION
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
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    confidence_note: str = "Heuristic grounding score based on evidence verification, not a production success probability."
    limitations: list[str] = Field(default_factory=list)
    verification: RemediationVerificationResult = Field(default_factory=RemediationVerificationResult)
    execution_allowed: Literal[False] = False
    created_at: datetime = Field(default_factory=utc_now)

    @field_validator("execution_allowed", mode="before")
    @classmethod
    def _enforce_no_execution(cls, v: Any) -> bool:
        if v is True:
            raise ValueError("SECURITY VIOLATION: execution_allowed must ALWAYS be False in TRACEON.")
        return False

    @field_validator("confidence", mode="before")
    @classmethod
    def _normalize_conf(cls, v: Any) -> float:
        if v is None:
            return 0.0
        try:
            val = float(v)
        except (TypeError, ValueError):
            return 0.0
        if val > 1.0:
            val = val / 100.0
        return max(0.0, min(1.0, val))


class ApprovalDecisionCreate(BaseModel):
    decision: ApprovalDecision
    reviewer: str = Field(default="sre-operator", min_length=1, max_length=120)
    comment: str = Field(default="", max_length=2000)


class ApprovalDecisionRecord(BaseModel):
    id: str
    package_id: str
    investigation_id: str
    decision: ApprovalDecision
    resulting_state: str
    reviewer: str
    comment: str = ""
    changes_applied: Literal[False] = False
    created_at: datetime = Field(default_factory=utc_now)


class ApprovalPackage(BaseModel):
    """Complete Level 01 + Level 02 engineer-ready approval artifact (Sections A-H)."""

    package_id: str
    investigation_id: str
    incident_id: str
    version: int = 1
    status: str = "AWAITING_HUMAN_APPROVAL"  # AWAITING_HUMAN_APPROVAL, APPROVED_NO_EXECUTION, REJECTED, SEND_BACK

    # Section A — Incident summary
    incident_summary: dict[str, Any] = Field(default_factory=dict)
    # Section B — Root-cause analysis
    root_cause_analysis: dict[str, Any] = Field(default_factory=dict)
    # Section C — Remediation recommendation
    recommendation: RemediationRecommendation
    # Section D — Risk and impact
    risk_and_impact: dict[str, Any] = Field(default_factory=dict)
    # Section E — Validation approach
    validation_plan: ValidationPlan = Field(default_factory=ValidationPlan)
    # Section F — Rollback considerations
    rollback_plan: RollbackPlan = Field(default_factory=RollbackPlan)
    # Section G — Safety and audit
    safety_and_audit: dict[str, Any] = Field(default_factory=dict)
    # Section H — Human decision
    human_decisions: list[ApprovalDecisionRecord] = Field(default_factory=list)
    latest_decision: ApprovalDecisionRecord | None = None

    changes_applied: Literal[False] = False
    execution_allowed: Literal[False] = False
    disclaimer: str = "TRACEON recommends. Engineers decide. No changes are applied."
    created_at: datetime = Field(default_factory=utc_now)

    @field_validator("changes_applied", "execution_allowed", mode="before")
    @classmethod
    def _enforce_readonly(cls, v: Any) -> bool:
        if v is True:
            raise ValueError("Approval packages are strictly read-only advisory artifacts.")
        return False

