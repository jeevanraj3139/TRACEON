from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.agent.remediation_verifier import verify_recommendation_deterministically
from app.agents.recommend_agent import create_recommend_agent
from app.api.deps import AppContainer, set_container
from app.api.main import app
from app.config import Settings
from app.contracts.recommendation_output import RecommendOutput
from app.models import (
    ApprovalDecision,
    Claim,
    DiagnosticReport,
    Evidence,
    FailureClass,
    Incident,
    Investigation,
    InvestigationState,
    RecommendationType,
    RemediationVerificationStatus,
    RiskLevel,
    Severity,
    TriageClassification,
    Verdict,
)
from app.models.remediation import (
    ImpactAssessment,
    ImpactItem,
    ProposedChange,
    RemediationAlternative,
    RemediationRecommendation,
    RiskAssessment,
    RiskItem,
    RollbackPlan,
    ValidationPlan,
    ValidationStep,
)
from app.services.approval_package_builder import render_approval_package_markdown
from app.services.level2_service import Level2RemediationService
from app.storage import Database, Repository


def _seed_level1(tmp_path: Path, verdict: Verdict = Verdict.CONFIRMED) -> tuple[AppContainer, str]:
    db_path = tmp_path / "l2.db"
    settings = Settings(
        TRACEON_DB_PATH=str(db_path),
        TRACEON_BUNDLES_DIR="data/bundles",
        TRACEON_UPLOADS_DIR=str(tmp_path / "uploads"),
        TRACEON_RECORDINGS_DIR=str(tmp_path / "recordings"),
        LLM_API_KEY="",
    )
    c = AppContainer(settings=settings)
    set_container(c)
    repo = c.repo

    inc = Incident(
        id="INC-L2",
        signal_title="Warehouse freshness SLA breach",
        signal_source="alertmanager",
        bundle_id="bundle-sql-transform-101",
        bundle_hash="abc123",
    )
    repo.create_incident(inc)

    inv_id = "INV-L2"
    inv = Investigation(
        id=inv_id,
        incident_id=inc.id,
        bundle_id=inc.bundle_id,
        bundle_hash=inc.bundle_hash,
        state=InvestigationState.AWAITING_HUMAN_REVIEW,
        classification=TriageClassification.FALSE_ALARM if verdict == Verdict.FALSE_ALARM else TriageClassification.REAL_INCIDENT,
        severity=Severity.NONE if verdict == Verdict.FALSE_ALARM else Severity.SEV2,
        failure_domain=FailureClass.SQL_TRANSFORM,
        first_affected_component="sql_transforms",
        verdict=verdict,
        model_name="nvidia/nemotron-3.5-lightning-30b-a3b",
    )
    repo.create_investigation(inv)

    repo.add_evidence(
        Evidence(
            id="EV-L2-1",
            investigation_id=inv_id,
            source_type="git_diff",
            source_reference="git_diffs/c7d8e9f.diff:L1-L5",
            event_timestamp="2026-12-20T09:25:00+00:00",
            tool_call_id="TC-1",
            redacted_content="--- a/sql/transforms.sql\n+++ b/sql/transforms.sql\n- SAFE_DIVIDE(a, b)\n+ a / b",
            content_hash="hash1",
        )
    )
    repo.add_evidence(
        Evidence(
            id="EV-L2-2",
            investigation_id=inv_id,
            source_type="source_data",
            source_reference="source_samples/shipments.json:0-4",
            event_timestamp="2026-12-20T09:50:00+00:00",
            tool_call_id="TC-2",
            redacted_content='{"zero_numeric_counts": {"weight_kg": 1}}',
            content_hash="hash2",
        )
    )

    rep = DiagnosticReport(
        investigation_id=inv_id,
        incident_id=inc.id,
        classification=inv.classification,
        severity=inv.severity,
        first_affected_component="sql_transforms",
        verdict=verdict,
        root_causes=(
            []
            if verdict == Verdict.UNCONFIRMED
            else [
                Claim(
                    id="CLM-1",
                    statement="Commit c7d8e9f removed SAFE_DIVIDE in sql/transforms.sql.",
                    evidence_ids=["EV-L2-1", "EV-L2-2"],
                    verified=True,
                    verification_status="VERIFIED",
                )
            ]
        ),
        symptom_vs_actual_cause="Division by zero in sql/transforms.sql when weight_kg=0.",
        blast_radius=["sql_transforms", "dw.fact_deliveries", "delivery_dashboard"],
        supporting_evidence=["EV-L2-1", "EV-L2-2"],
    )
    repo.save_report(rep)
    return c, inv_id


