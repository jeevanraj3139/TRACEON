from __future__ import annotations

import json
from pathlib import Path

from app.models import (
    Evidence,
    FailureClass,
    Hypothesis,
    HypothesisStatus,
    Incident,
    Investigation,
    InvestigationState,
    ToolCall,
    TraceEvent,
    TrustFlag,
)
from app.storage import Database, Repository
from simulator.generator import generate_initial_scenarios, generate_scenario


def test_sqlite_repository_roundtrip(tmp_path: Path) -> None:
    db = Database(tmp_path / "test.db")
    repo = Repository(db)

    inc = Incident(
        id="INC-001",
        signal_title="Warehouse stale",
        signal_source="alertmanager",
        signal_payload={"lag": 34},
        bundle_id="bundle-sql-transform-101",
        bundle_hash="abc123",
    )
    repo.create_incident(inc)
    assert repo.get_incident("INC-001") is not None
    assert len(repo.list_incidents()) == 1

    inv = Investigation(
        id="INV-001",
        incident_id="INC-001",
        bundle_id=inc.bundle_id,
        bundle_hash="abc123",
    )
    repo.create_investigation(inv)
    fetched_inv = repo.get_investigation("INV-001")
    assert fetched_inv is not None
    assert fetched_inv.state == InvestigationState.INTAKE

    ev = Evidence(
        id="EV-INV-001-1",
        investigation_id="INV-001",
        source_type="pipeline_log",
        source_reference="logs/pipeline.log:L1-L5",
        tool_call_id="TC-1",
        redacted_content="ERROR division by zero",
        content_hash="deadbeef",
        simulated=True,
        trust_flags=[TrustFlag(flag_type="NONE", severity="INFO", detail="ok")],
    )
    repo.add_evidence(ev)
    assert len(repo.list_evidence("INV-001")) == 1

    hyp = Hypothesis(
        id="HYP-1",
        investigation_id="INV-001",
        statement="SQL division by zero in mart_deliveries",
        failure_class=FailureClass.SQL_TRANSFORM,
        component="sql_transforms",
        status=HypothesisStatus.PROPOSED,
    )
    repo.upsert_hypothesis(hyp)
    assert len(repo.list_hypotheses("INV-001")) == 1

    tc = ToolCall(
        id="TC-1",
        investigation_id="INV-001",
        sequence=1,
        tool_name="read_alerts",
        arguments={},
        reason="Inspect initial alerts",
    )
    repo.add_tool_call(tc)
    assert len(repo.list_tool_calls("INV-001")) == 1

    te = TraceEvent(
        id="TR-1",
        investigation_id="INV-001",
        sequence=1,
        event_type="STATE_CHANGE",
        state=InvestigationState.INTAKE,
        message="Started intake",
    )
    repo.add_trace_event(te)
    assert len(repo.list_trace_events("INV-001")) == 1


def test_simulator_generates_three_scenarios_with_isolated_ground_truth(tmp_path: Path) -> None:
    bundles_dir = tmp_path / "bundles"
    gt_dir = tmp_path / "ground_truth"

    res = generate_initial_scenarios(bundles_dir=bundles_dir, ground_truth_dir=gt_dir)
    assert len(res) >= 3

    for item in res:
        bid = item["bundle_id"]
        bdir = bundles_dir / bid
        assert (bdir / "manifest.json").exists()
        assert (bdir / "alerts.json").exists()
        assert (bdir / "logs" / "pipeline.log").exists()
        assert (bdir / "dependencies.json").exists()
        # Ground truth must NOT be inside the bundle directory
        assert not (bdir / "ground_truth.json").exists()
        gt_file = gt_dir / f"{bid}.json"
        assert gt_file.exists()
        gt_data = json.loads(gt_file.read_text(encoding="utf-8"))
        assert "expected_verdict" in gt_data


def test_simulator_deterministic_seed(tmp_path: Path) -> None:
    r1 = generate_scenario("sql_transform", seed=77, bundles_dir=tmp_path / "b1", ground_truth_dir=tmp_path / "g1")
    r2 = generate_scenario("sql_transform", seed=77, bundles_dir=tmp_path / "b2", ground_truth_dir=tmp_path / "g2")
    assert r1["bundle_hash"] == r2["bundle_hash"]
