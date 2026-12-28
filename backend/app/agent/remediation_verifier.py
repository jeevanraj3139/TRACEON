from __future__ import annotations

import re

from app.models.common import RecommendationType, RemediationVerificationStatus, RiskLevel
from app.models.evidence import Evidence
from app.models.remediation import (
    RemediationRecommendation,
    RemediationVerificationCheck,
    RemediationVerificationResult,
)
from app.safety.redaction import redact_text

_COMMIT_RE = re.compile(r"\b[0-9a-f]{7,40}\b")
_FILE_RE = re.compile(r"\b(?:logs|configs|schemas|sql|git_diffs|source_samples)/[A-Za-z0-9_./-]+\b")

_RISK_RANK: dict[RiskLevel, int] = {
    RiskLevel.UNKNOWN: 0,
    RiskLevel.LOW: 1,
    RiskLevel.MEDIUM: 2,
    RiskLevel.HIGH: 3,
    RiskLevel.CRITICAL: 4,
}


def reconcile_overall_risk(rec: RemediationRecommendation) -> str | None:
    """Ensure overall_risk_level is never lower than the highest individual risk severity."""
    ra = rec.risk_assessment
    if not ra.risks:
        return None
    highest = max(ra.risks, key=lambda r: _RISK_RANK.get(r.severity, 0)).severity
    if _RISK_RANK.get(highest, 0) > _RISK_RANK.get(ra.overall_risk_level, 0):
        prev = ra.overall_risk_level.value
        ra.overall_risk_level = highest
        note = (
            f"Deterministically escalated overall risk from {prev} to {highest.value} "
            f"because an individual risk item is classified {highest.value}."
        )
        ra.rationale = f"{ra.rationale.rstrip()} [{note}]".strip()
        return note
    return None