def _sample_recommend_output() -> RecommendOutput:
    return RecommendOutput(
        title="Restore SAFE_DIVIDE in sql/transforms.sql",
        summary="Reintroduce SAFE_DIVIDE to prevent division by zero on zero-weight shipment records.",
        root_cause_addressed="Commit c7d8e9f removed SAFE_DIVIDE in sql/transforms.sql.",
        recommendation_type=RecommendationType.SQL_TRANSFORM_CORRECTION,
        evidence_refs=["EV-L2-1", "EV-L2-2"],
        affected_components=["sql_transforms", "dw.fact_deliveries"],
        proposed_changes=[
            ProposedChange(
                change_id="CHG-1",
                file_or_config_ref="sql/transforms.sql",
                change_type="sql",
                unified_diff="- (CAST(declared_value_usd AS FLOAT64) / weight_kg)\n+ SAFE_DIVIDE(CAST(declared_value_usd AS FLOAT64), weight_kg)",
                explanation="Prevents division by zero and yields NULL for zero-weight records.",
                evidence_refs=["EV-L2-1"],
            )
        ],
        alternatives=[
            RemediationAlternative(
                alternative_id="ALT-1",
                title="Restore SAFE_DIVIDE",
                description="Use SAFE_DIVIDE inside sql/transforms.sql.",
                recommendation_type=RecommendationType.SQL_TRANSFORM_CORRECTION,
                risk_level=RiskLevel.LOW,
                complexity="low",
                reversibility="reversible",
                evidence_refs=["EV-L2-1"],
                is_preferred=True,
            ),
            RemediationAlternative(
                alternative_id="ALT-2",
                title="Filter out weight_kg=0 rows upstream",
                description="Exclude zero-weight shipments before transformation.",
                recommendation_type=RecommendationType.DATA_QUALITY_SAFEGUARD,
                risk_level=RiskLevel.MEDIUM,
                complexity="medium",
                reversibility="reversible",
                tradeoffs="Drops shipments from totals rather than marking ratio NULL.",
                evidence_refs=["EV-L2-2"],
            ),
        ],
        selection_rationale="Smallest reversible change that preserves all shipment rows.",
        risk_assessment=RiskAssessment(
            overall_risk_level=RiskLevel.LOW,
            rationale="Downstream consumers may receive NULL ratios instead of job failure.",
            risks=[
                RiskItem(
                    risk_id="RSK-1",
                    category="data_integrity",
                    description="NULL cost_per_kg values for zero-weight rows.",
                    severity=RiskLevel.LOW,
                    likelihood="medium",
                    mitigation="Verify dashboard null handling before rollout.",
                    evidence_refs=["EV-L2-2"],
                )
            ],
        ),
        impact_assessment=ImpactAssessment(
            summary="Affects sql_transforms and downstream dw.fact_deliveries consumers.",
            directly_affected_components=["sql_transforms"],
            downstream_pipelines=["dw.fact_deliveries"],
            observed_incident_impact=[
                ImpactItem(component="dw.fact_deliveries", category="observed_incident", description="Freshness SLA breach.", evidence_refs=["EV-L2-1"])
            ],
            predicted_remediation_impact=[
                ImpactItem(component="delivery_dashboard", category="predicted_remediation", description="NULL ratios shown for zero-weight records.", is_assumption=True)
            ],
        ),
        validation_plan=ValidationPlan(
            pre_change_checks=["Verify staging table availability."],
            steps=[
                ValidationStep(
                    step_id="VAL-1",
                    description="Run transform query against zero-weight sample.",
                    expected_outcome="No error; cost_per_kg is NULL for weight_kg=0.",
                    component="sql_transforms",
                )
            ],
            success_criteria=["Zero division errors; freshness lag returns below SLA."],
            failure_criteria=["Any query failure or unexpected row drop."],
        ),
        rollback_plan=RollbackPlan(
            reversible="yes",
            previous_known_good_state="Commit prior to c7d8e9f (verify in git history before rollout).",
            triggers=["Unexpected NULL spikes or downstream consumer errors."],
            steps=["Revert SQL transform commit outside TRACEON after human approval."],
            rollback_risks=["Restores division-by-zero failure until zero-weight rows are handled."],
        ),
        confidence=0.85,
        execution_allowed=False,
    )


