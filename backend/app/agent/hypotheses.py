from __future__ import annotations

from app.agent.llm_schemas import HypothesisAssessment, HypothesisDraft
from app.models.common import EvidenceStance, HypothesisStatus
from app.models.hypothesis import Hypothesis, HypothesisEvidenceLink, HypothesisStatusChange


def create_hypothesis(
    investigation_id: str,
    index: int,
    draft: HypothesisDraft,
) -> Hypothesis:
    hid = f"HYP-{index}"
    return Hypothesis(
        id=hid,
        investigation_id=investigation_id,
        statement=draft.statement,
        failure_class=draft.failure_class,
        component=draft.component,
        confirming_predictions=draft.confirming_predictions,
        refuting_predictions=draft.refuting_predictions,
        status=HypothesisStatus.PROPOSED,
        score=0.35,
        status_history=[
            HypothesisStatusChange(
                from_status=None,
                to_status=HypothesisStatus.PROPOSED,
                reason="Initial hypothesis proposed during HYPOTHESIZE phase.",
            )
        ],
    )


def transition_status(h: Hypothesis, new_status: HypothesisStatus, reason: str) -> None:
    if h.status == new_status:
        return
    h.status_history.append(
        HypothesisStatusChange(from_status=h.status, to_status=new_status, reason=reason)
    )
    h.status = new_status


def apply_assessment(
    h: Hypothesis,
    evidence_ids: list[str],
    assessment: HypothesisAssessment,
    is_challenge: bool = False,
) -> bool:
    """Update hypothesis score & status. Returns True if a contradiction reopened/revived investigation."""
    reopened = False
    for eid in evidence_ids:
        if any(link.evidence_id == eid for link in h.evidence_links):
            continue
        h.evidence_links.append(
            HypothesisEvidenceLink(
                evidence_id=eid,
                stance=assessment.stance,
                rationale=assessment.rationale,
            )
        )
        if assessment.stance == EvidenceStance.SUPPORTS:
            h.supporting_evidence_ids.append(eid)
            h.score = round(min(0.98, h.score + 0.18), 3)
        elif assessment.stance == EvidenceStance.CONTRADICTS:
            h.contradicting_evidence_ids.append(eid)
            h.score = round(max(0.02, h.score - 0.28), 3)
        else:
            h.neutral_evidence_ids.append(eid)

    if is_challenge:
        h.challenge_run = True
        h.challenge_survived = assessment.stance != EvidenceStance.CONTRADICTS and not assessment.refutes_hypothesis

    if assessment.stance == EvidenceStance.CONTRADICTS or assessment.refutes_hypothesis:
        if h.status in (HypothesisStatus.SUPPORTED, HypothesisStatus.CONFIRMED):
            transition_status(h, HypothesisStatus.REOPENED, f"Contradicted by evidence {evidence_ids}: {assessment.rationale}")
            reopened = True
        elif h.status != HypothesisStatus.REJECTED:
            transition_status(h, HypothesisStatus.REJECTED, f"Refuted by evidence {evidence_ids}: {assessment.rationale}")
    elif assessment.stance == EvidenceStance.SUPPORTS:
        if h.status == HypothesisStatus.REJECTED:
            transition_status(h, HypothesisStatus.REOPENED, f"Revived by new supporting evidence {evidence_ids}: {assessment.rationale}")
            reopened = True
        elif h.score >= 0.52:
            transition_status(h, HypothesisStatus.SUPPORTED, f"Supported by {evidence_ids}: {assessment.rationale}")
        elif h.status == HypothesisStatus.PROPOSED:
            transition_status(h, HypothesisStatus.TESTING, f"Testing with {evidence_ids}")

    return reopened
