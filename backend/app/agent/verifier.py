from __future__ import annotations

import json
import re
from datetime import datetime
from typing import Any

import networkx as nx

from app.agent.llm_schemas import ClaimAuditOutput
from app.llm.client import LLMClient
from app.llm.prompts import CLAIM_AUDIT_SYSTEM_PROMPT
from app.models.common import ConfidenceLevel, HypothesisStatus
from app.models.evidence import Evidence
from app.models.hypothesis import Hypothesis
from app.models.report import CausalLink, Claim, ConfidenceBreakdown
from app.safety import isolate_untrusted_data


_COMMIT_RE = re.compile(r"\b[0-9a-f]{7,40}\b")
_FILE_RE = re.compile(r"\b(?:logs|configs|schemas|sql|git_diffs|source_samples)/[A-Za-z0-9_./-]+\b")


def _parse_iso(ts: str | None) -> datetime | None:
    if not ts:
        return None
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except ValueError:
        return None


def verify_claims_deterministically(
    claims: list[Claim],
    evidence_map: dict[str, Evidence],
) -> list[Claim]:
    """Verify every claim cites existing evidence IDs and that referenced commits/files/values appear in cited evidence."""
    verified_claims: list[Claim] = []
    for claim in claims:
        notes: list[str] = []
        valid_ids = [eid for eid in claim.evidence_ids if eid in evidence_map]
        missing_ids = [eid for eid in claim.evidence_ids if eid not in evidence_map]

        if missing_ids:
            notes.append(f"Removed non-existent evidence IDs: {missing_ids}")

        if not valid_ids:
            claim.evidence_ids = []
            claim.verified = False
            claim.verification_status = "UNVERIFIED"
            notes.append("Claim has no valid evidence citations.")
            claim.verification_notes = notes
            verified_claims.append(claim)
            continue

        combined_evidence = "\n".join(
            f"{evidence_map[eid].source_reference}\n{evidence_map[eid].redacted_content}"
            for eid in valid_ids
        ).lower()

        # Check commit hashes mentioned in claim statement
        mismatch = False
        for commit in _COMMIT_RE.findall(claim.statement):
            if commit.lower() not in combined_evidence:
                notes.append(f"Cited commit '{commit}' not found in referenced evidence.")
                mismatch = True

        # Check file paths mentioned in claim statement
        for fpath in _FILE_RE.findall(claim.statement):
            if fpath.lower() not in combined_evidence:
                notes.append(f"Cited file '{fpath}' not found in referenced evidence.")
                mismatch = True

        claim.evidence_ids = valid_ids
        if mismatch:
            claim.verified = False
            claim.verification_status = "UNVERIFIED"
        else:
            claim.verified = True
            claim.verification_status = "VERIFIED"
            notes.append(f"Verified against {len(valid_ids)} stored evidence record(s).")

        claim.verification_notes = notes
        verified_claims.append(claim)

    return verified_claims


def audit_claims_with_llm(
    llm: LLMClient,
    claims: list[Claim],
    evidence_map: dict[str, Evidence],
) -> tuple[list[Claim], int]:
    """Secondary LLM check: can ONLY downgrade a claim to UNVERIFIED/DOWNGRADED, never upgrade."""
    if not claims:
        return claims, 0

    payload_claims = []
    for c in claims:
        ev_blocks = [
            isolate_untrusted_data(evidence_map[eid].source_type, evidence_map[eid].redacted_content[:1200], eid)
            for eid in c.evidence_ids
            if eid in evidence_map
        ]
        payload_claims.append({"claim_id": c.id, "statement": c.statement, "evidence": ev_blocks})

    user_prompt = f"Audit each claim against its cited evidence:\n{json.dumps(payload_claims, indent=2)}"
    audit_out, tokens = llm.complete_structured(
        CLAIM_AUDIT_SYSTEM_PROMPT, user_prompt, ClaimAuditOutput, step_name="claim_audit"
    )
    audit_by_id = {a.claim_id: a for a in audit_out.audits}

    for c in claims:
        a = audit_by_id.get(c.id)
        if a and not a.supported:
            # Downgrade only — never upgrade
            c.verified = False
            c.verification_status = "DOWNGRADED"
            c.verification_notes.append(f"Secondary LLM audit downgraded claim: {a.reason}")

    return claims, tokens


