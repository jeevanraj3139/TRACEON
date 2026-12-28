from __future__ import annotations

from enum import Enum
from pydantic import BaseModel, Field


class InvestigationState(str, Enum):
    INTAKE = "INTAKE"
    TRIAGE = "TRIAGE"
    HYPOTHESIZE = "HYPOTHESIZE"
    PLAN = "PLAN"
    ACT = "ACT"
    EVALUATE = "EVALUATE"
    CHALLENGE = "CHALLENGE"
    VERIFY = "VERIFY"
    REPORT = "REPORT"
    AWAITING_HUMAN_REVIEW = "AWAITING_HUMAN_REVIEW"
    RECOMMEND = "RECOMMEND"
    APPROVAL_PACKAGE = "APPROVAL_PACKAGE"
    AWAITING_HUMAN_APPROVAL = "AWAITING_HUMAN_APPROVAL"
    APPROVED_NO_EXECUTION = "APPROVED_NO_EXECUTION"
    REJECTED = "REJECTED"
    SEND_BACK = "SEND_BACK"
    FAILED = "FAILED"


class TriageClassification(str, Enum):
    REAL_INCIDENT = "REAL_INCIDENT"
    FALSE_ALARM = "FALSE_ALARM"
    UNCERTAIN = "UNCERTAIN"


class Severity(str, Enum):
    SEV1 = "SEV1"
    SEV2 = "SEV2"
    SEV3 = "SEV3"
    SEV4 = "SEV4"
    NONE = "NONE"


class FailureClass(str, Enum):
    DATA_PIPELINE = "data_pipeline"
    SCHEMA_CONTRACT = "schema_contract"
    SQL_TRANSFORM = "sql_transform"
    GCP_PLATFORM = "gcp_platform"
    AUTH_CONNECTIVITY = "auth_connectivity"
    INFRA_CONFIG = "infra_config"
    API_DEPENDENCY = "api_dependency"
    DATA_QUALITY = "data_quality"
    APP_CODE = "app_code"
    UNKNOWN = "unknown"


class HypothesisStatus(str, Enum):
    PROPOSED = "PROPOSED"
    TESTING = "TESTING"
    SUPPORTED = "SUPPORTED"
    REJECTED = "REJECTED"
    REOPENED = "REOPENED"
    CONFIRMED = "CONFIRMED"
    UNRESOLVED = "UNRESOLVED"


class Verdict(str, Enum):
    CONFIRMED = "CONFIRMED"
    PROBABLE = "PROBABLE"
    UNCONFIRMED = "UNCONFIRMED"
    FALSE_ALARM = "FALSE_ALARM"


class EvidenceStance(str, Enum):
    SUPPORTS = "SUPPORTS"
    CONTRADICTS = "CONTRADICTS"
    NEUTRAL = "NEUTRAL"


class ConfidenceLevel(str, Enum):
    HIGH = "High"
    MEDIUM = "Medium"
    LOW = "Low"
    INSUFFICIENT = "Insufficient"


class HumanReviewDecision(str, Enum):
    ACCEPT = "ACCEPT"
    REJECT = "REJECT"
    REQUEST_MORE_INVESTIGATION = "REQUEST_MORE_INVESTIGATION"


class ApprovalDecision(str, Enum):
    APPROVE = "APPROVE"
    REJECT = "REJECT"
    SEND_BACK = "SEND_BACK"


class RecommendationType(str, Enum):
    CODE_CORRECTION = "code_correction"
    SQL_TRANSFORM_CORRECTION = "sql_transform_correction"
    CONFIG_CORRECTION = "config_correction"
    SCHEMA_COMPATIBILITY = "schema_compatibility"
    DEPENDENCY_VERSION = "dependency_version"
    PERMISSION_CORRECTION = "permission_correction"
    CONNECTIVITY_CORRECTION = "connectivity_correction"
    DATA_QUALITY_SAFEGUARD = "data_quality_safeguard"
    RATE_LIMIT_HANDLING = "rate_limit_handling"
    SERVICE_RECOVERY = "service_recovery"
    ROLLBACK = "rollback"
    NO_ACTION = "no_action"
    MORE_INVESTIGATION = "more_investigation"


class RiskLevel(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"
    UNKNOWN = "UNKNOWN"


class RemediationVerificationStatus(str, Enum):
    VERIFIED_REFERENCES = "VERIFIED_REFERENCES"
    PARTIALLY_SUPPORTED = "PARTIALLY_SUPPORTED"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"
    INVALID = "INVALID"


class ToolCallStatus(str, Enum):
    SUCCESS = "SUCCESS"
    NO_DATA = "NO_DATA"
    ERROR = "ERROR"
    BLOCKED = "BLOCKED"


class BudgetConfig(BaseModel):
    max_tool_calls: int = Field(default=18, ge=1, le=50)
    max_llm_calls: int = Field(default=28, ge=1, le=100)
    max_tokens: int = Field(default=300000, ge=1000, le=1000000)
    diagnose_reserve_tokens: int = Field(default=60000, ge=0, le=300000)
    recommend_reserve_tokens: int = Field(default=40000, ge=0, le=300000)
    max_seconds: int = Field(default=300, ge=10, le=1800)


class BudgetUsage(BaseModel):
    tool_calls: int = 0
    llm_calls: int = 0
    tokens: int = 0
    stage_tokens: dict[str, int] = Field(default_factory=dict)
    elapsed_seconds: float = 0.0
    exhausted: bool = False
    exhausted_reason: str | None = None
