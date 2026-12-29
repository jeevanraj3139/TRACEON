from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from crewai import Crew, LLM, Process
from crewai.flow.flow import Flow, listen, or_, router, start

from app.agent.report import build_timeline, compute_blast_radius, load_dependency_graph
from app.agent.triage import compute_severity
from app.agent.verifier import compute_confidence, verify_causal_chain, verify_claims_deterministically
from app.llm.client import _extract_json_block
from app.agents import (
    DIAGNOSE_AGENT_NAME,
    INVESTIGATE_AGENT_NAME,
    OBSERVE_DETECT_AGENT_NAME,
    create_diagnose_agent,
    create_investigate_agent,
    create_observe_detect_agent,
)
from app.contracts import (
    DiagnoseOutput,
    DiagnosticStatus,
    InvestigateHypothesisStatus,
    InvestigateOutput,
    InvestigationRequest,
    ObserveDetectOutput,
)
from app.flows.flow_state import IncidentFlowState
from app.flows.routing import route_after_diagnose, route_after_observe_detect
from app.models import (
    AgentExecution,
    Claim,
    DiagnosticReport,
    FailureClass,
    Hypothesis,
    HypothesisStatus,
    HypothesisStatusChange,
    Incident,
    Investigation,
    InvestigationState,
    MissingEvidenceItem,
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
    isolate_untrusted_data,
)
from app.storage import Repository
from app.tasks import create_diagnose_task, create_investigate_task, create_observe_detect_task
from app.tools.crewai_tools import (
    DIAGNOSE_CHALLENGE_TOOL_NAMES,
    INVESTIGATE_TOOL_NAMES,
    OBSERVE_DETECT_TOOL_NAMES,
    SharedToolRuntime,
    build_crewai_tools,
)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _map_hyp_status(st: InvestigateHypothesisStatus) -> HypothesisStatus:
    mapping = {
        InvestigateHypothesisStatus.PROPOSED: HypothesisStatus.PROPOSED,
        InvestigateHypothesisStatus.INVESTIGATING: HypothesisStatus.TESTING,
        InvestigateHypothesisStatus.SUPPORTED: HypothesisStatus.SUPPORTED,
        InvestigateHypothesisStatus.REJECTED: HypothesisStatus.REJECTED,
        InvestigateHypothesisStatus.UNRESOLVED: HypothesisStatus.UNRESOLVED,
    }
    return mapping.get(st, HypothesisStatus.PROPOSED)


def _safe_failure_class(val: str) -> FailureClass:
    try:
        return FailureClass(val)
    except ValueError:
        return FailureClass.UNKNOWN


