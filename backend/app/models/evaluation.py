from __future__ import annotations

from datetime import datetime, timezone
from pydantic import BaseModel, Field


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class ScenarioEvalResult(BaseModel):
    bundle_id: str
    fault_type: str
    held_out: bool
    runner_type: str  # "adaptive_agent" or "fixed_baseline"
    run_index: int
    predicted_verdict: str
    expected_verdict: str
    predicted_root_cause: str
    expected_root_cause: str
    root_cause_correct: bool
    false_positive: bool
    required_evidence_found_ratio: float
    valid_citation_ratio: float
    abstained_correctly: bool | None = None
    tool_calls: int
    tokens: int
    latency_seconds: float


class EvaluationRunSummary(BaseModel):
    runner_type: str
    total_runs: int
    root_cause_accuracy: float
    held_out_accuracy: float
    false_positive_rate: float
    evidence_coverage_ratio: float
    valid_citation_ratio: float
    abstention_accuracy: float
    avg_latency_seconds: float
    avg_tool_calls: float
    avg_tokens: float
    consistency_rate: float


class EvaluationReport(BaseModel):
    id: str
    created_at: datetime = Field(default_factory=utc_now)
    repeats: int = 3
    summaries: list[EvaluationRunSummary] = Field(default_factory=list)
    results: list[ScenarioEvalResult] = Field(default_factory=list)
    notes: str = ""
