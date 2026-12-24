import React, { useEffect, useMemo, useState } from "react";
import { ReactFlow, Background, Controls, type Node, type Edge, MarkerType } from "@xyflow/react";
import { api } from "../api/client";
import type { InvestigationGraph } from "../types/api";
import { LoadingSkeleton, PageHeader, Panel, SectionLabel } from "../components/ui";

interface Props {
  investigationId: string;
  onJumpEvidence: (evidenceId: string) => void;
}

export function CausalGraphPage({ investigationId, onJumpEvidence }: Props) {
  const [graph, setGraph] = useState<InvestigationGraph | null>(null);
  const [selectedInfo, setSelectedInfo] = useState<{ title: string; detail: string; evidenceIds: string[] } | null>(null);

  useEffect(() => {
    api.getGraph(investigationId).then(setGraph);
  }, [investigationId]);

  const { nodes, edges } = useMemo(() => {
    if (!graph) return { nodes: [] as Node[], edges: [] as Edge[] };

    const byLayer: Record<number, typeof graph.nodes> = {};
    for (const n of graph.nodes) {
      byLayer[n.layer] = byLayer[n.layer] || [];
      byLayer[n.layer].push(n);
    }

    const statusStyle: Record<string, { border: string; bg: string }> = {
      ROOT_CAUSE: { border: "#E05A5A", bg: "#1E1314" },
      FIRST_AFFECTED: { border: "#F59E0B", bg: "#1D1911" },
      AFFECTED: { border: "#B7E36B", bg: "#171D14" },
      HEALTHY: { border: "#28302A", bg: "#151A17" },
    };

    const rfNodes: Node[] = graph.nodes.map((n) => {
      const layerList = byLayer[n.layer] || [n];
      const idx = layerList.findIndex((x) => x.id === n.id);
      const st = statusStyle[n.status] || statusStyle.HEALTHY;
      return {
        id: n.id,
        position: { x: n.layer * 250, y: idx * 115 + 40 },
        data: {
          label: `${n.label}\n[${n.status}]`,
          raw: n,
        },
        style: {
          background: st.bg,
          color: "#E8EDE8",
          border: `1.5px solid ${st.border}`,
          borderRadius: 4,
          padding: 10,
          fontSize: 11,
          fontFamily: "JetBrains Mono, monospace",
          width: 196,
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
      style: {
        stroke: e.is_causal_path ? "#B7E36B" : "#343F37",
        strokeWidth: e.is_causal_path ? 2 : 1.2,
      },
      labelStyle: { fill: "#929B93", fontSize: 10, fontFamily: "JetBrains Mono, monospace" },
      markerEnd: {
        type: MarkerType.ArrowClosed,
        color: e.is_causal_path ? "#B7E36B" : "#343F37",
      },
      data: e as unknown as Record<string, unknown>,
    }));

    return { nodes: rfNodes, edges: rfEdges };
  }, [graph]);

  if (!graph) {
    return (
      <div className="space-y-6">
        <PageHeader eyebrow="DEPENDENCY & BLAST RADIUS" title="Causal Graph" />
        <LoadingSkeleton rows={3} />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="DEPENDENCY & BLAST RADIUS"
        title="Causal Graph"
        subtitle="NetworkX-derived dependency topology and verified causal propagation path. Click any node or edge to inspect cited evidence."
        actions={
          <div className="flex flex-wrap items-center gap-3 text-[11px] font-mono">
            <span className="text-red-400">■ ROOT_CAUSE</span>
            <span className="text-amber-400">■ FIRST_AFFECTED</span>
            <span className="text-accent">■ AFFECTED</span>
            <span className="text-text-muted">■ HEALTHY</span>
          </div>
        }
      />

      <div className="grid grid-cols-1 lg:grid-cols-4 gap-4">
        <Panel className="lg:col-span-3 h-[520px] overflow-hidden">
          <ReactFlow
            nodes={nodes}
            edges={edges}
            fitView
            onNodeClick={(_, node) => {
              const raw = node.data.raw as InvestigationGraph["nodes"][0];
              setSelectedInfo({
                title: `Node: ${raw.label} (${raw.status})`,
                detail: `Component ID: ${raw.id} · Type: ${raw.component_type} · Layer: ${raw.layer}`,
                evidenceIds: raw.evidence_ids,
              });
            }}
            onEdgeClick={(_, edge) => {
              const raw = edge.data as unknown as InvestigationGraph["edges"][0];
              setSelectedInfo({
                title: `Edge: ${raw.source} → ${raw.target}`,
                detail: raw.mechanism || `Relationship: ${raw.relationship}`,
                evidenceIds: raw.evidence_ids || [],
              });
            }}
          >
            <Background color="#28302A" gap={24} />
            <Controls />
          </ReactFlow>
        </Panel>

        <Panel className="p-4 space-y-3">
          <SectionLabel>Selection Details</SectionLabel>
          {!selectedInfo ? (
            <p className="text-xs text-text-muted leading-relaxed">
              Select a component node or causal edge on the canvas to inspect its mechanism and cited evidence.
            </p>
          ) : (
            <div className="space-y-3 text-xs">
              <div className="font-mono font-semibold text-accent">{selectedInfo.title}</div>
              <div className="text-text-secondary leading-relaxed">{selectedInfo.detail}</div>
              <div className="pt-2 border-t border-border-subtle">
                <SectionLabel className="mb-1.5">Cited Evidence</SectionLabel>
                <div className="flex flex-wrap gap-1">
                  {selectedInfo.evidenceIds.map((eid) => (
                    <button
                      key={eid}
                      onClick={() => onJumpEvidence(eid)}
                      className="px-2 py-0.5 font-mono text-[11px] rounded bg-accent/12 text-accent border border-accent/25 hover:bg-accent/20"
                    >
                      {eid}
                    </button>
                  ))}
                  {selectedInfo.evidenceIds.length === 0 && <span className="text-text-muted font-mono">None</span>}
                </div>
              </div>
            </div>
          )}
        </Panel>
      </div>
    </div>
  );
}