class IncidentInvestigationFlow(Flow[IncidentFlowState]):
    """CrewAI Flow orchestrating OBSERVE & DETECT -> INVESTIGATE <-> DIAGNOSE -> REPORT."""

    def __init__(
        self,
        incident: Incident,
        investigation: Investigation,
        llm: LLM,
        repo: Repository,
        bundles_root: Path,
        tracker: BudgetTracker,
        event_callback: Callable | None = None,
        crew_executor: Callable[[Any, Any], Any] | None = None,
    ) -> None:
        super().__init__()
        self.incident = incident
        self.investigation = investigation
        self.llm = llm
        self.repo = repo
        from app.config import resolve_bundle_dir

        self.bundle_dir = resolve_bundle_dir(bundles_root, incident.bundle_id)
        self.tracker = tracker
        self.runtime = SharedToolRuntime(
            investigation=investigation,
            bundle_dir=self.bundle_dir,
            repo=repo,
            tracker=tracker,
            event_callback=event_callback,
        )
        # Optional injectable executor for deterministic unit tests without external LLM
        self._crew_executor = crew_executor

    def _run_crew(self, agent: Any, task: Any, response_model: Any = None, stage: str | None = None) -> Any:
        if self._crew_executor is not None:
            return self._crew_executor(agent, task)
        crew = Crew(agents=[agent], tasks=[task], process=Process.sequential, verbose=False)
        result = crew.kickoff()
        # Extract token usage if available from CrewAI usage_metrics
        tokens = 0
        if getattr(result, "token_usage", None):
            tu = result.token_usage
            tokens = int(getattr(tu, "total_tokens", 0) or (tu.get("total_tokens", 0) if isinstance(tu, dict) else 0))
        self.tracker.record_llm_call(tokens, stage=stage)
        self.investigation.budget_usage = self.tracker.usage.model_copy()
        self.repo.update_investigation(self.investigation)
        if getattr(result, "pydantic", None) is not None:
            return result.pydantic
        if response_model is not None:
            raw_json = _extract_json_block(str(result.raw))
            return response_model.model_validate_json(raw_json)
        return result.raw

    def _run_diagnose_with_recovery(self, agent: Any) -> tuple[DiagnoseOutput, int, int]:
        """Run DIAGNOSE with bounded progressive compaction retry on context-overflow or rate-limit errors.

        Returns (DiagnoseOutput, retry_count, dropped_duplicates).
        """
        assert self.state.detection is not None and self.state.investigation is not None
        max_retries = 2
        retry_count = 0
        last_exc: Exception | None = None

        for attempt in range(max_retries + 1):
            compaction_level = min(2, attempt)
            packet = build_diagnose_packet(
                detection=self.state.detection,
                investigation=self.state.investigation,
                evidence_map=self.runtime.all_evidence,
                max_total_chars=12000 if compaction_level == 0 else (7500 if compaction_level == 1 else 4500),
                compaction_level=compaction_level,
            )
            task = create_diagnose_task(
                agent=agent,
                detection=self.state.detection,
                investigation=self.state.investigation,
                all_evidence_summary="",
                cycle=self.state.cycle,
                max_retry_cycles=self.state.max_retry_cycles,
                compact_packet=packet.text,
                compaction_level=compaction_level,
            )
            try:
                diag: DiagnoseOutput = self._run_crew(agent, task, DiagnoseOutput, stage=DIAGNOSE_AGENT_NAME)
                return diag, retry_count, packet.dropped_duplicate_count
            except Exception as exc:
                last_exc = exc
                info = classify_llm_error(exc)
                if not info.retryable or attempt >= max_retries:
                    raise
                retry_count += 1
                self.runtime.emit(
                    "LLM_RETRY",
                    f"[DIAGNOSE] Retry {retry_count}/{max_retries} ({info.kind.value}): compacting diagnostic packet to level {min(2, attempt + 1)}",
                    {
                        "agent_name": DIAGNOSE_AGENT_NAME,
                        "retry": retry_count,
                        "max_retries": max_retries,
                        "error_kind": info.kind.value,
                        "compaction_level": min(2, attempt + 1),
                    },
                )
                if info.kind == LLMErrorKind.RATE_LIMIT:
                    wait_s = info.retry_after_seconds if info.retry_after_seconds is not None else min(4.0, 1.0 * (2 ** attempt))
                    time.sleep(wait_s)
                elif info.kind == LLMErrorKind.TRANSIENT:
                    time.sleep(min(2.0, 0.5 * (2 ** attempt)))

        assert last_exc is not None
        raise last_exc

    def _record_agent_start(self, agent_name: str, cycle: int, current_task: str) -> AgentExecution:
        rec = AgentExecution(
            id=f"AG-{self.investigation.id}-{agent_name.replace(' ', '_').replace('&', 'AND')}-C{cycle}",
            investigation_id=self.investigation.id,
            agent_name=agent_name,
            cycle=cycle,
            status="RUNNING",
            current_task=current_task,
            started_at=_utc_now(),
        )
        self.repo.upsert_agent_execution(rec)
        self.runtime.emit(
            "AGENT_STATUS",
            f"[{agent_name}] Started (cycle {cycle}): {current_task}",
            {"agent_name": agent_name, "status": "RUNNING", "cycle": cycle, "current_task": current_task},
        )
        return rec

    def _record_agent_done(self, rec: AgentExecution, summary: str, output_json: dict[str, Any]) -> None:
        rec.status = "COMPLETED"
        rec.tools_called = list(self.runtime.tools_called_by_agent.get(rec.agent_name, []))
        rec.evidence_discovered = list(dict.fromkeys(self.runtime.evidence_by_agent.get(rec.agent_name, [])))
        rec.output_summary = summary
        rec.output_json = output_json
        rec.completed_at = _utc_now()
        self.repo.upsert_agent_execution(rec)
        self.runtime.emit(
            "AGENT_STATUS",
            f"[{rec.agent_name}] Completed: {summary}",
            {
                "agent_name": rec.agent_name,
                "status": "COMPLETED",
                "cycle": rec.cycle,
                "tools_called": rec.tools_called,
                "evidence_discovered": rec.evidence_discovered,
            },
        )

    def _record_agent_failed(self, rec: AgentExecution, err: str) -> None:
        rec.status = "FAILED"
        rec.error_message = err
        rec.tools_called = list(self.runtime.tools_called_by_agent.get(rec.agent_name, []))
        rec.evidence_discovered = list(dict.fromkeys(self.runtime.evidence_by_agent.get(rec.agent_name, [])))
        rec.completed_at = _utc_now()
        self.repo.upsert_agent_execution(rec)
        self.runtime.emit(
            "AGENT_STATUS",
            f"[{rec.agent_name}] Failed: {err}",
            {"agent_name": rec.agent_name, "status": "FAILED", "error": err},
        )

    def _evidence_summary_blocks(self, max_chars: int = 6000, per_item_chars: int = 380) -> str:
        text, _, _ = compact_evidence_packet(
            evidence_map=self.runtime.all_evidence,
            max_chars=max_chars,
            per_item_chars=per_item_chars,
        )
        return text

    @start()
    def run_observe_and_detect(self) -> IncidentFlowState:
        self.state.investigation_id = self.investigation.id
        self.state.incident_id = self.incident.id
        self.state.bundle_id = self.incident.bundle_id

        self.investigation.state = InvestigationState.TRIAGE
        self.investigation.updated_at = _utc_now()
        self.repo.update_investigation(self.investigation)
        self.runtime.emit("STATE_CHANGE", "Entered OBSERVE & DETECT stage", {"state": "TRIAGE", "agent_name": OBSERVE_DETECT_AGENT_NAME})

        rec = self._record_agent_start(
            OBSERVE_DETECT_AGENT_NAME, 1, "Validate signal, inspect alerts/metrics/runs, classify incident & severity."
        )
        try:
            self.tracker.check_or_raise(stage=OBSERVE_DETECT_AGENT_NAME)
            tools = build_crewai_tools(OBSERVE_DETECT_TOOL_NAMES, self.runtime, OBSERVE_DETECT_AGENT_NAME)
            agent = create_observe_detect_agent(self.llm, tools)
            task = create_observe_detect_task(agent, self.incident)
            detection: ObserveDetectOutput = self._run_crew(agent, task, ObserveDetectOutput, stage=OBSERVE_DETECT_AGENT_NAME)

            # Filter cited evidence IDs to those actually recorded
            detection.evidence_ids = [eid for eid in detection.evidence_ids if eid in self.runtime.all_evidence]
            self.state.detection = detection

            self.investigation.classification = detection.classification
            self.investigation.severity = detection.severity
            self.investigation.failure_domain = detection.failure_domain
            self.investigation.first_affected_component = detection.first_affected_component
            self.repo.update_investigation(self.investigation)

            self._record_agent_done(
                rec,
                f"{detection.classification.value} | {detection.severity.value} | domain={detection.failure_domain.value} | first={detection.first_affected_component}",
                detection.model_dump(mode="json"),
            )
        except Exception as exc:
            self._record_agent_failed(rec, str(exc))
            self.state.error_message = str(exc)
            raise
        return self.state

    @router(run_observe_and_detect)
    def route_detection(self) -> str:
        route = route_after_observe_detect(self.state, self.runtime.all_evidence)
        self.runtime.emit(
            "STATE_CHANGE",
            f"Routing after OBSERVE & DETECT -> {route}",
            {"route": route},
        )
        return route

    @listen("false_alarm_report")
    def build_false_alarm_report(self) -> DiagnosticReport:
        self.investigation.state = InvestigationState.REPORT
        self.repo.update_investigation(self.investigation)
        det = self.state.detection
        ev_ids = det.evidence_ids if det else list(self.runtime.all_evidence.keys())
        claims = verify_claims_deterministically(
            [
                Claim(
                    id="CLM-1",
                    statement=f"False alarm confirmed: {det.uncertainty or '; '.join(det.initial_observations) if det else 'Normal operational variance.'}",
                    evidence_ids=ev_ids,
                )
            ],
            self.runtime.all_evidence,
        )
        _, rules = compute_severity(TriageClassification.FALSE_ALARM, 0, False, False, False, 0.0)
        conf = compute_confidence(claims, [], self.runtime.all_evidence, [], 0, self.tracker.usage.exhausted)
        report = DiagnosticReport(
            investigation_id=self.investigation.id,
            incident_id=self.incident.id,
            classification=TriageClassification.FALSE_ALARM,
            severity=Severity.NONE,
            severity_rules_fired=rules,
            first_affected_component=det.first_affected_component if det else "unknown",
            verdict=Verdict.FALSE_ALARM,
            root_causes=claims,
            symptom_vs_actual_cause="Alert triggered by normal variance / expected load with no underlying fault.",
            supporting_evidence=ev_ids,
            timeline=build_timeline(list(self.runtime.all_evidence.values())),
            confidence=conf,
            suggested_next_checks=["Adjust static alert threshold if expected seasonal volume continues."],
            simulated=True,
        )
        self.repo.save_report(report)
        self.investigation.verdict = Verdict.FALSE_ALARM
        self.investigation.state = InvestigationState.AWAITING_HUMAN_REVIEW
        self.investigation.updated_at = _utc_now()
        self.repo.update_investigation(self.investigation)
        self.runtime.emit("COMPLETED", "False alarm report generated; awaiting human review.", {"verdict": "FALSE_ALARM"})
        return report

    @listen(or_("investigate", "request_more_investigation"))
    def run_investigate(self) -> IncidentFlowState:
        assert self.state.detection is not None
        self.investigation.state = InvestigationState.PLAN
        self.investigation.updated_at = _utc_now()
        self.repo.update_investigation(self.investigation)
        self.runtime.emit(
            "STATE_CHANGE",
            f"Entered INVESTIGATE stage (cycle {self.state.cycle})",
            {"state": "PLAN", "agent_name": INVESTIGATE_AGENT_NAME, "cycle": self.state.cycle},
        )

        task_desc = (
            f"Follow-up investigation cycle {self.state.cycle}"
            if self.state.investigation_request
            else "Generate competing hypotheses and dynamically collect evidence."
        )
        rec = self._record_agent_start(INVESTIGATE_AGENT_NAME, self.state.cycle, task_desc)
        try:
            self.tracker.check_or_raise(stage=INVESTIGATE_AGENT_NAME)
            tools = build_crewai_tools(INVESTIGATE_TOOL_NAMES, self.runtime, INVESTIGATE_AGENT_NAME)
            agent = create_investigate_agent(self.llm, tools)
            task = create_investigate_task(
                agent=agent,
                investigation_id=self.investigation.id,
                detection=self.state.detection,
                prior_evidence_summary=self._evidence_summary_blocks(max_chars=5500, per_item_chars=360),
                investigation_request=self.state.investigation_request,
            )
            inv_out: InvestigateOutput = self._run_crew(agent, task, InvestigateOutput, stage=INVESTIGATE_AGENT_NAME)
            self.state.investigation = inv_out

            # Persist hypotheses cleanly without overwriting previous evidence
            import re as _re

            def _extract_ev_id(raw: str) -> str:
                m = _re.match(r"^\s*(EV-[A-Za-z0-9-]+)", str(raw))
                return m.group(1) if m else str(raw).strip()

            existing_hyps = {h.id: h for h in self.repo.list_hypotheses(self.investigation.id)}
            for h_draft in inv_out.hypotheses:
                mapped_status = _map_hyp_status(h_draft.status)
                supp = list(dict.fromkeys(
                    eid for raw in h_draft.supporting_evidence
                    if (eid := _extract_ev_id(raw)) in self.runtime.all_evidence
                ))
                contr = list(dict.fromkeys(
                    eid for raw in h_draft.contradicting_evidence
                    if (eid := _extract_ev_id(raw)) in self.runtime.all_evidence
                ))
                prev = existing_hyps.get(h_draft.hypothesis_id)
                history = list(prev.status_history) if prev else []
                if not prev or prev.status != mapped_status:
                    history.append(
                        HypothesisStatusChange(
                            from_status=prev.status if prev else None,
                            to_status=mapped_status,
                            reason=f"Updated by INVESTIGATE (cycle {self.state.cycle}).",
                        )
                    )
                hyp = Hypothesis(
                    id=h_draft.hypothesis_id,
                    investigation_id=self.investigation.id,
                    statement=h_draft.description,
                    failure_class=_safe_failure_class(h_draft.failure_domain),
                    component=h_draft.component,
                    supporting_evidence_ids=supp,
                    contradicting_evidence_ids=contr,
                    status=mapped_status,
                    score=h_draft.confidence_score,
                    status_history=history,
                )
                self.repo.upsert_hypothesis(hyp)
                self.runtime.emit(
                    "HYPOTHESIS_UPDATE",
                    f"[{INVESTIGATE_AGENT_NAME}] {hyp.id} -> {hyp.status.value} ({hyp.score:.2f})",
                    {"hypothesis_id": hyp.id, "status": hyp.status.value, "score": hyp.score},
                )

            self._record_agent_done(
                rec,
                f"Evaluated {len(inv_out.hypotheses)} hypotheses across {len(self.runtime.all_evidence)} evidence items.",
                inv_out.model_dump(mode="json"),
            )
        except BudgetExhaustedError as exc:
            self._record_agent_failed(rec, str(exc))
            self.runtime.emit("BUDGET_EXHAUSTED", str(exc), self.tracker.usage.model_dump())
        except Exception as exc:
            self._record_agent_failed(rec, str(exc))
            self.state.error_message = str(exc)
            raise
        return self.state

    @listen(run_investigate)
    def run_diagnose(self) -> IncidentFlowState:
        assert self.state.detection is not None
        self.investigation.state = InvestigationState.VERIFY
        self.investigation.updated_at = _utc_now()
        self.repo.update_investigation(self.investigation)
        self.runtime.emit(
            "STATE_CHANGE",
            f"Entered DIAGNOSE stage (cycle {self.state.cycle})",
            {"state": "VERIFY", "agent_name": DIAGNOSE_AGENT_NAME, "cycle": self.state.cycle},
        )

        rec = self._record_agent_start(
            DIAGNOSE_AGENT_NAME, self.state.cycle, "Challenge leading hypothesis, verify evidence & causal chain."
        )
        try:
            if self.state.investigation is None or self.tracker.usage.exhausted:
                self.state.diagnosis = DiagnoseOutput(
                    incident_id=self.incident.id,
                    diagnostic_status=DiagnosticStatus.INCONCLUSIVE,
                    root_cause="Investigation budget exhausted before diagnosis could be verified.",
                    failure_domain=self.state.detection.failure_domain,
                    severity=self.state.detection.severity,
                    first_affected_component=self.state.detection.first_affected_component,
                    missing_evidence=["Additional investigation budget or telemetry required."],
                    diagnostic_summary="Budget exhausted; returning INCONCLUSIVE report.",
                    needs_more_investigation=False,
                )
                self._record_agent_done(rec, "Budget exhausted -> INCONCLUSIVE", self.state.diagnosis.model_dump(mode="json"))
                return self.state

            self.tracker.check_or_raise(stage=DIAGNOSE_AGENT_NAME)
            tools = build_crewai_tools(DIAGNOSE_CHALLENGE_TOOL_NAMES, self.runtime, DIAGNOSE_AGENT_NAME)
            agent = create_diagnose_agent(self.llm, tools)
            diag, retry_count, dropped_dups = self._run_diagnose_with_recovery(agent)

            # Deterministic Python verification overrides any LLM self-assessment
            dep_graph, _ = load_dependency_graph(self.bundle_dir)
            claim = Claim(
                id="CLM-1",
                statement=diag.root_cause,
                evidence_ids=diag.root_cause_evidence_ids or diag.supporting_evidence,
            )
            verified_claims = verify_claims_deterministically([claim], self.runtime.all_evidence)
            verified_links = verify_causal_chain(diag.causal_chain, self.runtime.all_evidence, dep_graph)
            hyps = self.repo.list_hypotheses(self.investigation.id)
            conf = compute_confidence(
                claims=verified_claims,
                hypotheses=hyps,
                evidence_map=self.runtime.all_evidence,
                causal_links=verified_links,
                missing_evidence_count=len(diag.missing_evidence),
                budget_exhausted=self.tracker.usage.exhausted,
            )

            diag.causal_chain = verified_links
            diag.confidence_breakdown = conf
            diag.confidence_score = conf.score
            diag.supporting_evidence = [eid for eid in diag.supporting_evidence if eid in self.runtime.all_evidence]
            diag.contradicting_evidence = [eid for eid in diag.contradicting_evidence if eid in self.runtime.all_evidence]

            if not verified_claims[0].verified and diag.diagnostic_status in (DiagnosticStatus.CONFIRMED, DiagnosticStatus.PROBABLE):
                diag.diagnostic_status = DiagnosticStatus.INCONCLUSIVE
                diag.missing_evidence.append("Root-cause claim failed deterministic evidence verification.")

            if diag.needs_more_investigation and self.state.cycle <= self.state.max_retry_cycles:
                req = diag.investigation_request or InvestigationRequest(
                    investigation_id=self.investigation.id,
                    cycle_number=self.state.cycle,
                    missing_evidence=diag.missing_evidence or ["Additional corroborating evidence needed."],
                    specific_questions=["Resolve contradictions or missing evidence identified by DIAGNOSE."],
                )
                req.cycle_number = self.state.cycle
                self.state.investigation_request = req
            else:
                diag.needs_more_investigation = False
                self.state.investigation_request = None

            self.state.diagnosis = diag
            diag_tokens = self.tracker.usage.stage_tokens.get(DIAGNOSE_AGENT_NAME, 0)
            self._record_agent_done(
                rec,
                f"Status={diag.diagnostic_status.value} | conf={conf.score:.2f} | needs_more={diag.needs_more_investigation} | retries={retry_count} | dedup={dropped_dups} | diag_tokens={diag_tokens}",
                diag.model_dump(mode="json"),
            )
        except BudgetExhaustedError as exc:
            self._record_agent_failed(rec, str(exc))
            self.runtime.emit("BUDGET_EXHAUSTED", str(exc), self.tracker.usage.model_dump())
        except Exception as exc:
            self._record_agent_failed(rec, str(exc))
            self.state.error_message = str(exc)
            raise
        return self.state

    @router(run_diagnose)
    def route_diagnosis(self) -> str:
        route = route_after_diagnose(self.state, self.tracker.usage.exhausted)
        if route == "request_more_investigation":
            self.state.cycle += 1
            self.runtime.emit(
                "AGENT_HANDOFF",
                f"[DIAGNOSE -> INVESTIGATE] Requesting follow-up investigation (cycle {self.state.cycle})",
                {"from": DIAGNOSE_AGENT_NAME, "to": INVESTIGATE_AGENT_NAME, "cycle": self.state.cycle},
            )
        return route

    @listen("final_report")
    def build_final_report(self) -> DiagnosticReport:
        self.investigation.state = InvestigationState.REPORT
        self.repo.update_investigation(self.investigation)
        det = self.state.detection
        diag = self.state.diagnosis
        dep_graph, _ = load_dependency_graph(self.bundle_dir)

        verdict_map = {
            DiagnosticStatus.CONFIRMED: Verdict.CONFIRMED,
            DiagnosticStatus.PROBABLE: Verdict.PROBABLE,
            DiagnosticStatus.INCONCLUSIVE: Verdict.UNCONFIRMED,
            DiagnosticStatus.FALSE_ALARM: Verdict.FALSE_ALARM,
        }
        verdict = verdict_map.get(diag.diagnostic_status, Verdict.UNCONFIRMED) if diag else Verdict.UNCONFIRMED

        claim = Claim(
            id="CLM-1",
            statement=diag.root_cause if diag else "Inconclusive investigation.",
            evidence_ids=(diag.root_cause_evidence_ids or diag.supporting_evidence) if diag else [],
        )
        verified_claims = verify_claims_deterministically([claim], self.runtime.all_evidence)
        if verdict in (Verdict.CONFIRMED, Verdict.PROBABLE) and not verified_claims[0].verified:
            verdict = Verdict.UNCONFIRMED

        first_comp = (diag.first_affected_component if diag else None) or (det.first_affected_component if det else "unknown")
        downstream_cnt = len(list(dep_graph.successors(first_comp))) if first_comp in dep_graph else 0
        _, rules = compute_severity(
            det.classification if det else TriageClassification.UNCERTAIN,
            downstream_cnt,
            True,
            False,
            True,
            25.0,
        )

        root_comps = [l.source_component for l in diag.causal_chain] if diag and diag.causal_chain else [first_comp]
        blast = compute_blast_radius(dep_graph, root_comps) if verdict != Verdict.FALSE_ALARM else []

        report = DiagnosticReport(
            investigation_id=self.investigation.id,
            incident_id=self.incident.id,
            classification=det.classification if det else TriageClassification.UNCERTAIN,
            severity=det.severity if det else Severity.SEV3,
            severity_rules_fired=rules,
            first_affected_component=first_comp,
            verdict=verdict,
            root_causes=verified_claims,
            symptom_vs_actual_cause=diag.diagnostic_summary if diag else "Insufficient evidence.",
            causal_chain=diag.causal_chain if diag else [],
            timeline=build_timeline(list(self.runtime.all_evidence.values())),
            blast_radius=blast,
            supporting_evidence=diag.supporting_evidence if diag else [],
            contradicting_evidence=diag.contradicting_evidence if diag else [],
            rejected_hypotheses=diag.rejected_hypotheses if diag else [],
            unresolved_hypotheses=diag.unresolved_hypotheses if diag else [],
            missing_evidence=[
                MissingEvidenceItem(description=m, how_to_obtain="Collect missing telemetry manually.")
                for m in (diag.missing_evidence if diag else [])
            ],
            confidence=diag.confidence_breakdown if diag else compute_confidence(verified_claims, [], self.runtime.all_evidence, [], 1, True),
            suggested_next_checks=["Review verified evidence and causal chain before taking manual remediation action."],
            simulated=True,
        )
        self.repo.save_report(report)
        self.investigation.verdict = verdict
        self.investigation.state = InvestigationState.AWAITING_HUMAN_REVIEW
        self.investigation.budget_usage = self.tracker.usage.model_copy()
        self.investigation.updated_at = _utc_now()
        self.repo.update_investigation(self.investigation)
        self.runtime.emit(
            "COMPLETED",
            f"Diagnostic report ready (verdict={verdict.value}); awaiting human review.",
            {"verdict": verdict.value, "state": "AWAITING_HUMAN_REVIEW"},
        )
        return report