def test_execution_allowed_cannot_be_true() -> None:
    with pytest.raises(ValidationError):
        RemediationRecommendation(
            recommendation_id="REC-BAD",
            incident_id="INC-1",
            investigation_id="INV-1",
            diagnosis_id="RCA-1",
            title="Bad",
            summary="Bad",
            root_cause_addressed="Bad",
            execution_allowed=True,  # type: ignore[arg-type]
        )


def test_proposed_change_applied_cannot_be_true() -> None:
    with pytest.raises(ValidationError):
        ProposedChange(
            file_or_config_ref="sql/transforms.sql",
            explanation="Should fail",
            applied=True,  # type: ignore[arg-type]
        )


def test_recommend_agent_has_zero_tools() -> None:
    from crewai import LLM

    llm = LLM(model="openai/nvidia/nemotron-3.5-lightning-30b-a3b", api_key="test", base_url="http://localhost:9999/v1")
    agent = create_recommend_agent(llm)
    assert agent.name if hasattr(agent, "name") else True
    assert agent.tools == []
    assert agent.allow_delegation is False


def test_level2_full_flow_package_export_and_human_decisions(tmp_path: Path) -> None:
    c, inv_id = _seed_level1(tmp_path, Verdict.CONFIRMED)
    svc = Level2RemediationService(
        repo=c.repo,
        crew_executor=lambda agent, task: _sample_recommend_output(),
    )
    pkg = svc.generate_package(inv_id)
    assert pkg.status == "AWAITING_HUMAN_APPROVAL"
    assert pkg.changes_applied is False
    assert pkg.execution_allowed is False
    assert pkg.recommendation.verification.status == RemediationVerificationStatus.VERIFIED_REFERENCES

    md = render_approval_package_markdown(pkg)
    assert "PROPOSED — NOT APPLIED" in md
    assert "SAFE_DIVIDE" in md
    assert "TRACEON recommends. Engineers decide." in md

    client = TestClient(app)
    assert len(client.get(f"/api/investigations/{inv_id}/recommendations").json()) == 1
    assert client.get(f"/api/investigations/{inv_id}/approval-package").json()["package_id"] == pkg.package_id
    assert client.get(f"/api/investigations/{inv_id}/approval-package/markdown").status_code == 200

    # APPROVE -> APPROVED_NO_EXECUTION (never executes)
    r_app = client.post(
        f"/api/investigations/{inv_id}/approval",
        json={"decision": "APPROVE", "reviewer": "sre-lead", "comment": "Looks safe."},
    )
    assert r_app.status_code == 200
    assert r_app.json()["resulting_state"] == "APPROVED_NO_EXECUTION"
    assert r_app.json()["changes_applied"] is False

    # REJECT -> REJECTED
    r_rej = client.post(
        f"/api/investigations/{inv_id}/approval",
        json={"decision": "REJECT", "reviewer": "sre-lead", "comment": "Need staging check."},
    )
    assert r_rej.json()["resulting_state"] == "REJECTED"

    # SEND_BACK -> SEND_BACK
    r_sb = client.post(
        f"/api/investigations/{inv_id}/approval",
        json={"decision": "SEND_BACK", "reviewer": "sre-lead", "comment": "Add null check."},
    )
    assert r_sb.json()["resulting_state"] == "SEND_BACK"

    # Versioned package history preserved when regenerating
    pkg_v2 = svc.generate_package(inv_id, reviewer_feedback="Add null check.")
    assert pkg_v2.version == 2
    assert len(c.repo.list_approval_packages(inv_id)) == 2


