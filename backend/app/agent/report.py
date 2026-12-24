from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import networkx as nx

from app.models.common import HypothesisStatus, Severity, TriageClassification, Verdict
from app.models.evidence import Evidence
from app.models.hypothesis import Hypothesis
from app.models.investigation import GraphEdge, GraphNode, InvestigationGraph
from app.models.report import (
    CausalLink,
    Claim,
    ConfidenceBreakdown,
    DiagnosticReport,
    MissingEvidenceItem,
    RejectedHypothesisSummary,
    SeverityRuleFired,
    TimelineEntry,
)


def load_dependency_graph(bundle_dir: Path) -> tuple[nx.DiGraph, dict[str, Any]]:
    deps_path = bundle_dir / "dependencies.json"
    if not deps_path.exists():
        return nx.DiGraph(), {"nodes": [], "edges": []}
    deps = json.loads(deps_path.read_text(encoding="utf-8"))
    g = nx.DiGraph()
    for n in deps.get("nodes", []):
        g.add_node(n["id"], **n)
    for e in deps.get("edges", []):
        g.add_edge(e["source"], e["target"], relationship=e.get("relationship", "feeds"))
    return g, deps


def compute_blast_radius(dep_graph: nx.DiGraph, root_components: list[str]) -> list[str]:
    affected: set[str] = set()
    for comp in root_components:
        if comp in dep_graph:
            affected.add(comp)
            affected.update(nx.descendants(dep_graph, comp))
    return sorted(affected)


def build_investigation_graph(
    investigation_id: str,
    bundle_dir: Path,
    report: DiagnosticReport | None,
    first_affected_component: str | None,
) -> InvestigationGraph:
    dep_graph, deps = load_dependency_graph(bundle_dir)
    causal_edges: set[tuple[str, str]] = set()
    edge_evidence: dict[tuple[str, str], tuple[list[str], str]] = {}
    root_components: set[str] = set()
    blast_set: set[str] = set()

    if report:
        blast_set.update(report.blast_radius)
        for link in report.causal_chain:
            if len(link.dependency_path) >= 2:
                for i in range(len(link.dependency_path) - 1):
                    pair = (link.dependency_path[i], link.dependency_path[i + 1])
                    causal_edges.add(pair)
                    edge_evidence[pair] = (link.evidence_ids, link.mechanism)
            else:
                pair = (link.source_component, link.target_component)
                causal_edges.add(pair)
                edge_evidence[pair] = (link.evidence_ids, link.mechanism)
        if report.causal_chain:
            root_components.add(report.causal_chain[0].source_component)

    nodes: list[GraphNode] = []
    for n in deps.get("nodes", []):
        nid = n["id"]
        if nid in root_components:
            status = "ROOT_CAUSE"
        elif nid == first_affected_component:
            status = "FIRST_AFFECTED"
        elif nid in blast_set:
            status = "AFFECTED"
        else:
            status = "HEALTHY"
        nodes.append(
            GraphNode(
                id=nid,
                label=n.get("label", nid),
                layer=int(n.get("layer", 0)),
                component_type=n.get("type", "service"),
                status=status,
            )
        )

    edges: list[GraphEdge] = []
    for idx, e in enumerate(deps.get("edges", []), start=1):
        pair = (e["source"], e["target"])
        ev_ids, mech = edge_evidence.get(pair, ([], ""))
        edges.append(
            GraphEdge(
                id=f"edge-{idx}",
                source=e["source"],
                target=e["target"],
                relationship=e.get("relationship", "feeds"),
                is_causal_path=pair in causal_edges,
                evidence_ids=ev_ids,
                mechanism=mech,
            )
        )

    return InvestigationGraph(investigation_id=investigation_id, nodes=nodes, edges=edges)


def build_timeline(evidence_list: list[Evidence]) -> list[TimelineEntry]:
    entries: list[TimelineEntry] = []
    for ev in evidence_list:
        if ev.event_timestamp:
            first_line = ev.redacted_content.splitlines()[0][:140] if ev.redacted_content else ev.source_type
            entries.append(
                TimelineEntry(
                    timestamp=ev.event_timestamp,
                    component=ev.source_type,
                    event=first_line,
                    evidence_id=ev.id,
                )
            )
    entries.sort(key=lambda x: x.timestamp)
    return entries


def determine_verdict(
    classification: TriageClassification,
    verified_claims: list[Claim],
    hypotheses: list[Hypothesis],
    budget_exhausted: bool,
) -> Verdict:
    if classification == TriageClassification.FALSE_ALARM and any(c.verified for c in verified_claims):
        return Verdict.FALSE_ALARM

    confirmed_hyps = [h for h in hypotheses if h.status in (HypothesisStatus.CONFIRMED, HypothesisStatus.SUPPORTED)]
    survived_challenge = any(h.challenge_run and h.challenge_survived for h in confirmed_hyps)
    has_verified = any(c.verified for c in verified_claims)

    if not has_verified:
        return Verdict.UNCONFIRMED
    if budget_exhausted and not survived_challenge:
        return Verdict.UNCONFIRMED
    if survived_challenge and confirmed_hyps:
        return Verdict.CONFIRMED
    if confirmed_hyps:
        return Verdict.PROBABLE
    return Verdict.UNCONFIRMED


def render_report_markdown(report: DiagnosticReport) -> str:
    lines = [
        f"# Diagnostic Report — Investigation `{report.investigation_id}`",
        "",
        f"- **Incident:** `{report.incident_id}`",
        f"- **Classification:** `{report.classification.value}`",
        f"- **Severity:** `{report.severity.value}`",
        f"- **First Affected Component:** `{report.first_affected_component}`",
        f"- **Verdict:** `{report.verdict.value}`",
        f"- **Confidence (Heuristic):** `{report.confidence.level.value}` ({report.confidence.score:.2f}) — _{report.confidence.note}_",
        f"- **Simulated Data:** `{report.simulated}`",
        "",
        "## Root Causes",
    ]
    for c in report.root_causes:
        ev = ", ".join(c.evidence_ids) if c.evidence_ids else "NONE"
        lines.append(f"- **[{c.verification_status}]** {c.statement} _(Evidence: {ev})_")

    lines.extend(["", "## Symptom vs Actual Cause", report.symptom_vs_actual_cause, "", "## Causal Chain"])
    for l in report.causal_chain:
        ev = ", ".join(l.evidence_ids) if l.evidence_ids else "NONE"
        lines.append(f"- `{l.source_component}` -> `{l.target_component}`: {l.mechanism} _(Verified: {l.verified}; Evidence: {ev})_")

    lines.extend(["", "## Blast Radius", ", ".join(f"`{b}`" for b in report.blast_radius) or "None"])

    if report.rejected_hypotheses:
        lines.extend(["", "## Rejected Hypotheses"])
        for r in report.rejected_hypotheses:
            lines.append(f"- `{r.hypothesis_id}` ({r.failure_class}): {r.statement} — **Reason:** {r.reason}")

    if report.missing_evidence:
        lines.extend(["", "## Missing Evidence"])
        for m in report.missing_evidence:
            lines.append(f"- {m.description} — _How to obtain:_ {m.how_to_obtain}")

    lines.extend(["", "## Suggested Next Checks (Human Advice Only — No Execution)"])
    for s in report.suggested_next_checks:
        lines.append(f"- {s}")

    return "\n".join(lines)
