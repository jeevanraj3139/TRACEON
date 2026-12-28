from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any, Callable

from crewai import Crew, LLM, Process

from app.agent.remediation_verifier import verify_recommendation_deterministically
from app.agents.recommend_agent import AGENT_NAME as RECOMMEND_AGENT_NAME, create_recommend_agent
from app.contracts.recommendation_output import RecommendOutput
from app.llm.client import _extract_json_block
from app.models.common import (
    FailureClass,
    InvestigationState,
    RemediationVerificationStatus,
    Verdict,
)
from app.models.evidence import Evidence
from app.models.remediation import ApprovalPackage, RemediationRecommendation
from app.models.trace import AgentExecution, TraceEvent
from app.safety.budgets import BudgetTracker
from app.safety.context_budget import compact_evidence_packet
from app.services.approval_package_builder import (
    build_approval_package,
    build_more_investigation_recommendation,
    build_no_action_recommendation,
)
from app.storage.repository import Repository
from app.tasks.recommend_task import create_recommend_task


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def build_recommend_handoff(
    investigation_id: str,
    incident_id: str,
    failure_domain: str,
    severity: str,
    verdict: str,
    root_cause: str,
    confidence_score: float,
    first_affected_component: str,
    blast_radius: list[str],
    causal_chain: list[dict[str, Any]],
    missing_evidence: list[str],
    evidence_map: dict[str, Evidence],
    priority_evidence_ids: set[str],
    max_evidence_chars: int = 8500,
) -> str:
    """Build a compact, deduplicated handoff packet for the RECOMMEND agent."""
    header_json = json.dumps(
        {
            "incident_id": incident_id,
            "investigation_id": investigation_id,
            "failure_domain": failure_domain,
            "severity": severity,
            "verdict": verdict,
            "first_affected_component": first_affected_component,
            "root_cause": root_cause,
            "confidence_score": round(confidence_score, 3),
            "blast_radius": blast_radius[:12],
            "causal_chain": causal_chain[:8],
            "missing_evidence": missing_evidence[:8],
        },
        indent=2,
    )
    ev_text, included_ids, dropped = compact_evidence_packet(
        evidence_map=evidence_map,
        priority_ids=priority_evidence_ids,
        max_chars=max_evidence_chars,
        per_item_chars=900,
    )
    return (
        f"### Verified Level 01 Diagnosis Summary\n{header_json}\n\n"
        f"### Relevant Evidence ({len(included_ids)} included, {dropped} duplicates skipped)\n{ev_text}"
    )


