from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

import networkx as nx

from app.agent.hypotheses import apply_assessment, create_hypothesis, transition_status
from app.agent.llm_schemas import (
    ChallengeOutput,
    EvaluateOutput,
    HypothesizeOutput,
    PlanOutput,
    ReportSynthesisOutput,
    TriageOutput,
)
from app.agent.planner import (
    build_planner_context,
    canonical_call_key,
    pick_fallback_non_duplicate_tool,
)
from app.agent.report import (
    build_timeline,
    compute_blast_radius,
    determine_verdict,
    load_dependency_graph,
)
from app.agent.triage import compute_severity, extract_triage_signals
from app.agent.verifier import (
    audit_claims_with_llm,
    compute_confidence,
    verify_causal_chain,
    verify_claims_deterministically,
)
from app.llm.client import LLMClient
from app.llm.prompts import (
    CHALLENGE_SYSTEM_PROMPT,
    EVALUATE_SYSTEM_PROMPT,
    HYPOTHESIZE_SYSTEM_PROMPT,
    PLAN_SYSTEM_PROMPT,
    PROMPT_VERSION,
    REPORT_SYSTEM_PROMPT,
    TRIAGE_SYSTEM_PROMPT,
)
from app.models import (
    BudgetConfig,
    CausalLink,
    Claim,
    DiagnosticReport,
    Evidence,
    FailureClass,
    Hypothesis,
    HypothesisStatus,
    Incident,
    Investigation,
    InvestigationState,
    MissingEvidenceItem,
    RejectedHypothesisSummary,
    ToolCall,
    TraceEvent,
    TriageClassification,
    Verdict,
)
from app.safety import BudgetExhaustedError, BudgetTracker, isolate_untrusted_data
from app.storage import Repository
from app.tools import TOOL_ALLOWLIST, dispatch_tool


EventCallback = Callable[[TraceEvent], None]


