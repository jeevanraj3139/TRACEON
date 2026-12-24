from __future__ import annotations

from app.flows.flow_state import IncidentFlowState
from app.models.common import TriageClassification
from app.models.evidence import Evidence


def route_after_observe_detect(
    state: IncidentFlowState,
    evidence_map: dict[str, Evidence] | None = None,
) -> str:
    if state.detection is None:
        return "false_alarm_report"

    # Deterministic safety guard: never short-circuit to FALSE_ALARM if logs are rotated/unavailable
    # or if uninvestigated error indicators (ERROR, 429, 5xx, TypeError) were observed in evidence.
    if evidence_map and (not state.detection.is_real_incident or state.detection.classification == TriageClassification.FALSE_ALARM):
        combined = "\n".join(ev.redacted_content.lower() for ev in evidence_map.values())
        incomplete_markers = ("rotated", "unavailable", "incomplete", "truncated")
        error_markers = (" error [", "typeerror", "oomkilled", "429 too many", "503 service", "http 500", "status\": \"denied\"")
        if any(m in combined for m in incomplete_markers) or any(m in combined for m in error_markers):
            return "investigate"

    if not state.detection.is_real_incident or state.detection.classification == TriageClassification.FALSE_ALARM:
        return "false_alarm_report"
    return "investigate"


def route_after_diagnose(state: IncidentFlowState, budget_exhausted: bool = False) -> str:
    if state.diagnosis is None:
        return "final_report"
    if (
        state.diagnosis.needs_more_investigation
        and state.cycle <= state.max_retry_cycles
        and not budget_exhausted
    ):
        return "request_more_investigation"
    return "final_report"
