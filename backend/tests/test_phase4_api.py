from __future__ import annotations

import io
import json
import re
import time
import zipfile
from pathlib import Path
from typing import Type, TypeVar

from fastapi.testclient import TestClient
from pydantic import BaseModel

from app.api.deps import AppContainer, set_container
from app.api.main import app
from app.config import Settings
from tests.test_phase3_agent_and_verifier import MockSQLInvestigationLLM

T = TypeVar("T", bound=BaseModel)


class DynamicMockLLM(MockSQLInvestigationLLM):
    def complete_structured(
        self, system_prompt: str, user_prompt: str, response_model: Type[T], step_name: str = "unknown"
    ) -> tuple[T, int]:
        if step_name == "report_synthesis":
            ev_ids = re.findall(r'evidence_id="(EV-[A-Z0-9-]+)"', user_prompt)
            e4 = ev_ids[3] if len(ev_ids) > 3 else ev_ids[0]
            e5 = ev_ids[4] if len(ev_ids) > 4 else ev_ids[-1]
            data = {
                "root_causes": [
                    {
                        "statement": "Commit c7d8e9f in sql/transforms.sql removed SAFE_DIVIDE, causing division by zero.",
                        "evidence_ids": [e4, e5],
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
                        "evidence_ids": [e4],
                    }
                ],
                "missing_evidence": [],
                "suggested_next_checks": ["Review commit c7d8e9f and restore SAFE_DIVIDE."],
            }
            return response_model.model_validate(data), 120
        return super().complete_structured(system_prompt, user_prompt, response_model, step_name)


def _make_test_container(tmp_path: Path) -> AppContainer:
    bundles = tmp_path / "bundles"
    bundles.mkdir()
    # Copy one generated bundle into tmp_path
    src = Path("data/bundles/bundle-sql-transform-101")
    dst = bundles / "bundle-sql-transform-101"
    for f in src.rglob("*"):
        if f.is_file():
            target = dst / f.relative_to(src)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(f.read_bytes())

    settings = Settings(
        TRACEON_DB_PATH=str(tmp_path / "test_api.db"),
        TRACEON_BUNDLES_DIR=str(bundles),
        TRACEON_UPLOADS_DIR=str(tmp_path / "uploads"),
        TRACEON_RECORDINGS_DIR=str(tmp_path / "recordings"),
        LLM_API_KEY="",
    )
    c = AppContainer(settings=settings)
    c.build_llm = lambda bundle_id, use_replay=None: (DynamicMockLLM(), False)  # type: ignore[method-assign]
    set_container(c)
    return c


def test_api_health_scenarios_and_upload_security(tmp_path: Path) -> None:
    _make_test_container(tmp_path)
    client = TestClient(app)

    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"

    r_scen = client.get("/api/scenarios")
    assert r_scen.status_code == 200
    assert len(r_scen.json()) == 1

    # Path traversal zip upload must be rejected
    bad_buf = io.BytesIO()
    with zipfile.ZipFile(bad_buf, "w") as zf:
        zf.writestr("../escape.txt", "bad")
    bad_buf.seek(0)
    r_bad = client.post("/api/scenarios/upload", files={"file": ("bad.zip", bad_buf.getvalue(), "application/zip")})
    assert r_bad.status_code == 400

    # Collision with read-only bundle must be rejected (409)
    dup_buf = io.BytesIO()
    with zipfile.ZipFile(dup_buf, "w") as zf:
        zf.writestr(
            "manifest.json",
            json.dumps(
                {
                    "bundle_id": "bundle-sql-transform-101",
                    "name": "dup",
                    "description": "dup",
                    "fault_type": "sql_transform",
                    "seed": 101,
                }
            ),
        )
    r_dup = client.post("/api/scenarios/upload", files={"file": ("dup.zip", dup_buf.getvalue(), "application/zip")})
    assert r_dup.status_code == 409

    # Valid upload goes into writable uploads_root and is available to list & create incident
    ok_buf = io.BytesIO()
    with zipfile.ZipFile(ok_buf, "w") as zf:
        zf.writestr(
            "manifest.json",
            json.dumps(
                {
                    "bundle_id": "bundle-uploaded-test-901",
                    "name": "Uploaded Test",
                    "description": "Uploaded test bundle",
                    "fault_type": "sql_transform",
                    "seed": 901,
                    "simulated": True,
                }
            ),
        )
    r_ok = client.post("/api/scenarios/upload", files={"file": ("ok.zip", ok_buf.getvalue(), "application/zip")})
    assert r_ok.status_code == 200
    assert r_ok.json()["bundle_id"] == "bundle-uploaded-test-901"
    assert any(s["bundle_id"] == "bundle-uploaded-test-901" for s in client.get("/api/scenarios").json())
    r_inc = client.post(
        "/api/incidents",
        json={"signal_title": "Uploaded test", "signal_source": "test", "bundle_id": "bundle-uploaded-test-901"},
    )
    assert r_inc.status_code == 200

    # Evaluation results endpoint returns list without 500
    r_eval_list = client.get("/api/evaluation/results")
    assert r_eval_list.status_code == 200
    assert isinstance(r_eval_list.json(), list)

    # Evaluation run with missing key (live mode) or missing recordings (replay) returns 400, never 500
    r_eval_live = client.post("/api/evaluation/run", json={"repeats": 1, "replay_mode": False})
    assert r_eval_live.status_code == 400
    r_eval_rep = client.post("/api/evaluation/run", json={"repeats": 1, "replay_mode": True})
    assert r_eval_rep.status_code == 400


