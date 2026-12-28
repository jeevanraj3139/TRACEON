from __future__ import annotations

import uuid
from typing import Any

from app.models.common import (
    FailureClass,
    RecommendationType,
    RemediationVerificationStatus,
    RiskLevel,
    Verdict,
)
from app.models.evidence import Evidence
from app.models.hypothesis import Hypothesis
from app.models.incident import Incident
from app.models.investigation import Investigation
from app.models.remediation import (
    ApprovalPackage,
    ImpactAssessment,
    ImpactItem,
    RemediationRecommendation,
    RiskAssessment,
    RollbackPlan,
    ValidationPlan,
)
from app.models.report import DiagnosticReport
from app.models.trace import AgentExecution


def build_no_action_recommendation(
    investigation: Investigation,
    report: DiagnosticReport,
    version: int = 1,
) -> RemediationRecommendation:
    return RemediationRecommendation(
        recommendation_id=f"REC-{investigation.id}-V{version}",
        incident_id=investigation.incident_id,
        investigation_id=investigation.id,
        diagnosis_id=f"RCA-{investigation.id}",
        version=version,
        title="No remediation required — confirmed false alarm",
        summary="OBSERVE & DETECT confirmed benign operational variance with no underlying fault. No change is recommended.",
        root_cause_addressed=report.symptom_vs_actual_cause,
        evidence_refs=list(report.supporting_evidence),
        recommendation_type=RecommendationType.NO_ACTION,
        affected_components=[report.first_affected_component],
        selection_rationale="Applying changes to a healthy system adds unnecessary operational risk.",
        risk_assessment=RiskAssessment(
            overall_risk_level=RiskLevel.LOW,
            rationale="No changes are proposed. Continuing to monitor alert thresholds carries minimal risk.",
        ),
        impact_assessment=ImpactAssessment(
            summary="No service impact expected from taking no action.",
            directly_affected_components=[],
        ),
        validation_plan=ValidationPlan(
            pre_change_checks=["Confirm no new error spikes since alert evaluation."],
            success_criteria=["Metrics remain within normal operational range."],
            failure_criteria=["Recurring SLA breach or error log spike."],
        ),
        rollback_plan=RollbackPlan(
            reversible="yes",
            previous_known_good_state="Current healthy state; no change proposed.",
            triggers=["Not applicable — no change applied."],
        ),
        confidence=report.confidence.score,
        limitations=["Optional threshold tuning should be reviewed separately by the owning team."],
    )


def build_more_investigation_recommendation(
    investigation: Investigation,
    report: DiagnosticReport,
    version: int = 1,
) -> RemediationRecommendation:
    missing = [m.description for m in report.missing_evidence] or ["Additional telemetry required before proposing code/config changes."]
    return RemediationRecommendation(
        recommendation_id=f"REC-{investigation.id}-V{version}",
        incident_id=investigation.incident_id,
        investigation_id=investigation.id,
        diagnosis_id=f"RCA-{investigation.id}",
        version=version,
        title="Additional read-only investigation required",
        summary="The diagnosis is uncertain or lacks sufficient verified evidence to safely propose a remediation change.",
        root_cause_addressed=report.symptom_vs_actual_cause or "Unconfirmed root cause.",
        evidence_refs=list(report.supporting_evidence),
        recommendation_type=RecommendationType.MORE_INVESTIGATION,
        affected_components=[report.first_affected_component] if report.first_affected_component else [],
        recommended_steps=[f"Collect missing evidence: {m}" for m in missing],
        selection_rationale="Speculative remediation without verified root-cause evidence risks masking the fault or introducing regressions.",
        risk_assessment=RiskAssessment(
            overall_risk_level=RiskLevel.UNKNOWN,
            rationale="Risk cannot be reliably bounded until missing evidence is collected.",
            remaining_uncertainty="; ".join(missing),
        ),
        impact_assessment=ImpactAssessment(
            summary="Unknown impact until root cause is confirmed.",
            unknown_impact=[
                ImpactItem(
                    component=report.first_affected_component or "unknown",
                    category="unknown",
                    description="Missing telemetry prevents determining full blast radius.",
                    is_assumption=False,
                )
            ],
        ),
        validation_plan=ValidationPlan(
            pre_change_checks=missing,
            success_criteria=["Missing logs/telemetry retrieved and root cause verified."],
            failure_criteria=["Telemetry remains unavailable; escalate to platform owner."],
        ),
        rollback_plan=RollbackPlan(
            reversible="unknown",
            previous_known_good_state="Not applicable — no change proposed.",
            missing_information=missing,
        ),
        missing_information=missing,
        confidence=report.confidence.score,
        limitations=["No patch is fabricated when evidence is insufficient."],
    )


