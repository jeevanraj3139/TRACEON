import React, { useEffect, useMemo, useState } from "react";
import { ReactFlow, Background, Controls, type Node, type Edge, MarkerType } from "@xyflow/react";
import { api } from "../api/client";
import type { InvestigationGraph, RemediationRecommendation } from "../types/api";
import { EmptyState, LoadingSkeleton, PageHeader, Panel, SectionLabel } from "../components/ui";

interface Props {
  investigationId: string;
  onJumpEvidence: (evidenceId: string) => void;
}

export function ImpactRiskPage({ investigationId, onJumpEvidence }: Props) {
  const [rec, setRec] = useState<RemediationRecommendation | null>(null);
  const [graph, setGraph] = useState<InvestigationGraph | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    Promise.all([
      api.getRecommendations(investigationId).catch(() => []),
      api.getGraph(investigationId).catch(() => null),
    ])
      .then(([recs, g]) => {
        setRec(recs[0] || null);
        setGraph(g);
      })
      .finally(() => setLoading(false));
  }, [investigationId]);

  const { nodes, edges } = useMemo(() => {
    if (!graph) return { nodes: [] as Node[], edges: [] as Edge[] };
    const byLayer: Record<number, typeof graph.nodes> = {};
    for (const n of graph.nodes) {
      byLayer[n.layer] = byLayer[n.layer] || [];
      byLayer[n.layer].push(n);
    }
    const directSet = new Set(rec?.impact_assessment.directly_affected_components || []);
    const downSet = new Set([
      ...(rec?.impact_assessment.downstream_pipelines || []),
      ...(rec?.impact_assessment.dependent_services || []),
      ...(rec?.impact_assessment.affected_data_products || []),
    ]);

    const rfNodes: Node[] = graph.nodes.map((n) => {
      const layerList = byLayer[n.layer] || [n];
      const idx = layerList.findIndex((x) => x.id === n.id);
      const isRoot = n.status === "ROOT_CAUSE";
      const isDirect = directSet.has(n.id) || n.status === "FIRST_AFFECTED";
      const isDown = downSet.has(n.id) || n.status === "AFFECTED";
      const border = isRoot ? "#e5484d" : isDirect ? "#e5a93c" : isDown ? "#2dd4bf" : "rgba(237,237,237,0.14)";
      const bg = isRoot ? "#221819" : isDirect ? "#221d15" : isDown ? "#16201f" : "#19191b";
      return {
        id: n.id,
        position: { x: n.layer * 244, y: idx * 108 + 30 },
        data: { label: `${n.label}\n${isRoot ? "ROOT" : isDirect ? "DIRECT" : isDown ? "DOWNSTREAM" : "UNVERIFIED"}` },
        style: {
          background: bg,
          color: "#ededed",
          border: `1.5px solid ${border}`,
          borderRadius: 10,
          padding: 10,
          fontSize: 11,
          fontFamily: "JetBrains Mono, monospace",
          width: 192,
          whiteSpace: "pre-line" as const,
        },
      };
    });

    const rfEdges: Edge[] = graph.edges.map((e) => ({
      id: e.id,
      source: e.source,
      target: e.target,
      label: e.relationship,
      animated: e.is_causal_path,
      style: { stroke: e.is_causal_path ? "#2dd4bf" : "rgba(237,237,237,0.2)", strokeWidth: e.is_causal_path ? 2 : 1.2 },
      labelStyle: { fill: "#a1a1a6", fontSize: 10, fontFamily: "JetBrains Mono, monospace" },
      labelBgStyle: { fill: "#19191b", fillOpacity: 0.92 },
      markerEnd: { type: MarkerType.ArrowClosed, color: e.is_causal_path ? "#2dd4bf" : "rgba(237,237,237,0.25)" },
    }));

    return { nodes: rfNodes, edges: rfEdges };
  }, [graph, rec]);

  if (loading) {
    return (
      <div className="space-y-6">
        <PageHeader title="Impact & Risk" subtitle="Loading blast radius and risk assessment" />
        <LoadingSkeleton rows={4} />
      </div>
    );
  }

  if (!rec) {
    return (
      <div className="space-y-6">
        <PageHeader eyebrow="Level 02 · Risk & blast radius" title="Impact & Risk" />
        <EmptyState
          title="No Level 02 impact or risk assessment yet"
          description="Open Remediation Studio and generate the Level 02 package first."
        />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Level 02 · Risk & blast radius"
        title="Impact & Risk"
        subtitle={rec.impact_assessment.summary || "Observed incident impact vs predicted remediation impact."}
        actions={
          <div className="flex flex-wrap items-center gap-4 text-xs text-text-secondary">
            <span className="inline-flex items-center gap-1.5"><span className="w-2 h-2 rounded-full bg-status-critical" /> Root</span>
            <span className="inline-flex items-center gap-1.5"><span className="w-2 h-2 rounded-full bg-status-warning" /> Direct</span>
            <span className="inline-flex items-center gap-1.5"><span className="w-2 h-2 rounded-full bg-accent" /> Downstream</span>
            <span className="inline-flex items-center gap-1.5"><span className="w-2 h-2 rounded-full bg-text-muted" /> Unverified</span>
          </div>
        }
      />

      {graph && (
        <Panel className="h-[420px] overflow-hidden bg-bg-surface">
          <ReactFlow nodes={nodes} edges={edges} fitView>
            <Background color="rgba(237,237,237,0.06)" gap={24} />
            <Controls />
          </ReactFlow>
        </Panel>
      )}

      {/* Impact Categories */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        {[
          { label: "Observed incident impact", items: rec.impact_assessment.observed_incident_impact },
          { label: "Predicted remediation impact", items: rec.impact_assessment.predicted_remediation_impact },
          { label: "Unknown / unverified impact", items: rec.impact_assessment.unknown_impact },
        ].map((grp) => (
          <Panel key={grp.label} className="p-5 space-y-3">
            <SectionLabel>{grp.label} ({grp.items.length})</SectionLabel>
            {grp.items.length === 0 ? (
              <p className="text-xs font-mono text-text-muted">None recorded.</p>
            ) : (
              <div className="space-y-2.5">
                {grp.items.map((it, i) => (
                  <div key={i} className="p-3 bg-bg-surface border border-border-subtle rounded-lg text-xs space-y-1.5">
                    <div className="font-mono text-text-primary">{it.component}</div>
                    <div className="text-text-secondary leading-relaxed">{it.description}</div>
                    {it.evidence_refs.length > 0 && (
                      <div className="flex flex-wrap gap-1">
                        {it.evidence_refs.map((eid) => (
                          <button
                            key={eid}
                            onClick={() => onJumpEvidence(eid)}
                            className="px-1.5 py-0.5 font-mono text-[10px] rounded bg-accent/10 text-accent border border-accent/25"
                          >
                            {eid}
                          </button>
                        ))}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </Panel>
        ))}
      </div>

      {/* Risk Assessment */}
      <Panel className="p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <SectionLabel>Risk assessment ({rec.risk_assessment.overall_risk_level})</SectionLabel>
          <span className="text-xs text-text-muted">{rec.risk_assessment.rationale}</span>
        </div>
        {rec.risk_assessment.risks.length === 0 ? (
          <p className="text-xs font-mono text-text-muted">No individual risk items recorded.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-border-subtle text-text-muted">
                <tr>
                  <th className="py-2.5 pr-3 font-medium">Category</th>
                  <th className="py-2.5 pr-3 font-medium">Description</th>
                  <th className="py-2.5 pr-3 font-medium">Severity</th>
                  <th className="py-2.5 pr-3 font-medium">Likelihood</th>
                  <th className="py-2.5 font-medium">Mitigation</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border-subtle">
                {rec.risk_assessment.risks.map((r) => (
                  <tr key={r.risk_id}>
                    <td className="py-3 pr-3 font-mono text-text-primary align-top">{r.category}</td>
                    <td className="py-3 pr-3 text-text-secondary align-top leading-relaxed">
                      <div>{r.description}</div>
                      {r.potential_consequence && <div className="text-text-muted mt-0.5">{r.potential_consequence}</div>}
                    </td>
                    <td className="py-3 pr-3 font-mono text-text-primary align-top">{r.severity}</td>
                    <td className="py-3 pr-3 font-mono text-text-secondary align-top">{r.likelihood}</td>
                    <td className="py-3 text-text-secondary align-top leading-relaxed">{r.mitigation || "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>
    </div>
  );
}

