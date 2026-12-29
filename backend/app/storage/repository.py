from __future__ import annotations

import json
from typing import Any

from app.models import (
    AgentExecution,
    BudgetConfig,
    BudgetUsage,
    DiagnosticReport,
    EvaluationReport,
    Evidence,
    FailureClass,
    HumanReview,
    Hypothesis,
    HypothesisEvidenceLink,
    HypothesisStatus,
    HypothesisStatusChange,
    Incident,
    Investigation,
    InvestigationState,
    Severity,
    ToolCall,
    ToolCallStatus,
    TraceEvent,
    TriageClassification,
    TrustFlag,
    Verdict,
)
from app.storage.database import Database


class Repository:
    def __init__(self, db: Database) -> None:
        self.db = db

    # ---- Incidents ----
    def create_incident(self, incident: Incident) -> Incident:
        with self.db.connect() as conn:
            conn.execute(
                """
                INSERT INTO incidents (id, signal_title, signal_source, signal_payload, bundle_id, bundle_hash, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    incident.id,
                    incident.signal_title,
                    incident.signal_source,
                    json.dumps(incident.signal_payload),
                    incident.bundle_id,
                    incident.bundle_hash,
                    incident.status,
                    incident.created_at.isoformat(),
                ),
            )
        return incident

    def get_incident(self, incident_id: str) -> Incident | None:
        with self.db.connect() as conn:
            row = conn.execute("SELECT * FROM incidents WHERE id = ?", (incident_id,)).fetchone()
        if not row:
            return None
        return Incident(
            id=row["id"],
            signal_title=row["signal_title"],
            signal_source=row["signal_source"],
            signal_payload=json.loads(row["signal_payload"]),
            bundle_id=row["bundle_id"],
            bundle_hash=row["bundle_hash"],
            status=row["status"],
            created_at=row["created_at"],
        )

    def list_incidents(self, limit: int = 100) -> list[Incident]:
        with self.db.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM incidents ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
        return [
            Incident(
                id=r["id"],
                signal_title=r["signal_title"],
                signal_source=r["signal_source"],
                signal_payload=json.loads(r["signal_payload"]),
                bundle_id=r["bundle_id"],
                bundle_hash=r["bundle_hash"],
                status=r["status"],
                created_at=r["created_at"],
            )
            for r in rows
        ]

    def update_incident_status(self, incident_id: str, status: str) -> None:
        with self.db.connect() as conn:
            conn.execute("UPDATE incidents SET status = ? WHERE id = ?", (status, incident_id))

    # ---- Investigations ----
    def create_investigation(self, inv: Investigation) -> Investigation:
        with self.db.connect() as conn:
            conn.execute(
                """
                INSERT INTO investigations (
                    id, incident_id, bundle_id, bundle_hash, state, classification, severity,
                    failure_domain, first_affected_component, verdict, budget_config, budget_usage,
                    model_name, prompt_version, config_hash, replay_mode, recording_id, error_message,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    inv.id,
                    inv.incident_id,
                    inv.bundle_id,
                    inv.bundle_hash,
                    inv.state.value,
                    inv.classification.value if inv.classification else None,
                    inv.severity.value if inv.severity else None,
                    inv.failure_domain.value if inv.failure_domain else None,
                    inv.first_affected_component,
                    inv.verdict.value if inv.verdict else None,
                    inv.budget_config.model_dump_json(),
                    inv.budget_usage.model_dump_json(),
                    inv.model_name,
                    inv.prompt_version,
                    inv.config_hash,
                    1 if inv.replay_mode else 0,
                    inv.recording_id,
                    inv.error_message,
                    inv.created_at.isoformat(),
                    inv.updated_at.isoformat(),
                ),
            )
        return inv

    def update_investigation(self, inv: Investigation) -> None:
        with self.db.connect() as conn:
            conn.execute(
                """
                UPDATE investigations SET
                    state = ?, classification = ?, severity = ?, failure_domain = ?,
                    first_affected_component = ?, verdict = ?, budget_usage = ?,
                    model_name = ?, prompt_version = ?, config_hash = ?,
                    replay_mode = ?, recording_id = ?, error_message = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    inv.state.value,
                    inv.classification.value if inv.classification else None,
                    inv.severity.value if inv.severity else None,
                    inv.failure_domain.value if inv.failure_domain else None,
                    inv.first_affected_component,
                    inv.verdict.value if inv.verdict else None,
                    inv.budget_usage.model_dump_json(),
                    inv.model_name,
                    inv.prompt_version,
                    inv.config_hash,
                    1 if inv.replay_mode else 0,
                    inv.recording_id,
                    inv.error_message,
                    inv.updated_at.isoformat(),
                    inv.id,
                ),
            )

    def _row_to_investigation(self, row: Any) -> Investigation:
        return Investigation(
            id=row["id"],
            incident_id=row["incident_id"],
            bundle_id=row["bundle_id"],
            bundle_hash=row["bundle_hash"],
            state=InvestigationState(row["state"]),
            classification=TriageClassification(row["classification"]) if row["classification"] else None,
            severity=Severity(row["severity"]) if row["severity"] else None,
            failure_domain=FailureClass(row["failure_domain"]) if row["failure_domain"] else None,
            first_affected_component=row["first_affected_component"],
            verdict=Verdict(row["verdict"]) if row["verdict"] else None,
            budget_config=BudgetConfig.model_validate_json(row["budget_config"]),
            budget_usage=BudgetUsage.model_validate_json(row["budget_usage"]),
            model_name=row["model_name"],
            prompt_version=row["prompt_version"],
            config_hash=row["config_hash"],
            replay_mode=bool(row["replay_mode"]),
            recording_id=row["recording_id"],
            error_message=row["error_message"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def get_investigation(self, investigation_id: str) -> Investigation | None:
        with self.db.connect() as conn:
            row = conn.execute("SELECT * FROM investigations WHERE id = ?", (investigation_id,)).fetchone()
        return self._row_to_investigation(row) if row else None

    def list_investigations(self, limit: int = 100) -> list[Investigation]:
        with self.db.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM investigations ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
        return [self._row_to_investigation(r) for r in rows]

    # ---- Evidence ----
    def add_evidence(self, ev: Evidence) -> Evidence:
        with self.db.connect() as conn:
            conn.execute(
                """
                INSERT INTO evidence (
                    id, investigation_id, source_type, source_reference, event_timestamp,
                    retrieved_at, tool_call_id, redacted_content, content_hash, simulated,
                    trust_flags, metadata
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    ev.id,
                    ev.investigation_id,
                    ev.source_type,
                    ev.source_reference,
                    ev.event_timestamp,
                    ev.retrieved_at.isoformat(),
                    ev.tool_call_id,
                    ev.redacted_content,
                    ev.content_hash,
                    1 if ev.simulated else 0,
                    json.dumps([f.model_dump() for f in ev.trust_flags]),
                    json.dumps(ev.metadata),
                ),
            )
        return ev

    def list_evidence(self, investigation_id: str) -> list[Evidence]:
        with self.db.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM evidence WHERE investigation_id = ? ORDER BY retrieved_at ASC, id ASC",
                (investigation_id,),
            ).fetchall()
        return [
            Evidence(
                id=r["id"],
                investigation_id=r["investigation_id"],
                source_type=r["source_type"],
                source_reference=r["source_reference"],
                event_timestamp=r["event_timestamp"],
                retrieved_at=r["retrieved_at"],
                tool_call_id=r["tool_call_id"],
                redacted_content=r["redacted_content"],
                content_hash=r["content_hash"],
                simulated=bool(r["simulated"]),
                trust_flags=[TrustFlag(**f) for f in json.loads(r["trust_flags"])],
                metadata=json.loads(r["metadata"]),
            )
            for r in rows
        ]

    # ---- Hypotheses ----
    def upsert_hypothesis(self, h: Hypothesis) -> None:
        with self.db.connect() as conn:
            conn.execute(
                """
                INSERT INTO hypotheses (
                    id, investigation_id, statement, failure_class, component,
                    confirming_predictions, refuting_predictions, supporting_evidence_ids,
                    contradicting_evidence_ids, neutral_evidence_ids, evidence_links,
                    status, score, status_history, challenge_run, challenge_survived
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(investigation_id, id) DO UPDATE SET
                    statement=excluded.statement,
                    failure_class=excluded.failure_class,
                    component=excluded.component,
                    confirming_predictions=excluded.confirming_predictions,
                    refuting_predictions=excluded.refuting_predictions,
                    supporting_evidence_ids=excluded.supporting_evidence_ids,
                    contradicting_evidence_ids=excluded.contradicting_evidence_ids,
                    neutral_evidence_ids=excluded.neutral_evidence_ids,
                    evidence_links=excluded.evidence_links,
                    status=excluded.status,
                    score=excluded.score,
                    status_history=excluded.status_history,
                    challenge_run=excluded.challenge_run,
                    challenge_survived=excluded.challenge_survived
                """,
                (
                    h.id,
                    h.investigation_id,
                    h.statement,
                    h.failure_class.value,
                    h.component,
                    json.dumps(h.confirming_predictions),
                    json.dumps(h.refuting_predictions),
                    json.dumps(h.supporting_evidence_ids),
                    json.dumps(h.contradicting_evidence_ids),
                    json.dumps(h.neutral_evidence_ids),
                    json.dumps([l.model_dump() for l in h.evidence_links]),
                    h.status.value,
                    h.score,
                    json.dumps([s.model_dump(mode="json") for s in h.status_history]),
                    1 if h.challenge_run else 0,
                    None if h.challenge_survived is None else (1 if h.challenge_survived else 0),
                ),
            )

    def list_hypotheses(self, investigation_id: str) -> list[Hypothesis]:
        with self.db.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM hypotheses WHERE investigation_id = ? ORDER BY score DESC, id ASC",
                (investigation_id,),
            ).fetchall()
        return [
            Hypothesis(
                id=r["id"],
                investigation_id=r["investigation_id"],
                statement=r["statement"],
                failure_class=FailureClass(r["failure_class"]),
                component=r["component"],
                confirming_predictions=json.loads(r["confirming_predictions"]),
                refuting_predictions=json.loads(r["refuting_predictions"]),
                supporting_evidence_ids=json.loads(r["supporting_evidence_ids"]),
                contradicting_evidence_ids=json.loads(r["contradicting_evidence_ids"]),
                neutral_evidence_ids=json.loads(r["neutral_evidence_ids"]),
                evidence_links=[HypothesisEvidenceLink(**l) for l in json.loads(r["evidence_links"])],
                status=HypothesisStatus(r["status"]),
                score=r["score"],
                status_history=[HypothesisStatusChange(**s) for s in json.loads(r["status_history"])],
                challenge_run=bool(r["challenge_run"]),
                challenge_survived=None if r["challenge_survived"] is None else bool(r["challenge_survived"]),
            )
            for r in rows
        ]

    # ---- Tool Calls ----
    def add_tool_call(self, tc: ToolCall) -> ToolCall:
        with self.db.connect() as conn:
            conn.execute(
                """
                INSERT INTO tool_calls (
                    id, investigation_id, sequence, tool_name, arguments, reason,
                    hypothesis_id, result_summary, evidence_ids, duration_ms, status, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    tc.id,
                    tc.investigation_id,
                    tc.sequence,
                    tc.tool_name,
                    json.dumps(tc.arguments),
                    tc.reason,
                    tc.hypothesis_id,
                    tc.result_summary,
                    json.dumps(tc.evidence_ids),
                    tc.duration_ms,
                    tc.status.value,
                    tc.created_at.isoformat(),
                ),
            )
        return tc

    def list_tool_calls(self, investigation_id: str) -> list[ToolCall]:
        with self.db.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM tool_calls WHERE investigation_id = ? ORDER BY sequence ASC",
                (investigation_id,),
            ).fetchall()
        return [
            ToolCall(
                id=r["id"],
                investigation_id=r["investigation_id"],
                sequence=r["sequence"],
                tool_name=r["tool_name"],
                arguments=json.loads(r["arguments"]),
                reason=r["reason"],
                hypothesis_id=r["hypothesis_id"],
                result_summary=r["result_summary"],
                evidence_ids=json.loads(r["evidence_ids"]),
                duration_ms=r["duration_ms"],
                status=ToolCallStatus(r["status"]),
                created_at=r["created_at"],
            )
            for r in rows
        ]

    # ---- Trace Events ----
    def add_trace_event(self, ev: TraceEvent) -> TraceEvent:
        with self.db.connect() as conn:
            conn.execute(
                """
                INSERT INTO trace_events (id, investigation_id, sequence, event_type, state, message, payload, timestamp)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    ev.id,
                    ev.investigation_id,
                    ev.sequence,
                    ev.event_type,
                    ev.state.value,
                    ev.message,
                    json.dumps(ev.payload),
                    ev.timestamp.isoformat(),
                ),
            )
        return ev

    def list_trace_events(self, investigation_id: str, after_sequence: int = 0) -> list[TraceEvent]:
        with self.db.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM trace_events WHERE investigation_id = ? AND sequence > ? ORDER BY sequence ASC",
                (investigation_id, after_sequence),
            ).fetchall()
        return [
            TraceEvent(
                id=r["id"],
                investigation_id=r["investigation_id"],
                sequence=r["sequence"],
                event_type=r["event_type"],
                state=InvestigationState(r["state"]),
                message=r["message"],
                payload=json.loads(r["payload"]),
                timestamp=r["timestamp"],
            )
            for r in rows
        ]

    # ---- Reports & Human Reviews ----
    def save_report(self, report: DiagnosticReport) -> None:
        with self.db.connect() as conn:
            conn.execute(
                """
                INSERT INTO reports (investigation_id, incident_id, report_json, generated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(investigation_id) DO UPDATE SET
                    report_json=excluded.report_json,
                    generated_at=excluded.generated_at
                """,
                (
                    report.investigation_id,
                    report.incident_id,
                    report.model_dump_json(),
                    report.generated_at.isoformat(),
                ),
            )

    def get_report(self, investigation_id: str) -> DiagnosticReport | None:
        with self.db.connect() as conn:
            row = conn.execute(
                "SELECT report_json FROM reports WHERE investigation_id = ?", (investigation_id,)
            ).fetchone()
        if not row:
            return None
        return DiagnosticReport.model_validate_json(row["report_json"])

    def add_human_review(self, review: HumanReview) -> HumanReview:
        with self.db.connect() as conn:
            conn.execute(
                """
                INSERT INTO human_reviews (id, investigation_id, decision, reviewer, note, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    review.id,
                    review.investigation_id,
                    review.decision.value,
                    review.reviewer,
                    review.note,
                    review.created_at.isoformat(),
                ),
            )
        return review

    def list_human_reviews(self, investigation_id: str) -> list[HumanReview]:
        with self.db.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM human_reviews WHERE investigation_id = ? ORDER BY created_at DESC",
                (investigation_id,),
            ).fetchall()
        return [
            HumanReview(
                id=r["id"],
                investigation_id=r["investigation_id"],
                decision=r["decision"],
                reviewer=r["reviewer"],
                note=r["note"],
                created_at=r["created_at"],
            )
            for r in rows
        ]

    # ---- Evaluation Runs ----
    def save_evaluation_report(self, report: EvaluationReport) -> None:
        with self.db.connect() as conn:
            conn.execute(
                """
                INSERT INTO evaluation_runs (id, report_json, created_at)
                VALUES (?, ?, ?)
                """,
                (report.id, report.model_dump_json(), report.created_at.isoformat()),
            )

    def list_evaluation_reports(self, limit: int = 20) -> list[EvaluationReport]:
        with self.db.connect() as conn:
            rows = conn.execute(
                "SELECT report_json FROM evaluation_runs ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
        return [EvaluationReport.model_validate_json(r["report_json"]) for r in rows]

    # ---- Agent Executions ----
    def upsert_agent_execution(self, rec: AgentExecution) -> None:
        with self.db.connect() as conn:
            conn.execute(
                """
                INSERT INTO agent_executions (
                    id, investigation_id, agent_name, cycle, status, current_task,
                    tools_called, evidence_discovered, output_summary, output_json,
                    error_message, started_at, completed_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    status=excluded.status,
                    current_task=excluded.current_task,
                    tools_called=excluded.tools_called,
                    evidence_discovered=excluded.evidence_discovered,
                    output_summary=excluded.output_summary,
                    output_json=excluded.output_json,
                    error_message=excluded.error_message,
                    started_at=excluded.started_at,
                    completed_at=excluded.completed_at
                """,
                (
                    rec.id,
                    rec.investigation_id,
                    rec.agent_name,
                    rec.cycle,
                    rec.status,
                    rec.current_task,
                    json.dumps(rec.tools_called),
                    json.dumps(rec.evidence_discovered),
                    rec.output_summary,
                    json.dumps(rec.output_json),
                    rec.error_message,
                    rec.started_at.isoformat() if rec.started_at else None,
                    rec.completed_at.isoformat() if rec.completed_at else None,
                ),
            )

    def list_agent_executions(self, investigation_id: str) -> list[AgentExecution]:
        with self.db.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM agent_executions WHERE investigation_id = ? ORDER BY cycle ASC, started_at ASC, id ASC",
                (investigation_id,),
            ).fetchall()
        return [
            AgentExecution(
                id=r["id"],
                investigation_id=r["investigation_id"],
                agent_name=r["agent_name"],
                cycle=r["cycle"],
                status=r["status"],
                current_task=r["current_task"],
                tools_called=json.loads(r["tools_called"]),
                evidence_discovered=json.loads(r["evidence_discovered"]),
                output_summary=r["output_summary"],
                output_json=json.loads(r["output_json"]),
                error_message=r["error_message"],
                started_at=r["started_at"],
                completed_at=r["completed_at"],
            )
            for r in rows
        ]

    # ---- Level 02: Remediation Recommendations ----
    def save_recommendation(self, rec: "RemediationRecommendation") -> None:
        with self.db.connect() as conn:
            conn.execute(
                """
                INSERT INTO remediation_recommendations (
                    id, investigation_id, version, recommendation_json, created_at
                ) VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    version=excluded.version,
                    recommendation_json=excluded.recommendation_json
                """,
                (
                    rec.recommendation_id,
                    rec.investigation_id,
                    rec.version,
                    rec.model_dump_json(),
                    rec.created_at.isoformat(),
                ),
            )

    def list_recommendations(self, investigation_id: str) -> list["RemediationRecommendation"]:
        from app.models.remediation import RemediationRecommendation

        with self.db.connect() as conn:
            rows = conn.execute(
                "SELECT recommendation_json FROM remediation_recommendations WHERE investigation_id = ? ORDER BY version DESC, created_at DESC",
                (investigation_id,),
            ).fetchall()
        return [RemediationRecommendation.model_validate_json(r["recommendation_json"]) for r in rows]

    def get_latest_recommendation(self, investigation_id: str) -> "RemediationRecommendation | None":
        items = self.list_recommendations(investigation_id)
        return items[0] if items else None

    # ---- Level 02: Approval Packages & Decisions ----
    def save_approval_package(self, pkg: "ApprovalPackage") -> None:
        with self.db.connect() as conn:
            conn.execute(
                """
                INSERT INTO approval_packages (
                    id, investigation_id, version, status, package_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    status=excluded.status,
                    package_json=excluded.package_json
                """,
                (
                    pkg.package_id,
                    pkg.investigation_id,
                    pkg.version,
                    pkg.status,
                    pkg.model_dump_json(),
                    pkg.created_at.isoformat(),
                ),
            )

    def list_approval_packages(self, investigation_id: str) -> list["ApprovalPackage"]:
        from app.models.remediation import ApprovalPackage

        with self.db.connect() as conn:
            rows = conn.execute(
                "SELECT status, package_json FROM approval_packages WHERE investigation_id = ? ORDER BY version DESC, created_at DESC",
                (investigation_id,),
            ).fetchall()
        pkgs = []
        for r in rows:
            pkg = ApprovalPackage.model_validate_json(r["package_json"])
            pkg.status = r["status"]
            decs = self.list_approval_decisions(pkg.package_id)
            pkg.human_decisions = decs
            pkg.latest_decision = decs[-1] if decs else None
            if decs:
                pkg.status = decs[-1].resulting_state
            pkgs.append(pkg)
        return pkgs

    def list_all_approval_packages(self, limit: int = 200) -> list["ApprovalPackage"]:
        from app.models.remediation import ApprovalPackage

        with self.db.connect() as conn:
            rows = conn.execute(
                "SELECT status, package_json FROM approval_packages ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        pkgs = []
        for r in rows:
            pkg = ApprovalPackage.model_validate_json(r["package_json"])
            pkg.status = r["status"]
            pkgs.append(pkg)
        return pkgs

    def get_latest_approval_package(self, investigation_id: str) -> "ApprovalPackage | None":
        items = self.list_approval_packages(investigation_id)
        return items[0] if items else None

    def get_approval_package(self, package_id: str) -> "ApprovalPackage | None":
        from app.models.remediation import ApprovalPackage

        with self.db.connect() as conn:
            row = conn.execute(
                "SELECT package_json FROM approval_packages WHERE id = ?",
                (package_id,),
            ).fetchone()
        if not row:
            return None
        pkg = ApprovalPackage.model_validate_json(row["package_json"])
        decs = self.list_approval_decisions(pkg.package_id)
        pkg.human_decisions = decs
        pkg.latest_decision = decs[-1] if decs else None
        return pkg

    def add_approval_decision(self, dec: "ApprovalDecisionRecord") -> None:
        with self.db.connect() as conn:
            conn.execute(
                """
                INSERT INTO approval_decisions (
                    id, package_id, investigation_id, decision, resulting_state, reviewer, comment, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    dec.id,
                    dec.package_id,
                    dec.investigation_id,
                    dec.decision.value,
                    dec.resulting_state,
                    dec.reviewer,
                    dec.comment,
                    dec.created_at.isoformat(),
                ),
            )
            conn.execute(
                "UPDATE approval_packages SET status = ? WHERE id = ?",
                (dec.resulting_state, dec.package_id),
            )

    def list_approval_decisions(self, package_id: str) -> list["ApprovalDecisionRecord"]:
        from app.models.common import ApprovalDecision
        from app.models.remediation import ApprovalDecisionRecord

        with self.db.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM approval_decisions WHERE package_id = ? ORDER BY created_at ASC",
                (package_id,),
            ).fetchall()
        return [
            ApprovalDecisionRecord(
                id=r["id"],
                package_id=r["package_id"],
                investigation_id=r["investigation_id"],
                decision=ApprovalDecision(r["decision"]),
                resulting_state=r["resulting_state"],
                reviewer=r["reviewer"],
                comment=r["comment"],
                created_at=r["created_at"],
            )
            for r in rows
        ]