def build_approval_package(
    incident: Incident | None,
    investigation: Investigation,
    report: DiagnosticReport,
    recommendation: RemediationRecommendation,
    evidence: list[Evidence],
    hypotheses: list[Hypothesis],
    agent_executions: list[AgentExecution],
    tool_call_count: int,
    version: int = 1,
    initial_status: str = "AWAITING_HUMAN_APPROVAL",
) -> ApprovalPackage:
    """Deterministically assemble the complete Level 01 + Level 02 Approval Package (Sections A-H).

    Requires zero extra LLM calls.
    """
    pkg_id = f"PKG-{investigation.id}-V{version}-{uuid.uuid4().hex[:4].upper()}"

    incident_summary: dict[str, Any] = {
        "incident_id": investigation.incident_id,
        "investigation_id": investigation.id,
        "bundle_id": investigation.bundle_id,
        "description": incident.signal_title if incident else f"Incident on {report.first_affected_component}",
        "signal_source": incident.signal_source if incident else "monitoring_alert",
        "severity": report.severity.value,
        "classification": report.classification.value,
        "failure_domain": (investigation.failure_domain or FailureClass.UNKNOWN).value,
        "affected_systems": list(dict.fromkeys([report.first_affected_component, *report.blast_radius])),
        "timeline": [t.model_dump(mode="json") for t in report.timeline],
    }

    rca_section: dict[str, Any] = {
        "verdict": report.verdict.value,
        "root_causes": [c.model_dump(mode="json") for c in report.root_causes],
        "symptom_vs_actual_cause": report.symptom_vs_actual_cause,
        "causal_chain": [l.model_dump(mode="json") for l in report.causal_chain],
        "confidence": report.confidence.model_dump(mode="json"),
        "competing_hypotheses": [
            {
                "id": h.id,
                "statement": h.statement,
                "failure_class": h.failure_class.value,
                "status": h.status.value,
                "score": h.score,
                "supporting_evidence_ids": h.supporting_evidence_ids,
                "contradicting_evidence_ids": h.contradicting_evidence_ids,
            }
            for h in hypotheses
        ],
        "missing_evidence": [m.model_dump(mode="json") for m in report.missing_evidence],
        "evidence_count": len(evidence),
    }

    risk_and_impact: dict[str, Any] = {
        "risk_assessment": recommendation.risk_assessment.model_dump(mode="json"),
        "impact_assessment": recommendation.impact_assessment.model_dump(mode="json"),
        "blast_radius": report.blast_radius,
    }

    safety_and_audit: dict[str, Any] = {
        "read_only_confirmed": True,
        "changes_applied": False,
        "execution_allowed": False,
        "approval_gate_enforced": True,
        "model_name": investigation.model_name,
        "prompt_version": investigation.prompt_version,
        "config_hash": investigation.config_hash,
        "replay_mode": investigation.replay_mode,
        "tokens_used": investigation.budget_usage.tokens,
        "stage_tokens": investigation.budget_usage.stage_tokens,
        "tool_calls": tool_call_count,
        "evidence_provenance_count": len(evidence),
        "remediation_verification_status": recommendation.verification.status.value,
        "agents_executed": [
            {
                "agent_name": a.agent_name,
                "cycle": a.cycle,
                "status": a.status,
                "tools_called": a.tools_called,
                "output_summary": a.output_summary,
            }
            for a in agent_executions
        ],
    }

    return ApprovalPackage(
        package_id=pkg_id,
        investigation_id=investigation.id,
        incident_id=investigation.incident_id,
        version=version,
        status=initial_status,
        incident_summary=incident_summary,
        root_cause_analysis=rca_section,
        recommendation=recommendation,
        risk_and_impact=risk_and_impact,
        validation_plan=recommendation.validation_plan,
        rollback_plan=recommendation.rollback_plan,
        safety_and_audit=safety_and_audit,
    )


