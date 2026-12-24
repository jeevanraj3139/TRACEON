from __future__ import annotations

import json
from pathlib import Path
from typing import Type, TypeVar

import networkx as nx
import pytest
from pydantic import BaseModel

from app.agent.orchestrator import InvestigationOrchestrator
from app.agent.verifier import (
    audit_claims_with_llm,
    verify_causal_chain,
    verify_claims_deterministically,
)
from app.llm.client import LLMClient, LLMConfigurationError, OpenAICompatibleLLMClient
from app.llm.replay import ReplayLLMClient
from app.models import (
    BudgetConfig,
    CausalLink,
    Claim,
    Evidence,
    Incident,
    InvestigationState,
    Verdict,
)
from app.storage import Database, Repository

T = TypeVar("T", bound=BaseModel)


class MockSQLInvestigationLLM(LLMClient):
    """Test-only mock LLM that exercises full state machine including challenge & verification."""

    model_name = "mock-test-llm"

    def __init__(self, trigger_reopen: bool = False) -> None:
        self.step = 0
        self.trigger_reopen = trigger_reopen

    def complete_structured(
        self, system_prompt: str, user_prompt: str, response_model: Type[T], step_name: str = "unknown"
    ) -> tuple[T, int]:
        self.step += 1
        if step_name == "triage":
            data = {
                "classification": "REAL_INCIDENT",
                "failure_domain": "sql_transform",
                "first_affected_component": "sql_transforms",
                "rationale": "Run failed and warehouse freshness breached SLA.",
                "cited_evidence_ids": ["EV-INV-TEST-1", "EV-INV-TEST-2"],
            }
        elif step_name == "hypothesize":
            data = {
                "hypotheses": [
                    {
                        "statement": "SQL transform division by zero introduced by recent commit.",
                        "failure_class": "sql_transform",
                        "component": "sql_transforms",
                        "confirming_predictions": ["pipeline.log shows division by zero", "git diff removes SAFE_DIVIDE"],
                        "refuting_predictions": ["SQL ran unchanged since last success"],
                    },
                    {
                        "statement": "Upstream schema contract broke column names.",
                        "failure_class": "schema_contract",
                        "component": "raw_shipments",
                        "confirming_predictions": ["diff_schema shows removed column"],
                        "refuting_predictions": ["schema version unchanged"],
                    },
                    {
                        "statement": "GCP BigQuery outage caused job failure.",
                        "failure_class": "gcp_platform",
                        "component": "gcp_bigquery",
                        "confirming_predictions": ["platform_status shows BigQuery incident"],
                        "refuting_predictions": ["BigQuery is OPERATIONAL"],
                    },
                ]
            }
        elif step_name == "plan":
            if self.step == 3:
                data = {
                    "action": "CALL_TOOL",
                    "tool_name": "search_pipeline_logs",
                    "arguments": {"level": "ERROR"},
                    "reason": "Check pipeline error logs for exact SQL or schema failure.",
                    "hypothesis_id": "HYP-1",
                }
            else:
                data = {
                    "action": "CALL_TOOL",
                    "tool_name": "get_git_diff",
                    "arguments": {"commit_hash": "c7d8e9f"},
                    "reason": "Inspect commit c7d8e9f diff to confirm SQL change.",
                    "hypothesis_id": "HYP-1",
                }
        elif step_name == "evaluate":
            if "division by zero" in user_prompt:
                data = {
                    "assessments": [
                        {"hypothesis_id": "HYP-1", "stance": "SUPPORTS", "rationale": "Error log confirms division by zero in mart_deliveries.sql."},
                        {"hypothesis_id": "HYP-2", "stance": "CONTRADICTS", "rationale": "Failure is division by zero, not missing column."},
                        {"hypothesis_id": "HYP-3", "stance": "NEUTRAL", "rationale": "Platform status not yet checked."},
                    ],
                    "new_hypotheses": [],
                    "summary": "Log points to SQL division by zero.",
                }
            else:
                data = {
                    "assessments": [
                        {"hypothesis_id": "HYP-1", "stance": "SUPPORTS", "rationale": "Commit c7d8e9f replaced SAFE_DIVIDE with raw division."},
                    ],
                    "new_hypotheses": [],
                    "summary": "Git diff confirms SQL bug.",
                }
        elif step_name == "challenge":
            data = {
                "tool_name": "get_platform_status",
                "arguments": {},
                "reason": "Adversarial check: verify if a GCP BigQuery outage could explain the failure instead.",
                "hypothesis_id": "HYP-1",
            }
        elif step_name == "challenge_evaluate":
            stance = "CONTRADICTS" if self.trigger_reopen else "SUPPORTS"
            data = {
                "assessments": [
                    {
                        "hypothesis_id": "HYP-1",
                        "stance": stance,
                        "rationale": "Simulated contradiction" if self.trigger_reopen else "GCP BigQuery is OPERATIONAL; SQL bug stands.",
                        "refutes_hypothesis": self.trigger_reopen,
                    }
                ],
                "new_hypotheses": [],
                "summary": "Challenge complete.",
            }
        elif step_name == "report_synthesis":
            data = {
                "root_causes": [
                    {
                        "statement": "Commit c7d8e9f in sql/transforms.sql removed SAFE_DIVIDE, causing division by zero.",
                        "evidence_ids": ["EV-INV-TEST-4", "EV-INV-TEST-5"],
                    }
                ],
                "symptom_vs_actual_cause": "Symptom: warehouse freshness SLA breach. Actual cause: division by zero in mart_deliveries.sql.",
                "causal_chain": [
                    {
                        "source_component": "sql_transforms",
                        "target_component": "warehouse_deliveries",
                        "mechanism": "Division by zero aborts mart_deliveries materialization.",
                        "source_timestamp": "2026-12-20T09:52:00+00:00",
                        "target_timestamp": "2026-12-20T09:54:00+00:00",
                        "evidence_ids": ["EV-INV-TEST-4"],
                    }
                ],
                "missing_evidence": [],
                "suggested_next_checks": ["Review commit c7d8e9f and restore SAFE_DIVIDE."],
            }
        elif step_name == "claim_audit":
            data = {
                "audits": [{"claim_id": "CLM-1", "supported": True, "reason": "Logs and diff directly support the claim."}]
            }
        else:
            raise AssertionError(f"Unexpected step_name: {step_name}")

        return response_model.model_validate(data), 120


