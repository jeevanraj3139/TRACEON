from __future__ import annotations

from pydantic import BaseModel, Field, field_validator


class InvestigationRequest(BaseModel):
    investigation_id: str
    cycle_number: int = Field(default=1, ge=1, le=2)
    missing_evidence: list[str] = Field(default_factory=list)
    specific_questions: list[str] = Field(default_factory=list)
    hypotheses_to_test: list[str] = Field(default_factory=list)
    relevant_components: list[str] = Field(default_factory=list)
    recommended_tools: list[str] = Field(default_factory=list)

    @field_validator("cycle_number", mode="before")
    @classmethod
    def _clamp_cycle_number(cls, v: object) -> int:
        try:
            n = int(v)  # type: ignore[arg-type]
        except (TypeError, ValueError):
            return 1
        return max(1, min(2, n))
