from __future__ import annotations

from pathlib import Path

from app.models import FailureClass, Hypothesis, HypothesisStatus, Incident, Investigation
from app.storage import Database, Repository


def test_hypotheses_do_not_collide_across_investigations(tmp_path: Path) -> None:
    db = Database(tmp_path / "test_hyps.db")
    repo = Repository(db)

    for idx in (1, 2):
        inc = Incident(id=f"INC-{idx}", signal_title=f"Alert {idx}", signal_source="monitoring_alert", bundle_id="b1")
        repo.create_incident(inc)
        inv = Investigation(id=f"INV-{idx}", incident_id=inc.id, bundle_id="b1", bundle_hash="abc123")
        repo.create_investigation(inv)
        hyp = Hypothesis(
            id="HYP-1",
            investigation_id=inv.id,
            statement=f"Root cause hypothesis for {inv.id}",
            failure_class=FailureClass.SQL_TRANSFORM,
            component="sql_transform",
            supporting_evidence_ids=[f"EV-{inv.id}-1"],
            status=HypothesisStatus.SUPPORTED,
            score=0.9 if idx == 1 else 0.7,
        )
        repo.upsert_hypothesis(hyp)

    h1 = repo.list_hypotheses("INV-1")
    h2 = repo.list_hypotheses("INV-2")
    assert len(h1) == 1 and h1[0].statement == "Root cause hypothesis for INV-1"
    assert len(h2) == 1 and h2[0].statement == "Root cause hypothesis for INV-2"