def test_verifier_rejects_fake_ids_and_mismatched_commits() -> None:
    ev_map = {
        "EV-1-1": Evidence(
            id="EV-1-1",
            investigation_id="INV-1",
            source_type="git_diff",
            source_reference="git_diffs/c7d8e9f.diff:L1-L4",
            tool_call_id="TC-1",
            redacted_content="- SAFE_DIVIDE(...)\n+ (... / weight_kg)",
            content_hash="abcd",
        )
    }
    claims = [
        Claim(id="CLM-1", statement="Fake evidence id", evidence_ids=["EV-999"]),
        Claim(id="CLM-2", statement="Commit deadbeef broke things", evidence_ids=["EV-1-1"]),
        Claim(id="CLM-3", statement="Commit c7d8e9f removed SAFE_DIVIDE", evidence_ids=["EV-1-1"]),
    ]
    res = verify_claims_deterministically(claims, ev_map)
    assert res[0].verified is False and res[0].verification_status == "UNVERIFIED"
    assert res[1].verified is False and res[1].verification_status == "UNVERIFIED"
    assert res[2].verified is True and res[2].verification_status == "VERIFIED"


def test_causal_chain_requires_time_order_and_dependency_path() -> None:
    g = nx.DiGraph()
    g.add_edge("sql_transforms", "warehouse_deliveries")
    ev_map = {
        "EV-1-1": Evidence(
            id="EV-1-1",
            investigation_id="INV-1",
            source_type="pipeline_log",
            source_reference="logs/pipeline.log",
            tool_call_id="TC-1",
            redacted_content="ERROR",
            content_hash="abcd",
        )
    }
    bad_time = CausalLink(
        source_component="sql_transforms",
        target_component="warehouse_deliveries",
        mechanism="test",
        source_timestamp="2026-12-20T10:05:00+00:00",
        target_timestamp="2026-12-20T10:00:00+00:00",
        evidence_ids=["EV-1-1"],
    )
    bad_path = CausalLink(
        source_component="warehouse_deliveries",
        target_component="sql_transforms",
        mechanism="reverse",
        source_timestamp="2026-12-20T10:00:00+00:00",
        target_timestamp="2026-12-20T10:05:00+00:00",
        evidence_ids=["EV-1-1"],
    )
    good = CausalLink(
        source_component="sql_transforms",
        target_component="warehouse_deliveries",
        mechanism="materializes",
        source_timestamp="2026-12-20T10:00:00+00:00",
        target_timestamp="2026-12-20T10:05:00+00:00",
        evidence_ids=["EV-1-1"],
    )
    out = verify_causal_chain([bad_time, bad_path, good], ev_map, g)
    assert out[0].verified is False
    assert out[1].verified is False
    assert out[2].verified is True


