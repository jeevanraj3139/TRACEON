from __future__ import annotations

from pathlib import Path
from typing import Any

from crewai import LLM

from app.agents import (
    create_diagnose_agent,
    create_investigate_agent,
    create_observe_detect_agent,
)
from app.config import Settings
from app.contracts import (
    DiagnoseOutput,
    DiagnosticStatus,
    InvestigateHypothesis,
    InvestigateHypothesisStatus,
    InvestigateOutput,
    InvestigationRequest,
    ObserveDetectOutput,
)
from app.models import (
    FailureClass,
    Incident,
    InvestigationState,
    Severity,
    TriageClassification,
    Verdict,
)
from app.services import AgentExecutionService
from app.storage import Database, Repository
from app.tools.crewai_tools import (
    DIAGNOSE_CHALLENGE_TOOL_NAMES,
    INVESTIGATE_TOOL_NAMES,
    OBSERVE_DETECT_TOOL_NAMES,
)


def _dummy_llm() -> LLM:
    return LLM(model="openai/nvidia/nemotron-3.5-lightning-30b-a3b", api_key="test-key", base_url="http://localhost:9999/v1")


def test_three_crewai_agents_and_readonly_tools() -> None:
    llm = _dummy_llm()
    a1 = create_observe_detect_agent(llm, [])
    a2 = create_investigate_agent(llm, [])
    a3 = create_diagnose_agent(llm, [])
    assert "Observation" in a1.role
    assert "Investigation" in a2.role
    assert "Diagnosis" in a3.role
    # Ensure no overlap with write/exec names
    all_names = set(OBSERVE_DETECT_TOOL_NAMES + INVESTIGATE_TOOL_NAMES + DIAGNOSE_CHALLENGE_TOOL_NAMES)
    for forbidden in ("write_file", "run_shell", "execute_sql", "deploy", "restart"):
        assert forbidden not in all_names


def test_crewai_flow_false_alarm_routes_directly_to_report(tmp_path: Path) -> None:
    db = Database(tmp_path / "fa.db")
    repo = Repository(db)
    inc = Incident(
        id="INC-FA",
        signal_title="Ingestion throughput > 2x baseline",
        signal_source="alertmanager",
        bundle_id="bundle-false-alarm-103",
        bundle_hash="abc",
    )
    repo.create_incident(inc)

    def mock_exec(agent: Any, task: Any) -> Any:
        # Execute real read-only tools via the CrewAI tool wrappers attached to the agent
        tool_map = {t.name: t for t in agent.tools}
        tool_map["read_alerts"]._run()
        tool_map["query_metrics"]._run()
        return ObserveDetectOutput(
            incident_id="INC-FA",
            is_real_incident=False,
            classification=TriageClassification.FALSE_ALARM,
            failure_domain=FailureClass.UNKNOWN,
            severity=Severity.NONE,
            first_affected_component="ingestion_service",
            evidence_ids=["EV-INV-FA-1", "EV-INV-FA-2"],
            uncertainty="Expected holiday dispatch spike with zero errors.",
        )

    settings = Settings(TRACEON_DB_PATH=str(tmp_path / "fa.db"), TRACEON_BUNDLES_DIR="data/bundles", LLM_API_KEY="test-key")
    svc = AgentExecutionService(repo=repo, settings=settings, crew_executor=mock_exec)
    report = svc.run_flow(inc, investigation_id="INV-FA")
    assert report is not None
    assert report.verdict == Verdict.FALSE_ALARM
    execs = repo.list_agent_executions("INV-FA")
    assert [e.agent_name for e in execs] == ["OBSERVE & DETECT"]