def verify_causal_chain(
    links: list[CausalLink],
    evidence_map: dict[str, Evidence],
    dep_graph: nx.DiGraph,
) -> list[CausalLink]:
    """Require valid evidence, correct time order (source <= target), AND a dependency path (or direct mechanism)."""
    verified_links: list[CausalLink] = []
    for link in links:
        valid_ids = [eid for eid in link.evidence_ids if eid in evidence_map]
        link.evidence_ids = valid_ids

        t_src = _parse_iso(link.source_timestamp)
        t_tgt = _parse_iso(link.target_timestamp)
        time_ok = True
        if t_src and t_tgt and t_src > t_tgt:
            time_ok = False

        path: list[str] = []
        path_ok = False
        if link.source_component == link.target_component:
            path = [link.source_component]
            path_ok = True
        elif link.source_component in dep_graph and link.target_component in dep_graph:
            try:
                path = nx.shortest_path(dep_graph, link.source_component, link.target_component)
                path_ok = True
            except nx.NetworkXNoPath:
                path_ok = False

        link.dependency_path = path
        if valid_ids and time_ok and path_ok:
            link.verified = True
            link.verification_note = f"Verified: time order OK and dependency path {' -> '.join(path)}."
        else:
            reasons = []
            if not valid_ids:
                reasons.append("missing valid evidence_ids")
            if not time_ok:
                reasons.append("timestamp order violated (source > target)")
            if not path_ok:
                reasons.append("no dependency path in platform graph")
            link.verified = False
            link.verification_note = "Unverified causal link: " + ", ".join(reasons)

        verified_links.append(link)
    return verified_links


def compute_confidence(
    claims: list[Claim],
    hypotheses: list[Hypothesis],
    evidence_map: dict[str, Evidence],
    causal_links: list[CausalLink],
    missing_evidence_count: int,
    budget_exhausted: bool,
) -> ConfidenceBreakdown:
    """Deterministic heuristic confidence score (not a calibrated probability)."""
    verified_claims = [c for c in claims if c.verified]
    cited_ids = {eid for c in verified_claims for eid in c.evidence_ids}
    independent_sources = len({evidence_map[eid].source_type for eid in cited_ids if eid in evidence_map})
    direct_mechanism = any(l.verified for l in causal_links) or len(verified_claims) > 0

    contradictions = sum(len(h.contradicting_evidence_ids) for h in hypotheses if h.status in (HypothesisStatus.CONFIRMED, HypothesisStatus.SUPPORTED))
    alternatives_ruled_out = sum(1 for h in hypotheses if h.status == HypothesisStatus.REJECTED)
    refutation_survived = sum(1 for h in hypotheses if h.challenge_run and h.challenge_survived)

    score = 0.15
    factors: list[str] = []

    if independent_sources >= 3:
        score += 0.25
        factors.append(f"+0.25: {independent_sources} independent evidence sources")
    elif independent_sources >= 1:
        score += 0.12
        factors.append(f"+0.12: {independent_sources} evidence source(s)")

    if direct_mechanism and verified_claims:
        score += 0.25
        factors.append("+0.25: Verified causal mechanism and claim citations")

    if alternatives_ruled_out >= 1:
        bonus = min(0.15, 0.075 * alternatives_ruled_out)
        score += bonus
        factors.append(f"+{bonus:.2f}: {alternatives_ruled_out} alternative hypothesis(es) ruled out")

    if refutation_survived >= 1:
        score += 0.15
        factors.append(f"+0.15: Survived {refutation_survived} adversarial refutation check(s)")

    if contradictions > 0:
        penalty = min(0.25, 0.15 * contradictions)
        score -= penalty
        factors.append(f"-{penalty:.2f}: {contradictions} unresolved contradiction(s)")

    if missing_evidence_count > 0:
        penalty = min(0.20, 0.08 * missing_evidence_count)
        score -= penalty
        factors.append(f"-{penalty:.2f}: {missing_evidence_count} missing evidence item(s)")

    if budget_exhausted:
        score -= 0.15
        factors.append("-0.15: Investigation budget exhausted")

    if not verified_claims:
        score = min(score, 0.25)
        factors.append("Capped <= 0.25: No verified root-cause claims")

    score = round(max(0.0, min(1.0, score)), 3)

    if score >= 0.78 and verified_claims and refutation_survived >= 1:
        level = ConfidenceLevel.HIGH
    elif score >= 0.52 and verified_claims:
        level = ConfidenceLevel.MEDIUM
    elif score >= 0.28:
        level = ConfidenceLevel.LOW
    else:
        level = ConfidenceLevel.INSUFFICIENT

    return ConfidenceBreakdown(
        level=level,
        score=score,
        independent_sources_count=independent_sources,
        direct_mechanism_found=direct_mechanism,
        contradictions_count=contradictions,
        alternatives_ruled_out=alternatives_ruled_out,
        refutation_checks_survived=refutation_survived,
        missing_data_penalties=missing_evidence_count,
        factors=factors,
    )