def test_orchestrator_end_to_end_and_replay(tmp_path: Path) -> None:
    db = Database(tmp_path / "test.db")
    repo = Repository(db)
    inc = Incident(
        id="INC-TEST",
        signal_title="Warehouse freshness SLA breach",
        signal_source="alertmanager",
        bundle_id="bundle-sql-transform-101",
        bundle_hash="b1c509096fcd5a71",
    )
    repo.create_incident(inc)

    orch = InvestigationOrchestrator(repo=repo, llm=MockSQLInvestigationLLM(), bundles_root=Path("data/bundles"))
    report = orch.run_investigation(inc, investigation_id="INV-TEST")

    assert report.verdict == Verdict.CONFIRMED
    assert report.root_causes[0].verified is True
    assert report.causal_chain[0].verified is True
    assert report.confidence.score >= 0.70

    inv = repo.get_investigation("INV-TEST")
    assert inv is not None
    assert inv.state == InvestigationState.AWAITING_HUMAN_REVIEW

    hyps = repo.list_hypotheses("INV-TEST")
    assert len(hyps) >= 3
    assert len({h.failure_class for h in hyps}) >= 2

    # Verify trace events recorded
    traces = repo.list_trace_events("INV-TEST")
    states_seen = [t.state.value for t in traces]
    assert "TRIAGE" in states_seen
    assert "HYPOTHESIZE" in states_seen
    assert "CHALLENGE" in states_seen
    assert "VERIFY" in states_seen
    assert "AWAITING_HUMAN_REVIEW" in states_seen


def test_missing_api_key_raises_clear_error(tmp_path: Path) -> None:
    client = OpenAICompatibleLLMClient(base_url="https://integrate.api.nvidia.com/v1", api_key="", model="test")
    with pytest.raises(LLMConfigurationError):
        client.complete_structured("sys", "usr", Claim, step_name="test")

    with pytest.raises(LLMConfigurationError):
        ReplayLLMClient(tmp_path / "nonexistent.json")


def test_orchestrator_reopens_on_challenge_contradiction(tmp_path: Path) -> None:
    db = Database(tmp_path / "reopen.db")
    repo = Repository(db)
    inc = Incident(
        id="INC-REOPEN",
        signal_title="Warehouse freshness SLA breach",
        signal_source="alertmanager",
        bundle_id="bundle-sql-transform-101",
        bundle_hash="b1c509096fcd5a71",
    )
    repo.create_incident(inc)

    orch = InvestigationOrchestrator(
        repo=repo,
        llm=MockSQLInvestigationLLM(trigger_reopen=True),
        bundles_root=Path("data/bundles"),
    )
    report = orch.run_investigation(inc, investigation_id="INV-REOPEN", budget_config=BudgetConfig(max_tool_calls=8))
    hyps = repo.list_hypotheses("INV-REOPEN")
    assert any(any(sh.to_status.value == "REOPENED" for sh in h.status_history) for h in hyps)
    assert report.investigation_id == "INV-REOPEN"


def test_all_playbooks_load_cleanly() -> None:
    from app.playbooks.loader import list_playbooks

    pbs = list_playbooks()
    expected = {
        "data_pipeline",
        "schema_contract",
        "sql_transform",
        "gcp_platform",
        "auth_connectivity",
        "infra_config",
        "api_dependency",
        "data_quality",
        "app_code",
        "generic",
    }
    assert expected.issubset(set(pbs.keys()))
    for name in expected:
        assert "candidate_tools" in pbs[name]
        assert "confirming_checks" in pbs[name]
        assert "refuting_checks" in pbs[name]
