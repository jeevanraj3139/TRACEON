from __future__ import annotations

from pathlib import Path
from typing import Any

from crewai import LLM

from app.config import Settings
from app.contracts import (
    DiagnoseOutput,
    DiagnosticStatus,
    InvestigateHypothesis,
    InvestigateHypothesisStatus,
    InvestigateOutput,
    ObserveDetectOutput,
)
from app.flows.flow_state import IncidentFlowState
from app.flows.routing import route_after_observe_detect
from app.models import (
    BudgetConfig,
    Evidence,
    FailureClass,
    Incident,
    Investigation,
    Severity,
    TriageClassification,
    Verdict,
)
from app.safety import BudgetTracker
from app.services import AgentExecutionService
from app.storage import Database, Repository
from app.tools.crewai_tools import SharedToolRuntime


def test_tool_deduplication_and_diagnose_budget_reservation(tmp_path: Path) -> None:
    db = Database(tmp_path / "dedup.db")
    repo = Repository(db)
    inc = Incident(
        id="INC-DEDUP",
        signal_title="Test",
        signal_source="test",
        bundle_id="bundle-sql-transform-101",
        bundle_hash="abc",
    )
    repo.create_incident(inc)
    inv = Investigation(
        id="INV-DEDUP",
        incident_id="INC-DEDUP",
        bundle_id="bundle-sql-transform-101",
        bundle_hash="abc",
        budget_config=BudgetConfig(max_tool_calls=5, max_llm_calls=10, max_tokens=50000, max_seconds=60),
    )
    repo.create_investigation(inv)
    tracker = BudgetTracker(inv.budget_config)
    rt = SharedToolRuntime(inv, Path("data/bundles/bundle-sql-transform-101"), repo, tracker)

    # First call consumes 1 tool call
    r1 = rt.execute_for_agent("INVESTIGATE", "read_alerts", {})
    assert "DUPLICATE_CALL_SKIPPED" not in r1
    assert tracker.usage.tool_calls == 1

    # Identical repeat call is skipped without consuming budget
    r2 = rt.execute_for_agent("INVESTIGATE", "read_alerts", {})
    assert "DUPLICATE_CALL_SKIPPED" in r2
    assert tracker.usage.tool_calls == 1

    # Second distinct call consumes tool call #2 (now at max_tool_calls - reserve_for_diagnose = 5 - 3 = 2)
    rt.execute_for_agent("INVESTIGATE", "query_metrics", {})
    assert tracker.usage.tool_calls == 2

    # Third distinct call by INVESTIGATE is blocked to reserve 3 calls for DIAGNOSE
    r3 = rt.execute_for_agent("INVESTIGATE", "get_run_history", {"limit": 5})
    assert "BUDGET_LIMIT_REACHED" in r3
    assert tracker.usage.tool_calls == 2

    # DIAGNOSE can still use the reserved capacity
    r4 = rt.execute_for_agent("DIAGNOSE", "get_platform_status", {})
    assert "BUDGET_LIMIT_REACHED" not in r4
    assert tracker.usage.tool_calls == 3


def test_routing_blocks_false_alarm_when_logs_rotated_or_errors_present() -> None:
    st = IncidentFlowState(
        detection=ObserveDetectOutput(
            incident_id="INC-1",
            is_real_incident=False,
            classification=TriageClassification.FALSE_ALARM,
            first_affected_component="delivery_dashboard",
        )
    )
    rotated_ev = {
        "EV-1": Evidence(
            id="EV-1",
            investigation_id="INV-1",
            source_type="pipeline_log",
            source_reference="logs/pipeline.log",
            tool_call_id="TC-1",
            redacted_content="INFO Log stream rotated; earlier entries unavailable",
            content_hash="abcd",
        )
    }
    assert route_after_observe_detect(st, rotated_ev) == "investigate"

    app_err_ev = {
        "EV-1": Evidence(
            id="EV-1",
            investigation_id="INV-1",
            source_type="application_log",
            source_reference="logs/application.log",
            tool_call_id="TC-1",
            redacted_content="ERROR [tracking_api] Unhandled TypeError in serializer.py",
            content_hash="abcd",
        )
    }
    assert route_after_observe_detect(st, app_err_ev) == "investigate"

    benign_ev = {
        "EV-1": Evidence(
            id="EV-1",
            investigation_id="INV-1",
            source_type="application_log",
            source_reference="logs/application.log",
            tool_call_id="TC-1",
            redacted_content="INFO [tracking_api] Elevated traffic 2.4x baseline; p95=44ms, 0 errors",
            content_hash="abcd",
        )
    }
    assert route_after_observe_detect(st, benign_ev) == "false_alarm_report"


def test_crewai_flow_uncertain_routes_to_inconclusive(tmp_path: Path) -> None:
    db = Database(tmp_path / "unc.db")
    repo = Repository(db)
    inc = Incident(
        id="INC-UNC",
        signal_title="Intermittent dashboard timeout",
        signal_source="alertmanager",
        bundle_id="bundle-insufficient-evidence-111",
        bundle_hash="abc",
    )
    repo.create_incident(inc)

    def mock_exec(agent: Any, task: Any) -> Any:
        tool_map = {t.name: t for t in agent.tools}
        if "Observation" in agent.role:
            tool_map["read_alerts"]._run()
            tool_map["search_pipeline_logs"]._run()
            return ObserveDetectOutput(
                incident_id="INC-UNC",
                is_real_incident=True,
                classification=TriageClassification.UNCERTAIN,
                failure_domain=FailureClass.UNKNOWN,
                severity=Severity.SEV3,
                first_affected_component="delivery_dashboard",
                evidence_ids=["EV-INV-UNC-1", "EV-INV-UNC-2"],
                uncertainty="Pipeline logs were rotated; telemetry incomplete.",
            )
        if "Investigation" in agent.role:
            return InvestigateOutput(
                investigation_id="INV-UNC",
                incident_id="INC-UNC",
                hypotheses=[
                    InvestigateHypothesis(
                        hypothesis_id="HYP-1",
                        description="Transient dashboard timeout; logs rotated.",
                        failure_domain="unknown",
                        component="delivery_dashboard",
                        confidence_score=0.25,
                        status=InvestigateHypothesisStatus.UNRESOLVED,
                    )
                ],
                missing_information=["Rotated pipeline and application logs."],
            )
        return DiagnoseOutput(
            incident_id="INC-UNC",
            diagnostic_status=DiagnosticStatus.INCONCLUSIVE,
            root_cause="Insufficient evidence due to rotated logs.",
            first_affected_component="delivery_dashboard",
            missing_evidence=["Historical pipeline and application logs before rotation."],
            needs_more_investigation=False,
        )

    settings = Settings(TRACEON_DB_PATH=str(tmp_path / "unc.db"), TRACEON_BUNDLES_DIR="data/bundles", LLM_API_KEY="test-key")
    svc = AgentExecutionService(repo=repo, settings=settings, crew_executor=mock_exec)
    report = svc.run_flow(inc, investigation_id="INV-UNC")
    assert report is not None
    assert report.verdict == Verdict.UNCONFIRMED
    assert len(report.missing_evidence) >= 1
