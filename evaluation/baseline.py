from __future__ import annotations

import json
import uuid
from pathlib import Path

from app.agent.llm_schemas import ReportSynthesisOutput
from app.agent.report import (
    build_timeline,
    compute_blast_radius,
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
from app.llm.prompts import PROMPT_VERSION, REPORT_SYSTEM_PROMPT
from app.models import (
    BudgetConfig,
    CausalLink,
    Claim,
    DiagnosticReport,
    Evidence,
    Incident,
    Investigation,
    InvestigationState,
    MissingEvidenceItem,
    Severity,
    ToolCall,
    TriageClassification,
    Verdict,
)
from app.safety import BudgetExhaustedError, BudgetTracker, isolate_untrusted_data
from app.storage import Repository
from app.tools import dispatch_tool


FIXED_SEQUENCE: list[tuple[str, dict]] = [
    ("read_alerts", {}),
    ("query_metrics", {}),
    ("get_run_history", {"limit": 10}),
    ("compare_runs", {}),
    ("search_pipeline_logs", {"level": "ERROR"}),
    ("search_application_logs", {"level": "ERROR"}),
    ("get_git_history", {"limit": 5}),
    ("diff_config", {}),
    ("diff_schema", {"table_name": "raw.shipments_events"}),
    ("read_sql_transform", {}),
    ("profile_source_data", {"limit": 10}),
    ("get_platform_status", {}),
    ("get_iam_and_connectivity_events", {}),
    ("get_api_dependency_stats", {}),
]


class FixedBaselineRunner:
    """Fixed-sequence baseline using the exact same LLM, tools, budgets, and verifier."""

    def __init__(self, repo: Repository, llm: LLMClient, bundles_root: Path) -> None:
        self.repo = repo
        self.llm = llm
        self.bundles_root = bundles_root

    def run_investigation(
        self,
        incident: Incident,
        budget_config: BudgetConfig | None = None,
        investigation_id: str | None = None,
    ) -> tuple[DiagnosticReport, Investigation]:
        bcfg = budget_config or BudgetConfig()
        inv_id = investigation_id or f"BASE-{uuid.uuid4().hex[:8].upper()}"
        inv = Investigation(
            id=inv_id,
            incident_id=incident.id,
            bundle_id=incident.bundle_id,
            bundle_hash=incident.bundle_hash,
            state=InvestigationState.ACT,
            budget_config=bcfg,
            model_name=self.llm.model_name,
            prompt_version=PROMPT_VERSION,
            config_hash="fixed-baseline",
        )
        self.repo.create_investigation(inv)

        bundle_dir = (self.bundles_root / incident.bundle_id).resolve()
        dep_graph, _ = load_dependency_graph(bundle_dir)
        tracker = BudgetTracker(bcfg)
        all_evidence: dict[str, Evidence] = {}
        ev_counter = 0

        try:
            for seq, (tool_name, args) in enumerate(FIXED_SEQUENCE, start=1):
                tracker.check_or_raise()
                tracker.record_tool_call()
                tc_id = f"TC-{inv_id}-{seq}"
                out, dur = dispatch_tool(
                    tool_name=tool_name,
                    arguments=args,
                    investigation_id=inv_id,
                    bundle_dir=bundle_dir,
                    tool_call_id=tc_id,
                    evidence_counter_start=ev_counter,
                    simulated=True,
                )
                ev_counter += len(out.evidence)
                for ev in out.evidence:
                    all_evidence[ev.id] = ev
                    self.repo.add_evidence(ev)
                self.repo.add_tool_call(
                    ToolCall(
                        id=tc_id,
                        investigation_id=inv_id,
                        sequence=seq,
                        tool_name=tool_name,
                        arguments=args,
                        reason=f"Fixed sequence step {seq}",
                        result_summary=out.summary,
                        evidence_ids=[e.id for e in out.evidence],
                        duration_ms=dur,
                        status=out.status,
                    )
                )
        except BudgetExhaustedError:
            pass

        ev_blocks = "\n".join(
            isolate_untrusted_data(e.source_type, f"[{e.source_reference}] {e.redacted_content[:700]}", e.id)
            for e in all_evidence.values()
        )
        rep_prompt = (
            f"Incident: {incident.signal_title}\n"
            f"All Stored Evidence (Fixed Baseline):\n{ev_blocks}"
        )
        claims: list[Claim] = []
        links: list[CausalLink] = []
        missing: list[MissingEvidenceItem] = []
        symptom_vs_cause = "Fixed-sequence baseline synthesis."
        next_checks = ["Review evidence manually."]

        if tracker.can_call_llm():
            draft, tok = self.llm.complete_structured(
                REPORT_SYSTEM_PROMPT, rep_prompt, ReportSynthesisOutput, step_name="baseline_report"
            )
            tracker.record_llm_call(tok)
            for idx, cd in enumerate(draft.root_causes, start=1):
                claims.append(Claim(id=f"CLM-{idx}", statement=cd.statement, evidence_ids=cd.evidence_ids))
            for ld in draft.causal_chain:
                links.append(
                    CausalLink(
                        source_component=ld.source_component,
                        target_component=ld.target_component,
                        mechanism=ld.mechanism,
                        source_timestamp=ld.source_timestamp,
                        target_timestamp=ld.target_timestamp,
                        evidence_ids=ld.evidence_ids,
                    )
                )
            missing = [MissingEvidenceItem(description=m.description, how_to_obtain=m.how_to_obtain) for m in draft.missing_evidence]
            symptom_vs_cause = draft.symptom_vs_actual_cause
            if draft.suggested_next_checks:
                next_checks = draft.suggested_next_checks

        verified_claims = verify_claims_deterministically(claims, all_evidence)
        if verified_claims and tracker.can_call_llm():
            verified_claims, tok = audit_claims_with_llm(self.llm, verified_claims, all_evidence)
            tracker.record_llm_call(tok)

        verified_links = verify_causal_chain(links, all_evidence, dep_graph)
        confidence = compute_confidence(verified_claims, [], all_evidence, verified_links, len(missing), tracker.usage.exhausted)
        verdict = Verdict.PROBABLE if any(c.verified for c in verified_claims) else Verdict.UNCONFIRMED
        if any("false alarm" in c.statement.lower() or "expected" in c.statement.lower() for c in verified_claims):
            verdict = Verdict.FALSE_ALARM

        report = DiagnosticReport(
            investigation_id=inv_id,
            incident_id=incident.id,
            classification=TriageClassification.FALSE_ALARM if verdict == Verdict.FALSE_ALARM else TriageClassification.REAL_INCIDENT,
            severity=Severity.SEV2,
            first_affected_component=verified_links[0].source_component if verified_links else "unknown",
            verdict=verdict,
            root_causes=verified_claims,
            symptom_vs_actual_cause=symptom_vs_cause,
            causal_chain=verified_links,
            timeline=build_timeline(list(all_evidence.values())),
            blast_radius=compute_blast_radius(dep_graph, [verified_links[0].source_component]) if verified_links else [],
            supporting_evidence=sorted({eid for c in verified_claims for eid in c.evidence_ids}),
            missing_evidence=missing,
            confidence=confidence,
            suggested_next_checks=next_checks,
            simulated=True,
        )
        inv.verdict = verdict
        inv.state = InvestigationState.AWAITING_HUMAN_REVIEW
        inv.budget_usage = tracker.usage.model_copy()
        self.repo.update_investigation(inv)
        self.repo.save_report(report)
        return report, inv