def test_api_full_investigation_lifecycle_sse_and_review(tmp_path: Path) -> None:
    _make_test_container(tmp_path)
    client = TestClient(app)

    # 1. Create incident
    r_inc = client.post(
        "/api/incidents",
        json={
            "signal_title": "Warehouse freshness SLA breach",
            "signal_source": "alertmanager",
            "bundle_id": "bundle-sql-transform-101",
        },
    )
    assert r_inc.status_code == 200
    inc_id = r_inc.json()["id"]

    # 2. Start investigation (using test-mocked build_llm via replay_mode=True)
    r_inv = client.post("/api/investigations", json={"incident_id": inc_id, "replay_mode": True})
    assert r_inv.status_code == 200
    inv_id = r_inv.json()["investigation_id"]

    # Wait for background thread to finish
    for _ in range(40):
        st = client.get(f"/api/investigations/{inv_id}").json()
        if st["state"] == "AWAITING_HUMAN_REVIEW":
            break
        time.sleep(0.05)

    assert st["state"] == "AWAITING_HUMAN_REVIEW"
    assert st["verdict"] == "CONFIRMED"

    # 3. Check evidence, hypotheses, graph, trace, report, markdown
    assert len(client.get(f"/api/investigations/{inv_id}/evidence").json()) >= 4
    assert len(client.get(f"/api/investigations/{inv_id}/hypotheses").json()) >= 3
    graph = client.get(f"/api/investigations/{inv_id}/graph").json()
    assert len(graph["nodes"]) >= 5
    trace = client.get(f"/api/investigations/{inv_id}/trace").json()
    assert len(trace["tool_calls"]) >= 4
    assert len(trace["events"]) >= 5

    rep = client.get(f"/api/investigations/{inv_id}/report").json()
    assert rep["verdict"] == "CONFIRMED"

    md = client.get(f"/api/investigations/{inv_id}/report/markdown")
    assert md.status_code == 200
    assert "Diagnostic Report" in md.text

    # 4. SSE resume via after_sequence
    sse = client.get(f"/api/investigations/{inv_id}/events?after_sequence=2")
    assert sse.status_code == 200
    assert "id: 3" in sse.text

    # 5. Human review
    rev = client.post(
        f"/api/investigations/{inv_id}/review",
        json={"decision": "ACCEPT", "reviewer": "sre-lead", "note": "Verified SQL bug."},
    )
    assert rev.status_code == 200
    assert rev.json()["decision"] == "ACCEPT"
    assert len(client.get(f"/api/investigations/{inv_id}/reviews").json()) == 1

    # 6. Overview reflects real DB counts
    ov = client.get("/api/overview").json()
    assert ov["incident_count"] == 1
    assert ov["investigation_count"] == 1
