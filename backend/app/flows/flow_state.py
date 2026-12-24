from __future__ import annotations

from pydantic import BaseModel, Field

from app.contracts import (
    DiagnoseOutput,
    InvestigationRequest,
    InvestigateOutput,
    ObserveDetectOutput,
)


class IncidentFlowState(BaseModel):
    investigation_id: str = ""
    incident_id: str = ""
    bundle_id: str = ""
    cycle: int = 1
    max_retry_cycles: int = 2
    detection: ObserveDetectOutput | None = None
    investigation: InvestigateOutput | None = None
    diagnosis: DiagnoseOutput | None = None
    investigation_request: InvestigationRequest | None = None
    final_route: str = ""
    error_message: str | None = None