def render_approval_package_markdown(pkg: ApprovalPackage) -> str:
    rec = pkg.recommendation
    lines = [
        f"# TRACEON Approval Package — {pkg.package_id}",
        "",
        f"> **{pkg.disclaimer}**",
        f"> Status: **{pkg.status}** | Version: **v{pkg.version}** | Changes Applied: **FALSE** | Execution Allowed: **FALSE**",
        "",
        "## Section A — Incident Summary",
        f"- **Incident ID:** `{pkg.incident_id}`",
        f"- **Investigation ID:** `{pkg.investigation_id}`",
        f"- **Severity:** {pkg.incident_summary.get('severity')}",
        f"- **Failure Domain:** `{pkg.incident_summary.get('failure_domain')}`",
        f"- **Description:** {pkg.incident_summary.get('description')}",
        f"- **Affected Systems:** {', '.join(pkg.incident_summary.get('affected_systems', [])) or 'None'}",
        "",
        "## Section B — Root-Cause Analysis (Level 01)",
        f"- **Verdict:** {pkg.root_cause_analysis.get('verdict')}",
        f"- **Summary:** {pkg.root_cause_analysis.get('symptom_vs_actual_cause')}",
    ]
    for rc in pkg.root_cause_analysis.get("root_causes", []):
        lines.append(f"- **[{rc.get('verification_status')}]** {rc.get('statement')} (Evidence: {', '.join(rc.get('evidence_ids', []))})")

    lines.extend(
        [
            "",
            "## Section C — Remediation Recommendation (PROPOSED — NOT APPLIED)",
            f"- **Title:** {rec.title}",
            f"- **Type:** `{rec.recommendation_type.value}`",
            f"- **Verification Status:** `{rec.verification.status.value}`",
            f"- **Summary:** {rec.summary}",
            f"- **Selection Rationale:** {rec.selection_rationale or 'N/A'}",
            f"- **Evidence Refs:** {', '.join(rec.evidence_refs) or 'None'}",
        ]
    )

    if rec.proposed_changes:
        lines.append("\n### Proposed Changes (NOT APPLIED)")
        for chg in rec.proposed_changes:
            lines.append(f"#### `{chg.file_or_config_ref}` ({chg.change_type})")
            lines.append(chg.explanation)
            if chg.unified_diff:
                lines.append("```diff")
                lines.append(chg.unified_diff)
                lines.append("```")

    lines.extend(
        [
            "",
            "## Section D — Risk & Impact",
            f"- **Overall Risk Level:** `{rec.risk_assessment.overall_risk_level.value}`",
            f"- **Rationale:** {rec.risk_assessment.rationale}",
            f"- **Impact Summary:** {rec.impact_assessment.summary}",
            f"- **Blast Radius:** {', '.join(pkg.risk_and_impact.get('blast_radius', [])) or 'None'}",
            "",
            "## Section E — Validation Plan (PROPOSED — NOT EXECUTED)",
        ]
    )
    for step in pkg.validation_plan.steps:
        lines.append(f"- **{step.step_id}:** {step.description} → *Expected:* {step.expected_outcome}")
    if pkg.validation_plan.success_criteria:
        lines.append(f"- **Success Criteria:** {'; '.join(pkg.validation_plan.success_criteria)}")

    lines.extend(
        [
            "",
            "## Section F — Rollback Considerations (NOT EXECUTED)",
            f"- **Reversible:** {pkg.rollback_plan.reversible}",
            f"- **Previous Known-Good State:** {pkg.rollback_plan.previous_known_good_state}",
        ]
    )
    for s in pkg.rollback_plan.steps:
        lines.append(f"- {s}")

    lines.extend(
        [
            "",
            "## Section G — Safety & Audit",
            f"- **Read-only Confirmed:** `{pkg.safety_and_audit.get('read_only_confirmed')}`",
            f"- **Changes Applied:** `{pkg.safety_and_audit.get('changes_applied')}`",
            f"- **Execution Allowed:** `{pkg.safety_and_audit.get('execution_allowed')}`",
            f"- **Model:** `{pkg.safety_and_audit.get('model_name')}`",
            f"- **Tokens Used:** `{pkg.safety_and_audit.get('tokens_used')}`",
            "",
            "## Section H — Human Decision",
            f"- **Current Status:** `{pkg.status}`",
        ]
    )
    if pkg.latest_decision:
        lines.append(
            f"- **Latest Decision:** `{pkg.latest_decision.decision.value}` by `{pkg.latest_decision.reviewer}` — {pkg.latest_decision.comment or 'No comment'}"
        )
    else:
        lines.append("- *Awaiting human approval decision.*")

    return "\n".join(lines) + "\n"