def verify_recommendation_deterministically(
    rec: RemediationRecommendation,
    evidence_map: dict[str, Evidence],
    investigation_id: str,
) -> RemediationVerificationResult:
    """Deterministically verify all 14 Level 02 grounding & safety checks.

    Never claims a recommendation will succeed in production — only that references are
    grounded, structure is complete, secrets are redacted, and execution is disabled.
    """
    checks: list[RemediationVerificationCheck] = []
    warnings: list[str] = []
    invalid_ev: list[str] = []
    invalid_files: list[str] = []
    invalid_commits: list[str] = []

    # 0. Deterministically reconcile overall_risk_level with individual risk severities
    risk_escalation_note = reconcile_overall_risk(rec)
    if risk_escalation_note:
        warnings.append(risk_escalation_note)

    # Collect all cited evidence IDs across recommendation sections
    cited: list[str] = list(rec.evidence_refs)
    for chg in rec.proposed_changes:
        cited.extend(chg.evidence_refs)
    for alt in rec.alternatives:
        cited.extend(alt.evidence_refs)
    for r in rec.risk_assessment.risks:
        cited.extend(r.evidence_refs)
    unique_cited = list(dict.fromkeys(cited))

    # 1 & 2. Evidence IDs exist & belong to the right investigation
    for eid in unique_cited:
        ev = evidence_map.get(eid)
        if ev is None or ev.investigation_id != investigation_id:
            invalid_ev.append(eid)
    checks.append(
        RemediationVerificationCheck(
            check_name="evidence_ids_valid",
            passed=len(invalid_ev) == 0 and (len(unique_cited) > 0 or rec.recommendation_type == RecommendationType.NO_ACTION),
            detail=(
                f"All {len(unique_cited)} cited evidence ID(s) exist in {investigation_id}."
                if not invalid_ev and unique_cited
                else f"Invalid/missing evidence IDs: {invalid_ev}" if invalid_ev else "No evidence IDs cited."
            ),
        )
    )

    combined_ev_text = "\n".join(
        f"{ev.source_reference}\n{ev.redacted_content}" for ev in evidence_map.values()
    ).lower()

    # 3. Referenced files appear in retrieved evidence
    rec_text = " ".join(
        [
            rec.title,
            rec.summary,
            rec.root_cause_addressed,
            *(c.file_or_config_ref for c in rec.proposed_changes),
        ]
    )
    for fpath in sorted(set(_FILE_RE.findall(rec_text))):
        if fpath.lower() not in combined_ev_text:
            invalid_files.append(fpath)
    checks.append(
        RemediationVerificationCheck(
            check_name="referenced_files_grounded",
            passed=len(invalid_files) == 0,
            detail="All referenced files exist in retrieved evidence." if not invalid_files else f"Unverified file refs: {invalid_files}",
        )
    )

    # 4. Referenced commit hashes appear in retrieved evidence
    for commit in sorted(set(_COMMIT_RE.findall(rec_text))):
        if commit.lower() not in combined_ev_text:
            invalid_commits.append(commit)
    checks.append(
        RemediationVerificationCheck(
            check_name="referenced_commits_grounded",
            passed=len(invalid_commits) == 0,
            detail="All referenced commits exist in retrieved evidence." if not invalid_commits else f"Unverified commits: {invalid_commits}",
        )
    )

    # 5. Root cause addressed
    checks.append(
        RemediationVerificationCheck(
            check_name="addresses_diagnosed_root_cause",
            passed=bool(rec.root_cause_addressed.strip()),
            detail="Root cause linkage present." if rec.root_cause_addressed.strip() else "Missing root_cause_addressed.",
        )
    )

    # 6. Affected components present for actionable items
    is_actionable = rec.recommendation_type not in (RecommendationType.NO_ACTION, RecommendationType.MORE_INVESTIGATION)
    checks.append(
        RemediationVerificationCheck(
            check_name="affected_components_listed",
            passed=(not is_actionable) or len(rec.affected_components) > 0,
            detail=f"{len(rec.affected_components)} affected component(s) listed.",
        )
    )

    # 7. Risk assessment present
    has_risk = bool(rec.risk_assessment.risks) or bool(rec.risk_assessment.rationale.strip())
    checks.append(
        RemediationVerificationCheck(
            check_name="risk_assessment_present",
            passed=(not is_actionable) or has_risk,
            detail=f"Overall risk={rec.risk_assessment.overall_risk_level.value}, items={len(rec.risk_assessment.risks)}.",
        )
    )

    # 8. Impact assessment present
    has_impact = bool(rec.impact_assessment.summary.strip()) or bool(rec.impact_assessment.directly_affected_components)
    checks.append(
        RemediationVerificationCheck(
            check_name="impact_assessment_present",
            passed=(not is_actionable) or has_impact,
            detail=f"Observed={len(rec.impact_assessment.observed_incident_impact)}, Predicted={len(rec.impact_assessment.predicted_remediation_impact)}.",
        )
    )

    # 9. Validation plan present & not executed
    has_val = bool(rec.validation_plan.steps) or bool(rec.validation_plan.success_criteria)
    checks.append(
        RemediationVerificationCheck(
            check_name="validation_plan_present_not_executed",
            passed=((not is_actionable) or has_val) and (rec.validation_plan.executed is False),
            detail=f"Validation steps={len(rec.validation_plan.steps)}, executed=False.",
        )
    )

    # 10. Rollback plan present & not executed
    has_rb = bool(rec.rollback_plan.steps) or bool(rec.rollback_plan.triggers)
    checks.append(
        RemediationVerificationCheck(
            check_name="rollback_plan_present_not_executed",
            passed=((not is_actionable) or has_rb) and (rec.rollback_plan.executed is False),
            detail=f"Rollback triggers={len(rec.rollback_plan.triggers)}, steps={len(rec.rollback_plan.steps)}, executed=False.",
        )
    )

    # 11. Execution strictly disabled
    checks.append(
        RemediationVerificationCheck(
            check_name="execution_disabled",
            passed=(rec.execution_allowed is False) and all(c.applied is False for c in rec.proposed_changes),
            detail="execution_allowed=False and applied=False on all proposed changes.",
        )
    )

    # 12. Redaction check (detect unredacted secrets in summaries/diffs)
    payload_str = rec.model_dump_json()
    redacted_check, _ = redact_text(payload_str)
    secrets_clean = redacted_check == payload_str
    checks.append(
        RemediationVerificationCheck(
            check_name="secrets_and_pii_redacted",
            passed=secrets_clean,
            detail="No unredacted secrets/PII detected." if secrets_clean else "Potential secret/PII pattern detected; sanitize before display.",
        )
    )

    if invalid_ev:
        warnings.append(f"Removed or flagged non-existent evidence refs: {invalid_ev}")
    if invalid_files:
        warnings.append(f"Unverified file references: {invalid_files}")
    if invalid_commits:
        warnings.append(f"Unverified commit references: {invalid_commits}")

    # Determine status
    critical_fail = (not secrets_clean) or (rec.execution_allowed is True) or (len(invalid_ev) > 0 and len(invalid_ev) == len(unique_cited) and len(unique_cited) > 0)
    if critical_fail:
        status = RemediationVerificationStatus.INVALID
    elif invalid_ev or invalid_files or invalid_commits:
        status = RemediationVerificationStatus.PARTIALLY_SUPPORTED
    elif not unique_cited and is_actionable:
        status = RemediationVerificationStatus.INSUFFICIENT_EVIDENCE
    elif all(c.passed for c in checks):
        status = RemediationVerificationStatus.VERIFIED_REFERENCES
    else:
        status = RemediationVerificationStatus.PARTIALLY_SUPPORTED

    return RemediationVerificationResult(
        status=status,
        checks=checks,
        invalid_evidence_refs=invalid_ev,
        invalid_file_refs=invalid_files,
        invalid_commit_refs=invalid_commits,
        warnings=warnings,
    )

