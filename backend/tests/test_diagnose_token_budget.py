from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pytest
from crewai import LLM

from app.agent.verifier import verify_claims_deterministically
from app.config import Settings
from app.contracts import (
    DiagnoseOutput,
    DiagnosticStatus,
    InvestigateHypothesis,
    InvestigateHypothesisStatus,
    InvestigateOutput,
    ObserveDetectOutput,
)
from app.models import (
    BudgetConfig,
    Claim,
    Evidence,
    FailureClass,
    Incident,
    Investigation,
    Severity,
    TriageClassification,
    Verdict,
)
from app.safety import (
    BudgetExhaustedError,
    BudgetTracker,
    LLMErrorKind,
    build_diagnose_packet,
    classify_llm_error,
    compact_evidence_packet,
    compute_stage_token_budgets,
    deduplicate_evidence,
    estimate_tokens,
    validate_outbound_prompt,
)
from app.services import AgentExecutionService
from app.storage import Database, Repository


def _dummy_llm() -> LLM:
    return LLM(
        model="openai/nvidia/nemotron-3.5-lightning-30b-a3b",
        api_key="test-key",
        base_url="http://localhost:9999/v1",
    )


def _ev(ev_id: str, source_type: str, ref: str, content: str, content_hash: str = "") -> Evidence:
    return Evidence(
        id=ev_id,
        investigation_id="INV-TOK",
        source_type=source_type,
        source_reference=ref,
        tool_call_id="TC-1",
        event_timestamp="2026-12-20T10:00:00+00:00",
        redacted_content=content,
        content_hash=content_hash or f"hash-{ev_id}",
    )


def _sample_detection() -> ObserveDetectOutput:
    return ObserveDetectOutput(
        incident_id="INC-TOK",
        is_real_incident=True,
        classification=TriageClassification.REAL_INCIDENT,
        failure_domain=FailureClass.SQL_TRANSFORM,
        severity=Severity.SEV2,
        first_affected_component="sql_transforms",
        related_components=["raw.shipments", "dw.fact_deliveries"],
        incident_start_time="2026-12-20T09:55:00+00:00",
        initial_observations=["Freshness SLA breached by 45 minutes."],
        evidence_ids=["EV-1", "EV-2"],
    )


def _sample_investigation() -> InvestigateOutput:
    return InvestigateOutput(
        investigation_id="INV-TOK",
        incident_id="INC-TOK",
        hypotheses=[
            InvestigateHypothesis(
                hypothesis_id="HYP-1",
                description="Division by zero in sql/transforms.sql on weight_kg=0.0.",
                failure_domain="sql_transform",
                component="sql_transforms",
                supporting_evidence=["EV-2", "EV-3"],
                contradicting_evidence=["EV-4"],
                confidence_score=0.82,
                status=InvestigateHypothesisStatus.SUPPORTED,
            ),
            InvestigateHypothesis(
                hypothesis_id="HYP-2",
                description="Schema contract mismatch on upstream source.",
                failure_domain="schema_contract",
                component="raw.shipments",
                supporting_evidence=[],
                contradicting_evidence=["EV-1"],
                confidence_score=0.15,
                status=InvestigateHypothesisStatus.REJECTED,
            ),
        ],
        supported_hypotheses=["HYP-1"],
        rejected_hypotheses=["HYP-2"],
        contradictory_evidence=["EV-4"],
        missing_information=["Confirm whether retry succeeded."],
    )


def test_1_normal_diagnose_packet_compact_and_valid() -> None:
    ev_map = {
        "EV-1": _ev("EV-1", "alert", "alerts.json", "Freshness SLA breach on dw.fact_deliveries"),
        "EV-2": _ev("EV-2", "sql_transform", "sql/transforms.sql", "SELECT cost / weight_kg FROM raw.shipments"),
        "EV-3": _ev("EV-3", "source_profile", "raw/shipments.csv", "Found 14 rows with weight_kg=0.0"),
        "EV-4": _ev("EV-4", "pipeline_log", "logs/pipeline.log", "WARNING upstream retry succeeded for batch 12"),
    }
    packet = build_diagnose_packet(_sample_detection(), _sample_investigation(), ev_map, compaction_level=0)
    assert "EV-1" in packet.text
    assert "EV-2" in packet.text
    assert "EV-3" in packet.text
    assert "EV-4" in packet.text
    assert "HYP-1" in packet.text
    assert "HYP-2" in packet.text
    assert packet.dropped_duplicate_count == 0
    assert packet.estimated_tokens > 0
    fits, _, _ = validate_outbound_prompt(packet.text, max_output_tokens=4096, context_window=131072)
    assert fits is True


