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


class ToolCallStatus(str, Enum):
    SUCCESS = "SUCCESS"
    NO_DATA = "NO_DATA"
    ERROR = "ERROR"
    BLOCKED = "BLOCKED"


class BudgetConfig(BaseModel):
    max_tool_calls: int = Field(default=18, ge=1, le=50)
    max_llm_calls: int = Field(default=25, ge=1, le=100)
    max_tokens: int = Field(default=240000, ge=1000, le=1000000)
    diagnose_reserve_tokens: int = Field(default=60000, ge=0, le=300000)
    max_seconds: int = Field(default=240, ge=10, le=1800)


class BudgetUsage(BaseModel):
    tool_calls: int = 0
    llm_calls: int = 0
    tokens: int = 0
    stage_tokens: dict[str, int] = Field(default_factory=dict)
    elapsed_seconds: float = 0.0
    exhausted: bool = False
    exhausted_reason: str | None = None