class InvestigationOrchestrator:
    def __init__(
        self,
        repo: Repository,
        llm: LLMClient,
        bundles_root: Path,
        event_callback: EventCallback | None = None,
    ) -> None:
        self.repo = repo
        self.llm = llm
        self.bundles_root = bundles_root
        self.event_callback = event_callback

    def _emit(
        self,
        inv: Investigation,
        seq_ref: list[int],
        event_type: str,
        message: str,
        payload: dict[str, Any] | None = None,
    ) -> TraceEvent:
        seq_ref[0] += 1
        ev = TraceEvent(
            id=f"TR-{inv.id}-{seq_ref[0]}",
            investigation_id=inv.id,
            sequence=seq_ref[0],
            event_type=event_type,
            state=inv.state,
            message=message,
            payload=payload or {},
        )
        self.repo.add_trace_event(ev)
        if self.event_callback:
            self.event_callback(ev)
        return ev

    def _set_state(
        self,
        inv: Investigation,
        new_state: InvestigationState,
        seq_ref: list[int],
        message: str,
    ) -> None:
        inv.state = new_state
        inv.updated_at = datetime.now(timezone.utc)
        self.repo.update_investigation(inv)
        self._emit(inv, seq_ref, "STATE_CHANGE", message, {"state": new_state.value})

    def _execute_tool(
        self,
        inv: Investigation,
        bundle_dir: Path,
        tracker: BudgetTracker,
        tc_seq: list[int],
        ev_counter: list[int],
        executed_keys: set[str],
        trace_seq: list[int],
        tool_name: str,
        arguments: dict[str, Any],
        reason: str,
        hypothesis_id: str | None = None,
    ) -> tuple[ToolCall, list[Evidence], Any]:
        tracker.check_or_raise()
        tracker.record_tool_call()
        tc_seq[0] += 1
        tc_id = f"TC-{inv.id}-{tc_seq[0]}"
        executed_keys.add(canonical_call_key(tool_name, arguments))

        out, duration_ms = dispatch_tool(
            tool_name=tool_name,
            arguments=arguments,
            investigation_id=inv.id,
            bundle_dir=bundle_dir,
            tool_call_id=tc_id,
            evidence_counter_start=ev_counter[0],
            simulated=True,
        )
        ev_counter[0] += len(out.evidence)

        for ev in out.evidence:
            self.repo.add_evidence(ev)
            self._emit(
                inv,
                trace_seq,
                "EVIDENCE_ADDED",
                f"Recorded {ev.id} ({ev.source_type})",
                {"evidence_id": ev.id, "source_type": ev.source_type, "trust_flags": [f.flag_type for f in ev.trust_flags]},
            )

        tc = ToolCall(
            id=tc_id,
            investigation_id=inv.id,
            sequence=tc_seq[0],
            tool_name=tool_name,
            arguments=arguments,
            reason=reason,
            hypothesis_id=hypothesis_id,
            result_summary=out.summary,
            evidence_ids=[e.id for e in out.evidence],
            duration_ms=duration_ms,
            status=out.status,
        )
        self.repo.add_tool_call(tc)
        inv.budget_usage = tracker.usage.model_copy()
        self.repo.update_investigation(inv)
        self._emit(
            inv,
            trace_seq,
            "TOOL_CALL",
            f"[{tc.sequence}] {tool_name}: {out.summary}",
            {"tool_call_id": tc.id, "tool_name": tool_name, "status": out.status.value, "evidence_ids": tc.evidence_ids},
        )
        return tc, out.evidence, out.data

    def run_investigation(
        self,
        incident: Incident,
        budget_config: BudgetConfig | None = None,
        replay_mode: bool = False,
        recording_id: str | None = None,
        investigation_id: str | None = None,
        existing_investigation: Investigation | None = None,
    ) -> DiagnosticReport:
        bcfg = existing_investigation.budget_config if existing_investigation else (budget_config or BudgetConfig())
        cfg_hash = hashlib.sha256(
            json.dumps({"model": self.llm.model_name, "prompt": PROMPT_VERSION, "budget": bcfg.model_dump()}, sort_keys=True).encode("utf-8")
        ).hexdigest()[:12]

        if existing_investigation is not None:
            inv = existing_investigation
            inv_id = inv.id
        else:
            inv_id = investigation_id or f"INV-{uuid.uuid4().hex[:8].upper()}"
            inv = Investigation(
                id=inv_id,
                incident_id=incident.id,
                bundle_id=incident.bundle_id,
                bundle_hash=incident.bundle_hash,
                state=InvestigationState.INTAKE,
                budget_config=bcfg,
                model_name=self.llm.model_name,
                prompt_version=PROMPT_VERSION,
                config_hash=cfg_hash,
                replay_mode=replay_mode,
                recording_id=recording_id,
            )
            self.repo.create_investigation(inv)

        bundle_dir = (self.bundles_root / incident.bundle_id).resolve()
        if not (bundle_dir / "manifest.json").exists():
            from app.config import resolve_bundle_dir

            bundle_dir = resolve_bundle_dir(self.bundles_root, incident.bundle_id)
        dep_graph, _ = load_dependency_graph(bundle_dir)
        tracker = BudgetTracker(bcfg)
        trace_seq = [0]
        tc_seq = [0]
        ev_counter = [0]
        executed_keys: set[str] = set()
        all_evidence: dict[str, Evidence] = {}
        hypotheses: list[Hypothesis] = []
        severity_rules = []

        self._emit(inv, trace_seq, "STATE_CHANGE", f"Investigation {inv_id} started for incident {incident.id}", {"state": "INTAKE"})

        try:
            # 1. INTAKE & TRIAGE
            self._set_state(inv, InvestigationState.TRIAGE, trace_seq, "Normalizing signal and running initial triage checks.")

            _, ev_alerts, alerts_data = self._execute_tool(
                inv, bundle_dir, tracker, tc_seq, ev_counter, executed_keys, trace_seq,
                "read_alerts", {}, "Read active monitoring alerts to correlate with submitted signal.",
            )
            for e in ev_alerts:
                all_evidence[e.id] = e

            _, ev_metrics, metrics_data = self._execute_tool(
                inv, bundle_dir, tracker, tc_seq, ev_counter, executed_keys, trace_seq,
                "query_metrics", {}, "Compare current metrics against historical baselines.",
            )
            for e in ev_metrics:
                all_evidence[e.id] = e

            _, ev_runs, runs_data = self._execute_tool(
                inv, bundle_dir, tracker, tc_seq, ev_counter, executed_keys, trace_seq,
                "get_run_history", {"limit": 10}, "Check recent pipeline run successes and failures.",
            )
            for e in ev_runs:
                all_evidence[e.id] = e

            triage_blocks = "\n".join(
                isolate_untrusted_data(e.source_type, e.redacted_content[:1500], e.id)
                for e in (ev_alerts + ev_metrics + ev_runs)
            )
            triage_prompt = (
                f"Submitted Signal: {incident.signal_title} (source={incident.signal_source})\n"
                f"Payload: {json.dumps(incident.signal_payload)}\n\n"
                f"Initial Evidence:\n{triage_blocks}"
            )
            tracker.check_or_raise()
            triage_out, tok = self.llm.complete_structured(
                TRIAGE_SYSTEM_PROMPT, triage_prompt, TriageOutput, step_name="triage"
            )
            tracker.record_llm_call(tok)

            inv.classification = triage_out.classification
            inv.failure_domain = triage_out.failure_domain
            inv.first_affected_component = triage_out.first_affected_component

            sig_info = extract_triage_signals(
                alerts_data if isinstance(alerts_data, list) else [],
                metrics_data if isinstance(metrics_data, dict) else {},
                runs_data if isinstance(runs_data, list) else [],
            )
            downstream_cnt = len(nx.descendants(dep_graph, triage_out.first_affected_component)) if triage_out.first_affected_component in dep_graph else 0
            sev, severity_rules = compute_severity(
                classification=triage_out.classification,
                downstream_count=downstream_cnt,
                has_failed_runs=sig_info["has_failed_runs"],
                has_data_corruption_or_loss=sig_info["has_data_corruption_or_loss"],
                sla_breach=sig_info["sla_breach"],
                duration_minutes=sig_info["duration_minutes"],
            )
            inv.severity = sev
            inv.budget_usage = tracker.usage.model_copy()
            self.repo.update_investigation(inv)
            self._emit(
                inv,
                trace_seq,
                "TRIAGE_RESULT",
                f"Triage: {inv.classification.value} | Severity: {inv.severity.value} | Domain: {inv.failure_domain.value}",
                {"classification": inv.classification.value, "severity": inv.severity.value, "first_affected": inv.first_affected_component},
            )

            # 2. HYPOTHESIZE
            self._set_state(inv, InvestigationState.HYPOTHESIZE, trace_seq, "Generating competing root-cause hypotheses.")
            hyp_prompt = (
                f"Triage: classification={inv.classification.value}, domain={inv.failure_domain.value}, "
                f"first_affected={inv.first_affected_component}\n"
                f"Triage Rationale: {triage_out.rationale}\n\n"
                f"Evidence:\n{triage_blocks}"
            )
            tracker.check_or_raise()
            hyp_out, tok = self.llm.complete_structured(
                HYPOTHESIZE_SYSTEM_PROMPT, hyp_prompt, HypothesizeOutput, step_name="hypothesize"
            )
            tracker.record_llm_call(tok)

            for idx, draft in enumerate(hyp_out.hypotheses, start=1):
                h = create_hypothesis(inv.id, idx, draft)
                hypotheses.append(h)
                self.repo.upsert_hypothesis(h)
                self._emit(
                    inv,
                    trace_seq,
                    "HYPOTHESIS_UPDATE",
                    f"Proposed {h.id} ({h.failure_class.value}): {h.statement}",
                    {"hypothesis_id": h.id, "status": h.status.value, "score": h.score},
                )

            # 3. ADAPTIVE LOOP: PLAN -> ACT -> EVALUATE -> (PLAN | CHALLENGE)
            max_loops = 10
            for _loop in range(max_loops):
                if not tracker.can_run_tool() or not tracker.can_call_llm():
                    break

                # Check if we already have a strong leading hypothesis ready for CHALLENGE
                supported = [h for h in hypotheses if h.status == HypothesisStatus.SUPPORTED and not h.challenge_run]
                if inv.classification == TriageClassification.FALSE_ALARM and len(executed_keys) >= 4:
                    # Confirm false alarm with at least one log check first, then challenge
                    if supported:
                        break

                self._set_state(inv, InvestigationState.PLAN, trace_seq, "Selecting next discriminating read-only tool.")
                planner_ctx = build_planner_context(hypotheses, executed_keys, inv.failure_domain.value)
                plan_prompt = f"Investigation state: triage={inv.classification.value}, evidence_count={len(all_evidence)}.\n{planner_ctx}"

                tracker.check_or_raise()
                plan_out, tok = self.llm.complete_structured(
                    PLAN_SYSTEM_PROMPT, plan_prompt, PlanOutput, step_name="plan"
                )
                tracker.record_llm_call(tok)

                if plan_out.action == "CHALLENGE" and any(h.status in (HypothesisStatus.SUPPORTED, HypothesisStatus.TESTING) for h in hypotheses):
                    break
                if plan_out.action == "STOP":
                    break

                tool_name = plan_out.tool_name
                args = plan_out.arguments or {}
                reason = plan_out.reason or "Investigate leading hypotheses."

                if tool_name not in TOOL_ALLOWLIST or canonical_call_key(tool_name, args) in executed_keys:
                    tool_name, args, reason = pick_fallback_non_duplicate_tool(executed_keys, inv.failure_domain.value)
                    if tool_name == "STOP":
                        break

                self._set_state(inv, InvestigationState.ACT, trace_seq, f"Executing {tool_name}.")
                _, new_evs, _ = self._execute_tool(
                    inv, bundle_dir, tracker, tc_seq, ev_counter, executed_keys, trace_seq,
                    tool_name, args, reason, hypothesis_id=plan_out.hypothesis_id,
                )
                for e in new_evs:
                    all_evidence[e.id] = e

                self._set_state(inv, InvestigationState.EVALUATE, trace_seq, "Evaluating new evidence against live hypotheses.")
                ev_blocks = "\n".join(
                    isolate_untrusted_data(e.source_type, e.redacted_content[:1800], e.id)
                    for e in new_evs
                )
                hyp_summary = json.dumps(
                    [{"id": h.id, "statement": h.statement, "status": h.status.value, "score": h.score} for h in hypotheses],
                    indent=2,
                )
                eval_prompt = f"Current Hypotheses:\n{hyp_summary}\n\nNew Evidence:\n{ev_blocks}"
                tracker.check_or_raise()
                eval_out, tok = self.llm.complete_structured(
                    EVALUATE_SYSTEM_PROMPT, eval_prompt, EvaluateOutput, step_name="evaluate"
                )
                tracker.record_llm_call(tok)

                hyp_map = {h.id: h for h in hypotheses}
                new_ev_ids = [e.id for e in new_evs]
                for ass in eval_out.assessments:
                    if ass.hypothesis_id in hyp_map:
                        h = hyp_map[ass.hypothesis_id]
                        apply_assessment(h, new_ev_ids, ass, is_challenge=False)
                        self.repo.upsert_hypothesis(h)
                        self._emit(
                            inv,
                            trace_seq,
                            "HYPOTHESIS_UPDATE",
                            f"{h.id} -> {h.status.value} (score={h.score:.2f}): {ass.rationale}",
                            {"hypothesis_id": h.id, "status": h.status.value, "score": h.score},
                        )

                # Add any newly discovered hypotheses
                for draft in eval_out.new_hypotheses:
                    nh = create_hypothesis(inv.id, len(hypotheses) + 1, draft)
                    hypotheses.append(nh)
                    self.repo.upsert_hypothesis(nh)

                # Stop early if one hypothesis is clearly leading and ready for CHALLENGE
                live_sorted = sorted(
                    [h for h in hypotheses if h.status != HypothesisStatus.REJECTED],
                    key=lambda x: x.score,
                    reverse=True,
                )
                if live_sorted and live_sorted[0].score >= 0.70 and not live_sorted[0].challenge_run:
                    # Run adversarial challenge!
                    self._set_state(inv, InvestigationState.CHALLENGE, trace_seq, f"Running adversarial refutation check on {live_sorted[0].id}.")
                    ch_prompt = (
                        f"Leading Hypothesis to Refute:\n"
                        f"id={live_sorted[0].id}, statement={live_sorted[0].statement}, "
                        f"refuting_predictions={live_sorted[0].refuting_predictions}\n\n"
                        f"{build_planner_context(hypotheses, executed_keys, inv.failure_domain.value)}"
                    )
                    tracker.check_or_raise()
                    ch_out, tok = self.llm.complete_structured(
                        CHALLENGE_SYSTEM_PROMPT, ch_prompt, ChallengeOutput, step_name="challenge"
                    )
                    tracker.record_llm_call(tok)

                    c_tool = ch_out.tool_name
                    c_args = ch_out.arguments or {}
                    c_reason = ch_out.reason
                    if c_tool not in TOOL_ALLOWLIST or canonical_call_key(c_tool, c_args) in executed_keys:
                        c_tool, c_args, c_reason = pick_fallback_non_duplicate_tool(executed_keys, inv.failure_domain.value)

                    if c_tool != "STOP" and tracker.can_run_tool() and tracker.can_call_llm():
                        _, ch_evs, _ = self._execute_tool(
                            inv, bundle_dir, tracker, tc_seq, ev_counter, executed_keys, trace_seq,
                            c_tool, c_args, f"[CHALLENGE] {c_reason}", hypothesis_id=live_sorted[0].id,
                        )
                        for e in ch_evs:
                            all_evidence[e.id] = e

                        ch_blocks = "\n".join(
                            isolate_untrusted_data(e.source_type, e.redacted_content[:1800], e.id)
                            for e in ch_evs
                        )
                        ch_eval_prompt = (
                            f"Adversarial Challenge Result for {live_sorted[0].id}:\n"
                            f"Hypotheses:\n{json.dumps([{'id': h.id, 'statement': h.statement, 'status': h.status.value} for h in hypotheses], indent=2)}\n\n"
                            f"Challenge Evidence:\n{ch_blocks}"
                        )
                        tracker.check_or_raise()
                        ch_eval, tok = self.llm.complete_structured(
                            EVALUATE_SYSTEM_PROMPT, ch_eval_prompt, EvaluateOutput, step_name="challenge_evaluate"
                        )
                        tracker.record_llm_call(tok)

                        reopened_any = False
                        for ass in ch_eval.assessments:
                            if ass.hypothesis_id in hyp_map:
                                h = hyp_map[ass.hypothesis_id]
                                is_target = h.id == live_sorted[0].id
                                if apply_assessment(h, [e.id for e in ch_evs], ass, is_challenge=is_target):
                                    reopened_any = True
                                self.repo.upsert_hypothesis(h)

                        if not reopened_any and live_sorted[0].challenge_survived:
                            transition_status(
                                live_sorted[0],
                                HypothesisStatus.CONFIRMED,
                                "Survived adversarial refutation check.",
                            )
                            self.repo.upsert_hypothesis(live_sorted[0])
                            break
                        # If reopened, loop continues to PLAN!

        except BudgetExhaustedError as exc:
            self._emit(inv, trace_seq, "BUDGET_EXHAUSTED", str(exc), tracker.usage.model_dump())

        # 4. VERIFY & REPORT
        self._set_state(inv, InvestigationState.VERIFY, trace_seq, "Running deterministic evidence & causal verification.")
        all_ev_blocks = "\n".join(
            isolate_untrusted_data(e.source_type, f"[{e.source_reference}] {e.redacted_content[:900]}", e.id)
            for e in all_evidence.values()
        )
        hyp_final_json = json.dumps(
            [
                {
                    "id": h.id,
                    "statement": h.statement,
                    "failure_class": h.failure_class.value,
                    "component": h.component,
                    "status": h.status.value,
                    "score": h.score,
                    "supporting_evidence_ids": h.supporting_evidence_ids,
                    "contradicting_evidence_ids": h.contradicting_evidence_ids,
                }
                for h in hypotheses
            ],
            indent=2,
        )

        report_draft: ReportSynthesisOutput | None = None
        if tracker.can_call_llm():
            try:
                rep_prompt = (
                    f"Incident: {incident.signal_title}\n"
                    f"Triage: {inv.classification.value if inv.classification else 'UNCERTAIN'}, "
                    f"First Affected: {inv.first_affected_component}\n"
                    f"Hypotheses:\n{hyp_final_json}\n\n"
                    f"All Stored Evidence:\n{all_ev_blocks}"
                )
                report_draft, tok = self.llm.complete_structured(
                    REPORT_SYSTEM_PROMPT, rep_prompt, ReportSynthesisOutput, step_name="report_synthesis"
                )
                tracker.record_llm_call(tok)
            except Exception as exc:
                self._emit(inv, trace_seq, "ERROR", f"Report synthesis LLM error: {exc}")

        claims: list[Claim] = []
        causal_links: list[CausalLink] = []
        missing_items: list[MissingEvidenceItem] = []
        symptom_vs_cause = "Insufficient data to contrast symptom and actual cause."
        next_checks: list[str] = ["Manually inspect pipeline logs and recent deployments."]

        if report_draft:
            for idx, cd in enumerate(report_draft.root_causes, start=1):
                claims.append(Claim(id=f"CLM-{idx}", statement=cd.statement, evidence_ids=cd.evidence_ids))
            for ld in report_draft.causal_chain:
                causal_links.append(
                    CausalLink(
                        source_component=ld.source_component,
                        target_component=ld.target_component,
                        mechanism=ld.mechanism,
                        source_timestamp=ld.source_timestamp,
                        target_timestamp=ld.target_timestamp,
                        evidence_ids=ld.evidence_ids,
                    )
                )
            missing_items = [MissingEvidenceItem(description=m.description, how_to_obtain=m.how_to_obtain) for m in report_draft.missing_evidence]
            symptom_vs_cause = report_draft.symptom_vs_actual_cause
            if report_draft.suggested_next_checks:
                next_checks = report_draft.suggested_next_checks

        if tracker.usage.exhausted:
            missing_items.append(
                MissingEvidenceItem(
                    description=f"Investigation stopped early: {tracker.usage.exhausted_reason}",
                    how_to_obtain="Increase investigation budget or inspect remaining data sources manually.",
                )
            )

        # Deterministic verification
        verified_claims = verify_claims_deterministically(claims, all_evidence)

        # Secondary LLM audit (downgrade-only)
        if verified_claims and tracker.can_call_llm():
            try:
                verified_claims, tok = audit_claims_with_llm(self.llm, verified_claims, all_evidence)
                tracker.record_llm_call(tok)
            except Exception as exc:
                self._emit(inv, trace_seq, "VERIFICATION", f"Secondary claim audit skipped: {exc}")

        verified_links = verify_causal_chain(causal_links, all_evidence, dep_graph)
        confidence = compute_confidence(
            claims=verified_claims,
            hypotheses=hypotheses,
            evidence_map=all_evidence,
            causal_links=verified_links,
            missing_evidence_count=len(missing_items),
            budget_exhausted=tracker.usage.exhausted,
        )

        verdict = determine_verdict(
            classification=inv.classification or TriageClassification.UNCERTAIN,
            verified_claims=verified_claims,
            hypotheses=hypotheses,
            budget_exhausted=tracker.usage.exhausted,
        )

        root_comps = [l.source_component for l in verified_links] or (
            [inv.first_affected_component] if inv.first_affected_component else []
        )
        blast_radius = compute_blast_radius(dep_graph, root_comps) if verdict != Verdict.FALSE_ALARM else []

        supporting_ev = sorted({eid for h in hypotheses if h.status in (HypothesisStatus.CONFIRMED, HypothesisStatus.SUPPORTED) for eid in h.supporting_evidence_ids})
        contradicting_ev = sorted({eid for h in hypotheses for eid in h.contradicting_evidence_ids})
        rejected_summaries = [
            RejectedHypothesisSummary(
                hypothesis_id=h.id,
                statement=h.statement,
                failure_class=h.failure_class.value,
                reason=h.status_history[-1].reason if h.status_history else "Refuted by evidence",
                contradicting_evidence_ids=h.contradicting_evidence_ids,
            )
            for h in hypotheses
            if h.status == HypothesisStatus.REJECTED
        ]
        unresolved_hyps = [
            f"{h.id}: {h.statement}"
            for h in hypotheses
            if h.status in (HypothesisStatus.PROPOSED, HypothesisStatus.TESTING, HypothesisStatus.REOPENED, HypothesisStatus.UNRESOLVED)
        ]

        self._set_state(inv, InvestigationState.REPORT, trace_seq, f"Generating diagnostic report (verdict={verdict.value}).")

        report = DiagnosticReport(
            investigation_id=inv.id,
            incident_id=incident.id,
            classification=inv.classification or TriageClassification.UNCERTAIN,
            severity=inv.severity or Severity.SEV3,
            severity_rules_fired=severity_rules,
            first_affected_component=inv.first_affected_component or "unknown",
            verdict=verdict,
            root_causes=verified_claims,
            symptom_vs_actual_cause=symptom_vs_cause,
            causal_chain=verified_links,
            timeline=build_timeline(list(all_evidence.values())),
            blast_radius=blast_radius,
            supporting_evidence=supporting_ev,
            contradicting_evidence=contradicting_ev,
            rejected_hypotheses=rejected_summaries,
            unresolved_hypotheses=unresolved_hyps,
            missing_evidence=missing_items,
            confidence=confidence,
            suggested_next_checks=next_checks,
            simulated=True,
        )
        self.repo.save_report(report)

        inv.verdict = verdict
        inv.budget_usage = tracker.usage.model_copy()
        self._set_state(inv, InvestigationState.AWAITING_HUMAN_REVIEW, trace_seq, "Investigation complete; awaiting human review.")
        self._emit(inv, trace_seq, "COMPLETED", f"Verdict: {verdict.value} | Confidence: {confidence.level.value} ({confidence.score:.2f})")
        return report