def test_2_oversized_context_compacts_cleanly_across_levels() -> None:
    ev_map = {
        f"EV-{i}": _ev(f"EV-{i}", "pipeline_log", f"logs/p{i}.log", f"ERROR batch {i} " + ("x" * 1800))
        for i in range(1, 25)
    }
    p0 = build_diagnose_packet(_sample_detection(), _sample_investigation(), ev_map, compaction_level=0)
    p1 = build_diagnose_packet(_sample_detection(), _sample_investigation(), ev_map, compaction_level=1)
    p2 = build_diagnose_packet(_sample_detection(), _sample_investigation(), ev_map, compaction_level=2)
    assert len(p2.text) < len(p1.text) < len(p0.text)
    assert estimate_tokens(p2.text) < 2500
    # Original evidence map untouched
    assert len(ev_map["EV-1"].redacted_content) > 1800


def test_3_duplicate_evidence_deduplicated_same_source_only() -> None:
    ev_map = {
        "EV-1": _ev("EV-1", "pipeline_log", "logs/pipeline.log", "ERROR divide by zero", content_hash="same123"),
        "EV-2": _ev("EV-2", "pipeline_log", "logs/pipeline.log", "ERROR divide by zero", content_hash="same123"),
        # Same content hash from a DIFFERENT source must be preserved!
        "EV-3": _ev("EV-3", "application_log", "logs/app.log", "ERROR divide by zero", content_hash="same123"),
    }
    unique, dropped = deduplicate_evidence(ev_map)
    assert dropped == 1
    assert [e.id for e in unique] == ["EV-1", "EV-3"]


def test_4_large_tool_output_truncated_in_packet_only() -> None:
    huge = "ERROR zero division " + ("detail " * 2000)
    ev_map = {"EV-1": _ev("EV-1", "pipeline_log", "logs/pipeline.log", huge)}
    text, included, _ = compact_evidence_packet(ev_map, priority_ids={"EV-1"}, max_chars=1200, per_item_chars=300)
    assert "EV-1" in included
    assert len(text) < 800
    assert "truncated" in text
    assert len(ev_map["EV-1"].redacted_content) == len(huge)


def test_5_error_classification_context_overflow() -> None:
    info = classify_llm_error(RuntimeError("This model's maximum context length is 131072 tokens (context_length_exceeded)"))
    assert info.kind == LLMErrorKind.CONTEXT_OVERFLOW
    assert info.retryable is True


def test_6_error_classification_output_limit() -> None:
    info = classify_llm_error(RuntimeError("Invalid max_tokens value: exceeds completion_tokens limit"))
    assert info.kind == LLMErrorKind.OUTPUT_LIMIT
    assert info.retryable is True


def test_7_error_classification_rate_limit_and_auth_and_other() -> None:
    rl = classify_llm_error(RuntimeError("HTTP 429 Too Many Requests. Retry-After: 2"))
    assert rl.kind == LLMErrorKind.RATE_LIMIT
    assert rl.retryable is True
    assert rl.retry_after_seconds == 2.0

    auth = classify_llm_error(RuntimeError("HTTP 401 Unauthorized: invalid api key"))
    assert auth.kind == LLMErrorKind.AUTH_ERROR
    assert auth.retryable is False

    other = classify_llm_error(RuntimeError("JSON parse error: unexpected token"))
    assert other.kind == LLMErrorKind.OTHER
    assert other.retryable is False


def test_8_diagnose_reserved_budget_prevents_starvation() -> None:
    cfg = BudgetConfig(max_tool_calls=18, max_llm_calls=25, max_tokens=60000, diagnose_reserve_tokens=18000, max_seconds=180)
    tracker = BudgetTracker(cfg)
    # Simulate OBSERVE & DETECT + INVESTIGATE slightly exceeding total cap (the exact real-world bug!)
    tracker.record_llm_call(22000, stage="OBSERVE & DETECT")
    tracker.record_llm_call(45000, stage="INVESTIGATE")
    assert tracker.usage.tokens == 67000

    # Non-DIAGNOSE stage is blocked
    with pytest.raises(BudgetExhaustedError):
        tracker.check_or_raise(stage="INVESTIGATE")

    # Reset exhausted flag to simulate fresh flow entering DIAGNOSE
    tracker.usage.exhausted = False
    tracker.usage.exhausted_reason = None
    # DIAGNOSE still has its reserved pool and does NOT throw!
    tracker.check_or_raise(stage="DIAGNOSE")
    assert tracker.remaining_tokens_for_stage("DIAGNOSE") == 18000

    # After DIAGNOSE consumes its own reserve, it stops cleanly
    tracker.record_llm_call(18000, stage="DIAGNOSE")
    with pytest.raises(BudgetExhaustedError):
        tracker.check_or_raise(stage="DIAGNOSE")


def test_9_stage_token_budget_allocation_sanity() -> None:
    b = compute_stage_token_budgets(max_tokens=180000, diagnose_reserve_tokens=40000)
    assert b.diagnose_reserve_tokens == 40000
    assert b.investigate_soft_cap == 140000
    assert b.observe_detect_soft_cap < b.investigate_soft_cap