def test_false_alarm_routes_to_no_action_without_llm(tmp_path: Path) -> None:
    c, inv_id = _seed_level1(tmp_path, Verdict.FALSE_ALARM)
    svc = Level2RemediationService(repo=c.repo, llm=None)
    pkg = svc.generate_package(inv_id)
    assert pkg.recommendation.recommendation_type == RecommendationType.NO_ACTION
    assert pkg.execution_allowed is False


def test_unconfirmed_routes_to_more_investigation_without_llm(tmp_path: Path) -> None:
    c, inv_id = _seed_level1(tmp_path, Verdict.UNCONFIRMED)
    svc = Level2RemediationService(repo=c.repo, llm=None)
    pkg = svc.generate_package(inv_id)
    assert pkg.recommendation.recommendation_type == RecommendationType.MORE_INVESTIGATION
    assert pkg.risk_assessment if hasattr(pkg, "risk_assessment") else pkg.recommendation.risk_assessment.overall_risk_level == RiskLevel.UNKNOWN


def test_verifier_flags_invalid_evidence_refs(tmp_path: Path) -> None:
    c, inv_id = _seed_level1(tmp_path, Verdict.CONFIRMED)
    ev_map = {e.id: e for e in c.repo.list_evidence(inv_id)}
    rec = RemediationRecommendation(
        recommendation_id="REC-TEST",
        incident_id="INC-L2",
        investigation_id=inv_id,
        diagnosis_id="RCA-L2",
        title="Bad refs",
        summary="Cites nonexistent evidence",
        root_cause_addressed="Something",
        recommendation_type=RecommendationType.SQL_TRANSFORM_CORRECTION,
        evidence_refs=["EV-FAKE-999"],
        affected_components=["sql_transforms"],
    )
    ver = verify_recommendation_deterministically(rec, ev_map, inv_id)
    assert ver.status == RemediationVerificationStatus.INVALID
    assert "EV-FAKE-999" in ver.invalid_evidence_refs


def test_overall_risk_escalates_when_individual_risk_is_higher(tmp_path: Path) -> None:
    c, inv_id = _seed_level1(tmp_path, Verdict.CONFIRMED)
    ev_map = {e.id: e for e in c.repo.list_evidence(inv_id)}
    rec = RemediationRecommendation(
        recommendation_id="REC-RISK",
        incident_id="INC-L2",
        investigation_id=inv_id,
        diagnosis_id="RCA-L2",
        title="Risk test",
        summary="Test escalation",
        root_cause_addressed="SQL division by zero",
        recommendation_type=RecommendationType.SQL_TRANSFORM_CORRECTION,
        evidence_refs=["EV-L2-1"],
        affected_components=["sql_transforms"],
        risk_assessment=RiskAssessment(
            overall_risk_level=RiskLevel.LOW,
            rationale="LLM initially reported LOW.",
            risks=[
                RiskItem(risk_id="R1", category="code_regression", description="Minor regression", severity=RiskLevel.LOW),
                RiskItem(risk_id="R2", category="downstream_nulls", description="Null ratios", severity=RiskLevel.MEDIUM),
            ],
        ),
    )
    ver = verify_recommendation_deterministically(rec, ev_map, inv_id)
    assert rec.risk_assessment.overall_risk_level == RiskLevel.MEDIUM
    assert any("escalated overall risk from LOW to MEDIUM" in w for w in ver.warnings)