class Level2RemediationService:
    """Orchestrates RECOMMEND -> Deterministic Verification -> Approval Package -> AWAITING_HUMAN_APPROVAL."""

    def __init__(
        self,
        repo: Repository,
        llm: LLM | None = None,
        event_callback: Callable[[TraceEvent], None] | None = None,
        crew_executor: Callable[[Any, Any], Any] | None = None,
    ) -> None:
        self.repo = repo
        self.llm = llm
        self.event_callback = event_callback
        self._crew_executor = crew_executor

    def _emit(
        self,
        investigation_id: str,
        state: InvestigationState,
        event_type: str,
        message: str,
        payload: dict[str, Any] | None = None,
    ) -> TraceEvent:
        existing = self.repo.list_trace_events(investigation_id)
        next_seq = (existing[-1].sequence + 1) if existing else 1
        ev = TraceEvent(
            id=f"TR-{investigation_id}-{next_seq}-{uuid.uuid4().hex[:6]}",
            investigation_id=investigation_id,
            sequence=next_seq,
            event_type=event_type,
            state=state,
            message=message,
            payload=payload or {},
        )
        self.repo.add_trace_event(ev)
        if self.event_callback:
            self.event_callback(ev)
        return ev

    def _run_crew(self, agent: Any, task: Any) -> tuple[RecommendOutput, int]:
        if self._crew_executor is not None:
            out = self._crew_executor(agent, task)
            if isinstance(out, RecommendOutput):
                return out, 0
            return RecommendOutput.model_validate(out), 0
        crew = Crew(agents=[agent], tasks=[task], process=Process.sequential, verbose=False)
        result = crew.kickoff()
        tokens = 0
        if getattr(result, "token_usage", None):
            tu = result.token_usage
            tokens = int(getattr(tu, "total_tokens", 0) or (tu.get("total_tokens", 0) if isinstance(tu, dict) else 0))
        if getattr(result, "pydantic", None) is not None:
            return result.pydantic, tokens
        raw_json = _extract_json_block(str(result.raw))
        return RecommendOutput.model_validate_json(raw_json), tokens

    def generate_package(
        self,
        investigation_id: str,
        reviewer_feedback: str = "",
        tracker: BudgetTracker | None = None,
    ) -> ApprovalPackage:
        inv = self.repo.get_investigation(investigation_id)
        if not inv:
            raise ValueError(f"Investigation '{investigation_id}' not found.")
        report = self.repo.get_report(investigation_id)
        if not report:
            raise ValueError(f"Level 01 diagnostic report not yet generated for '{investigation_id}'.")

        incident = self.repo.get_incident(inv.incident_id)
        ev_list = self.repo.list_evidence(investigation_id)
        ev_map = {e.id: e for e in ev_list}
        hyps = self.repo.list_hypotheses(investigation_id)
        tool_calls = self.repo.list_tool_calls(investigation_id)

        existing_pkgs = self.repo.list_approval_packages(investigation_id)
        next_version = (existing_pkgs[0].version + 1) if existing_pkgs else 1

        inv.state = InvestigationState.RECOMMEND
        inv.updated_at = _utc_now()
        self.repo.update_investigation(inv)
        self._emit(
            investigation_id,
            InvestigationState.RECOMMEND,
            "RECOMMENDATION_STARTED",
            f"[RECOMMEND] Starting Level 02 recommendation (v{next_version})",
            {"agent_name": RECOMMEND_AGENT_NAME, "version": next_version},
        )

        ag_rec = AgentExecution(
            id=f"AG-{investigation_id}-RECOMMEND-V{next_version}",
            investigation_id=investigation_id,
            agent_name=RECOMMEND_AGENT_NAME,
            cycle=next_version,
            status="RUNNING",
            current_task="Generate evidence-grounded remediation recommendation, risks, impact, validation, and rollback.",
            started_at=_utc_now(),
        )
        self.repo.upsert_agent_execution(ag_rec)

        try:
            # Explicit Level 02 conditional routing
            if report.verdict == Verdict.FALSE_ALARM:
                recommendation = build_no_action_recommendation(inv, report, version=next_version)
                ag_rec.output_summary = "FALSE_ALARM -> No remediation action recommended."
            elif report.verdict == Verdict.UNCONFIRMED or not report.root_causes:
                recommendation = build_more_investigation_recommendation(inv, report, version=next_version)
                ag_rec.output_summary = "UNCONFIRMED -> Recommended additional read-only investigation."
            else:
                if self.llm is None and self._crew_executor is None:
                    raise RuntimeError("No LLM configured for Level 02 RECOMMEND agent.")

                priority_ids: set[str] = set(report.supporting_evidence)
                for rc in report.root_causes:
                    priority_ids.update(rc.evidence_ids)
                for l in report.causal_chain:
                    priority_ids.update(l.evidence_ids)
                # Always prioritize code/diff/config/source evidence so diffs are accurate
                for e in ev_list:
                    if e.source_type in ("git_diff", "sql_transform", "config_diff", "schema_diff", "source_data"):
                        priority_ids.add(e.id)

                primary_rc = report.root_causes[0].statement if report.root_causes else report.symptom_vs_actual_cause
                handoff = build_recommend_handoff(
                    investigation_id=inv.id,
                    incident_id=inv.incident_id,
                    failure_domain=(inv.failure_domain or FailureClass.UNKNOWN).value,
                    severity=report.severity.value,
                    verdict=report.verdict.value,
                    root_cause=primary_rc,
                    confidence_score=report.confidence.score,
                    first_affected_component=report.first_affected_component,
                    blast_radius=report.blast_radius,
                    causal_chain=[l.model_dump(mode="json") for l in report.causal_chain],
                    missing_evidence=[m.description for m in report.missing_evidence],
                    evidence_map=ev_map,
                    priority_evidence_ids=priority_ids,
                )

                agent = create_recommend_agent(self.llm) if self.llm is not None else None
                feedback = reviewer_feedback.strip()
                recommendation = None
                total_rec_tokens = 0

                for attempt in range(2):  # bounded correction retry
                    task = create_recommend_task(
                        agent=agent,
                        compact_handoff=handoff,
                        verification_feedback=feedback,
                    )
                    out, tokens_used = self._run_crew(agent, task)
                    total_rec_tokens += tokens_used

                    inv.budget_usage.llm_calls += 1
                    inv.budget_usage.tokens += tokens_used
                    inv.budget_usage.stage_tokens[RECOMMEND_AGENT_NAME] = (
                        inv.budget_usage.stage_tokens.get(RECOMMEND_AGENT_NAME, 0) + tokens_used
                    )
                    if tracker is not None:
                        tracker.record_llm_call(tokens_used, stage=RECOMMEND_AGENT_NAME)
                    self.repo.update_investigation(inv)

                    # Filter cited refs to real evidence while letting verifier flag invalid ones
                    rec_id = f"REC-{inv.id}-V{next_version}"
                    candidate = RemediationRecommendation(
                        recommendation_id=rec_id,
                        incident_id=inv.incident_id,
                        investigation_id=inv.id,
                        diagnosis_id=f"RCA-{inv.id}",
                        version=next_version,
                        title=out.title,
                        summary=out.summary,
                        root_cause_addressed=out.root_cause_addressed or primary_rc,
                        evidence_refs=list(dict.fromkeys(out.evidence_refs)),
                        recommendation_type=out.recommendation_type,
                        affected_components=list(dict.fromkeys(out.affected_components or [report.first_affected_component])),
                        proposed_changes=out.proposed_changes,
                        prerequisites=out.prerequisites,
                        recommended_steps=out.recommended_steps,
                        alternatives=out.alternatives,
                        selection_rationale=out.selection_rationale,
                        risk_assessment=out.risk_assessment,
                        impact_assessment=out.impact_assessment,
                        validation_plan=out.validation_plan,
                        rollback_plan=out.rollback_plan,
                        assumptions=out.assumptions,
                        missing_information=out.missing_information,
                        confidence=out.confidence,
                        limitations=out.limitations,
                        execution_allowed=False,
                    )
                    ver = verify_recommendation_deterministically(candidate, ev_map, inv.id)
                    candidate.verification = ver
                    recommendation = candidate

                    if ver.status != RemediationVerificationStatus.INVALID or attempt >= 1:
                        break
                    feedback = "Previous output failed deterministic verification: " + "; ".join(ver.warnings or [c.detail for c in ver.checks if not c.passed])

                assert recommendation is not None
                ag_rec.output_summary = (
                    f"{recommendation.recommendation_type.value} | verification={recommendation.verification.status.value} "
                    f"| risk={recommendation.risk_assessment.overall_risk_level.value} | tokens={total_rec_tokens}"
                )

            # Always run deterministic verifier before building approval package
            if recommendation.verification.checks == []:
                recommendation.verification = verify_recommendation_deterministically(recommendation, ev_map, inv.id)

            self.repo.save_recommendation(recommendation)
            self._emit(
                investigation_id,
                InvestigationState.RECOMMEND,
                "RECOMMENDATION_GENERATED",
                f"[RECOMMEND] Generated {recommendation.recommendation_id}: {recommendation.title}",
                {
                    "recommendation_id": recommendation.recommendation_id,
                    "recommendation_type": recommendation.recommendation_type.value,
                    "execution_allowed": False,
                },
            )
            self._emit(
                investigation_id,
                InvestigationState.RECOMMEND,
                "REMEDIATION_VERIFIED",
                f"[RECOMMEND] Verification status: {recommendation.verification.status.value}",
                {
                    "recommendation_id": recommendation.recommendation_id,
                    "verification_status": recommendation.verification.status.value,
                },
            )

            ag_rec.status = "COMPLETED"
            ag_rec.evidence_discovered = list(dict.fromkeys(recommendation.evidence_refs))
            ag_rec.output_json = recommendation.model_dump(mode="json")
            ag_rec.completed_at = _utc_now()
            self.repo.upsert_agent_execution(ag_rec)

            # Deterministically assemble complete Approval Package (zero extra LLM calls)
            inv.state = InvestigationState.APPROVAL_PACKAGE
            inv.updated_at = _utc_now()
            self.repo.update_investigation(inv)

            agent_execs = self.repo.list_agent_executions(investigation_id)
            pkg = build_approval_package(
                incident=incident,
                investigation=inv,
                report=report,
                recommendation=recommendation,
                evidence=ev_list,
                hypotheses=hyps,
                agent_executions=agent_execs,
                tool_call_count=len(tool_calls),
                version=next_version,
                initial_status="AWAITING_HUMAN_APPROVAL",
            )
            self.repo.save_approval_package(pkg)
            self._emit(
                investigation_id,
                InvestigationState.APPROVAL_PACKAGE,
                "APPROVAL_PACKAGE_CREATED",
                f"Approval package {pkg.package_id} (v{pkg.version}) created. Proposed changes only — nothing applied.",
                {"package_id": pkg.package_id, "version": pkg.version, "changes_applied": False},
            )

            # Mandatory stop at Human Approval Gate
            inv.state = InvestigationState.AWAITING_HUMAN_APPROVAL
            inv.updated_at = _utc_now()
            self.repo.update_investigation(inv)
            self._emit(
                investigation_id,
                InvestigationState.AWAITING_HUMAN_APPROVAL,
                "AWAITING_HUMAN_APPROVAL",
                f"Stopped at human approval gate for {pkg.package_id}. TRACEON recommends. Engineers decide. No changes are applied.",
                {"package_id": pkg.package_id, "execution_allowed": False},
            )
            return pkg
        except Exception as exc:
            ag_rec.status = "FAILED"
            ag_rec.error_message = str(exc)
            ag_rec.completed_at = _utc_now()
            self.repo.upsert_agent_execution(ag_rec)
            raise