def test_10_bounded_retry_succeeds_after_context_overflow(tmp_path: Path) -> None:
    db = Database(tmp_path / "retry.db")
    repo = Repository(db)
    inc = Incident(
        id="INC-RET",
        signal_title="Freshness SLA breach",
        signal_source="alertmanager",
        bundle_id="bundle-sql-transform-101",
        bundle_hash="abc",
    )
    repo.create_incident(inc)

    diag_attempts: list[int] = []

    def mock_exec(agent: Any, task: Any) -> Any:
        tool_map = {t.name: t for t in agent.tools}
        if "Observation" in agent.role:
            tool_map["read_alerts"]._run()
            return ObserveDetectOutput(
                incident_id="INC-RET",
                is_real_incident=True,
                classification=TriageClassification.REAL_INCIDENT,
                failure_domain=FailureClass.SQL_TRANSFORM,
                severity=Severity.SEV2,
                first_affected_component="sql_transforms",
                evidence_ids=["EV-INV-RET-1"],
            )
        if "Investigation" in agent.role:
            tool_map["read_sql_transform"]._run()
            return InvestigateOutput(
                investigation_id="INV-RET",
                incident_id="INC-RET",
                hypotheses=[
                    InvestigateHypothesis(
                        hypothesis_id="HYP-1",
                        description="SQL division by zero.",
                        failure_domain="sql_transform",
                        component="sql_transforms",
                        supporting_evidence=["EV-INV-RET-2"],
                        confidence_score=0.85,
                        status=InvestigateHypothesisStatus.SUPPORTED,
                    )
                ],
            )
        # DIAGNOSE: fail first attempt with context_length_exceeded, succeed on compacted retry!
        diag_attempts.append(len(task.description))
        if len(diag_attempts) == 1:
            raise RuntimeError("Error code: 400 - context_length_exceeded: prompt is too long")
        return DiagnoseOutput(
            incident_id="INC-RET",
            diagnostic_status=DiagnosticStatus.CONFIRMED,
            root_cause="Division by zero in sql/transforms.sql",
            root_cause_evidence_ids=["EV-INV-RET-2"],
            failure_domain=FailureClass.SQL_TRANSFORM,
            severity=Severity.SEV2,
            first_affected_component="sql_transforms",
            supporting_evidence=["EV-INV-RET-2"],
        )

    settings = Settings(TRACEON_DB_PATH=str(tmp_path / "retry.db"), TRACEON_BUNDLES_DIR="data/bundles", LLM_API_KEY="test-key")
    svc = AgentExecutionService(repo=repo, settings=settings, crew_executor=mock_exec)
    report = svc.run_flow(inc, investigation_id="INV-RET")
    assert report is not None
    assert report.verdict == Verdict.CONFIRMED
    assert len(diag_attempts) == 2
    assert diag_attempts[1] < diag_attempts[0]
    retry_events = [e for e in repo.list_trace_events("INV-RET") if e.event_type == "LLM_RETRY"]
    assert len(retry_events) == 1


def test_11_unrecoverable_auth_error_does_not_retry(tmp_path: Path) -> None:
    db = Database(tmp_path / "auth.db")
    repo = Repository(db)
    inc = Incident(
        id="INC-AUTH",
        signal_title="Test auth fail",
        signal_source="alertmanager",
        bundle_id="bundle-sql-transform-101",
        bundle_hash="abc",
    )
    repo.create_incident(inc)

    diag_calls = [0]

    def mock_exec(agent: Any, task: Any) -> Any:
        if "Observation" in agent.role:
            return ObserveDetectOutput(
                incident_id="INC-AUTH",
                is_real_incident=True,
                classification=TriageClassification.REAL_INCIDENT,
                failure_domain=FailureClass.SQL_TRANSFORM,
                severity=Severity.SEV2,
                first_affected_component="sql_transforms",
            )
        if "Investigation" in agent.role:
            return InvestigateOutput(investigation_id="INV-AUTH", incident_id="INC-AUTH", hypotheses=[])
        diag_calls[0] += 1
        raise RuntimeError("HTTP 401 Unauthorized: invalid api key")

    settings = Settings(TRACEON_DB_PATH=str(tmp_path / "auth.db"), TRACEON_BUNDLES_DIR="data/bundles", LLM_API_KEY="test-key")
    svc = AgentExecutionService(repo=repo, settings=settings, crew_executor=mock_exec)
    with pytest.raises(RuntimeError, match="401 Unauthorized"):
        svc.run_flow(inc, investigation_id="INV-AUTH")
    assert diag_calls[0] == 1


def test_12_verifier_rejects_invalid_evidence_and_preserves_contradictions() -> None:
    ev_map = {
        "EV-1": _ev("EV-1", "pipeline_log", "logs/p.log", "ERROR divide by zero"),
        "EV-2": _ev("EV-2", "pipeline_log", "logs/p.log", "INFO retry succeeded"),
    }
    bad = verify_claims_deterministically(
        [Claim(id="CLM-1", statement="Bad claim", evidence_ids=["EV-999"])],
        ev_map,
    )
    assert bad[0].verified is False

    packet = build_diagnose_packet(_sample_detection(), _sample_investigation(), ev_map, compaction_level=0)
    # Contradictory evidence key preserved in packet
    assert "contradictory_evidence" in packet.text
