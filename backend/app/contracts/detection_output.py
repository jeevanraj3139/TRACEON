from __future__ import annotations

from pydantic import BaseModel, Field

from app.models.common import FailureClass, Severity, TriageClassification


class ObserveDetectOutput(BaseModel):
    incident_id: str
    is_real_incident: bool
    classification: TriageClassification
    failure_domain: FailureClass = FailureClass.UNKNOWN
    severity: Severity = Severity.SEV3
    first_affected_component: str
    related_components: list[str] = Field(default_factory=list)
    incident_start_time: str | None = None
    detection_time: str | None = None
    initial_observations: list[str] = Field(default_factory=list)
    evidence_ids: list[str] = Field(default_factory=list)
    uncertainty: str = ""
    recommended_investigation_focus: str = ""