def test_crewai_flow_conditional_handoff_and_diagnosis(tmp_path: Path) -> None:
    db = Database(tmp_path / "flow.db")
    repo = Repository(db)
    inc = Incident(
        id="INC-FLOW",
        signal_title="Warehouse freshness SLA breach",
        signal_source="alertmanager",
        bundle_id="bundle-sql-transform-101",
        bundle_hash="abc",
    )
    repo.create_incident(inc)

    diag_calls = [0]

    def mock_exec(agent: Any, task: Any) -> Any:
        tool_map = {t.name: t for t in agent.tools}
        if "Observation" in agent.role:
            tool_map["read_alerts"]._run()
            tool_map["get_run_history"]._run(limit=5)
            return ObserveDetectOutput(
                incident_id="INC-FLOW",
                is_real_incident=True,
                classification=TriageClassification.REAL_INCIDENT,
                failure_domain=FailureClass.SQL_TRANSFORM,
                severity=Severity.SEV2,
                first_affected_component="sql_transforms",
                evidence_ids=["EV-INV-FLOW-1", "EV-INV-FLOW-2"],
            )
        if "Investigation" in agent.role:
            if diag_calls[0] == 0:
                tool_map["read_sql_transform"]._run()
                return InvestigateOutput(
                    investigation_id="INV-FLOW",
                    incident_id="INC-FLOW",
                    hypotheses=[
                        InvestigateHypothesis(
                            hypothesis_id="HYP-1",
                            description="SQL transform divides by weight_kg without SAFE_DIVIDE.",
                            failure_domain="sql_transform",
                            component="sql_transforms",
                            supporting_evidence=["EV-INV-FLOW-3"],
                            confidence_score=0.6,
                            status=InvestigateHypothesisStatus.INVESTIGATING,
                        ),
                        InvestigateHypothesis(
                            hypothesis_id="HYP-2",
                            description="Schema contract changed.",
                            failure_domain="schema_contract",
                            component="raw_shipments",
                            confidence_score=0.2,
                            status=InvestigateHypothesisStatus.REJECTED,
                        ),
                        InvestigateHypothesis(
                            hypothesis_id="HYP-3",
                            description="GCP BigQuery outage.",
                            failure_domain="gcp_platform",
                            component="gcp_bigquery",
                            confidence_score=0.2,
                            status=InvestigateHypothesisStatus.PROPOSED,
                        ),
                    ],
                )
            else:
                # Cycle 2 follow-up requested by DIAGNOSE
                tool_map["profile_source_data"]._run(limit=20)
                return InvestigateOutput(
                    investigation_id="INV-FLOW",
                    incident_id="INC-FLOW",
                    hypotheses=[
                        InvestigateHypothesis(
                            hypothesis_id="HYP-1",
                            description="SQL transform divides by weight_kg=0.0 without SAFE_DIVIDE.",
                            failure_domain="sql_transform",
                            component="sql_transforms",
                            supporting_evidence=["EV-INV-FLOW-3", "EV-INV-FLOW-5"],
                            confidence_score=0.9,
                            status=InvestigateHypothesisStatus.SUPPORTED,
                        ),
                    ],
                )
        # DIAGNOSE
        diag_calls[0] += 1
        if diag_calls[0] == 1:
            tool_map["get_platform_status"]._run()
            return DiagnoseOutput(
                incident_id="INC-FLOW",
                diagnostic_status=DiagnosticStatus.PROBABLE,
                root_cause="Need source data check for weight_kg=0.0",
                first_affected_component="sql_transforms",
                needs_more_investigation=True,
                investigation_request=InvestigationRequest(
                    investigation_id="INV-FLOW",
                    cycle_number=1,
                    missing_evidence=["Source data profile"],
                    specific_questions=["Are there weight_kg=0.0 rows?"],
                    recommended_tools=["profile_source_data"],
                ),
            )
        return DiagnoseOutput(
            incident_id="INC-FLOW",
            diagnostic_status=DiagnosticStatus.CONFIRMED,
            root_cause="sql/transforms.sql divides by weight_kg where source data contains 0.0.",
            root_cause_evidence_ids=["EV-INV-FLOW-3", "EV-INV-FLOW-5"],
            failure_domain=FailureClass.SQL_TRANSFORM,
            severity=Severity.SEV2,
            first_affected_component="sql_transforms",
            supporting_evidence=["EV-INV-FLOW-3", "EV-INV-FLOW-5"],
            needs_more_investigation=False,
        )

    settings = Settings(TRACEON_DB_PATH=str(tmp_path / "flow.db"), TRACEON_BUNDLES_DIR="data/bundles", LLM_API_KEY="test-key")
    svc = AgentExecutionService(repo=repo, settings=settings, crew_executor=mock_exec)
    report = svc.run_flow(inc, investigation_id="INV-FLOW")

    assert report is not None
    assert report.verdict == Verdict.CONFIRMED
    assert report.root_causes[0].verified is True

    inv = repo.get_investigation("INV-FLOW")
    assert inv is not None
    assert inv.state == InvestigationState.AWAITING_HUMAN_REVIEW

    execs = repo.list_agent_executions("INV-FLOW")
    names_and_cycles = [(e.agent_name, e.cycle) for e in execs]
    assert names_and_cycles == [
        ("OBSERVE & DETECT", 1),
        ("INVESTIGATE", 1),
        ("DIAGNOSE", 1),
        ("INVESTIGATE", 2),
        ("DIAGNOSE", 2),
    ]
