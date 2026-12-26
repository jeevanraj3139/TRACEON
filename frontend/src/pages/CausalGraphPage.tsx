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
      ROOT_CAUSE: { border: "#e5484d", bg: "#221819" },
      FIRST_AFFECTED: { border: "#e5a93c", bg: "#221d15" },
      AFFECTED: { border: "#2dd4bf", bg: "#16201f" },
      HEALTHY: { border: "rgba(237,237,237,0.14)", bg: "#19191b" },
    };

    const rfNodes: Node[] = graph.nodes.map((n) => {
      const layerList = byLayer[n.layer] || [n];
      const idx = layerList.findIndex((x) => x.id === n.id);
      const st = statusStyle[n.status] || statusStyle.HEALTHY;
      return {
        id: n.id,
        position: { x: n.layer * 256, y: idx * 116 + 40 },
        data: {
          label: `${n.label}\n${n.status}`,
          raw: n,
        },
        style: {
          background: st.bg,
          color: "#ededed",
          border: `1.5px solid ${st.border}`,
          borderRadius: 10,
          padding: 12,
          fontSize: 12,
          fontFamily: "JetBrains Mono, monospace",
          width: 204,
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
        stroke: e.is_causal_path ? "#2dd4bf" : "rgba(237,237,237,0.2)",
        strokeWidth: e.is_causal_path ? 2 : 1.25,
      },
      labelStyle: { fill: "#a1a1a6", fontSize: 10, fontFamily: "JetBrains Mono, monospace" },
      labelBgStyle: { fill: "#19191b", fillOpacity: 0.92 },
      labelBgPadding: [4, 2] as [number, number],
      labelBgBorderRadius: 4,
      markerEnd: {
        type: MarkerType.ArrowClosed,
        color: e.is_causal_path ? "#2dd4bf" : "rgba(237,237,237,0.25)",
      },
      data: e as unknown as Record<string, unknown>,
    }));

    return { nodes: rfNodes, edges: rfEdges };
  }, [graph]);

  if (!graph) {
    return (
      <div className="space-y-6">
        <PageHeader title="Causal Graph" subtitle="Loading dependency topology" />
        <LoadingSkeleton rows={3} />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Dependency & blast radius"
        title="Causal Graph"
        subtitle="NetworkX-derived topology and verified causal propagation path. Select a node or edge to inspect cited evidence."
        actions={
          <div className="flex flex-wrap items-center gap-4 text-xs text-text-secondary">
            <span className="inline-flex items-center gap-1.5">
              <span className="w-2 h-2 rounded-full bg-status-critical" /> Root cause
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="w-2 h-2 rounded-full bg-status-warning" /> First affected
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="w-2 h-2 rounded-full bg-accent" /> Affected
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="w-2 h-2 rounded-full bg-text-muted" /> Healthy
            </span>
          </div>
        }
      />

      <div className="grid grid-cols-1 lg:grid-cols-4 gap-4">
        <Panel className="lg:col-span-3 h-[540px] overflow-hidden bg-bg-surface">
          <ReactFlow
            nodes={nodes}
            edges={edges}
            fitView
            onNodeClick={(_, node) => {
              const raw = node.data.raw as InvestigationGraph["nodes"][0];
              setSelectedInfo({
                title: `${raw.label} · ${raw.status}`,
                detail: `Component ID: ${raw.id} · Type: ${raw.component_type} · Layer: ${raw.layer}`,
                evidenceIds: raw.evidence_ids,
              });
            }}
            onEdgeClick={(_, edge) => {
              const raw = edge.data as unknown as InvestigationGraph["edges"][0];
              setSelectedInfo({
                title: `${raw.source} → ${raw.target}`,
                detail: raw.mechanism || `Relationship: ${raw.relationship}`,
                evidenceIds: raw.evidence_ids || [],
              });
            }}
          >
            <Background color="rgba(237,237,237,0.06)" gap={24} />
            <Controls />
          </ReactFlow>
        </Panel>

        <Panel className="p-5 space-y-4">
          <SectionLabel>Selection details</SectionLabel>
          {!selectedInfo ? (
            <p className="text-xs text-text-muted leading-relaxed">
              Click any component node or causal edge on the graph to inspect its mechanism and cited evidence.
            </p>
          ) : (
            <div className="space-y-4 text-xs">
              <div className="font-mono font-medium text-text-primary leading-relaxed">{selectedInfo.title}</div>
              <div className="text-text-secondary leading-relaxed">{selectedInfo.detail}</div>
              <div className="pt-3 border-t border-border-subtle">
                <SectionLabel className="mb-2">Cited evidence</SectionLabel>
                <div className="flex flex-wrap gap-1.5">
                  {selectedInfo.evidenceIds.map((eid) => (
                    <button
                      key={eid}
                      onClick={() => onJumpEvidence(eid)}
                      className="px-2 py-0.5 font-mono text-[11px] rounded-md bg-accent/10 text-accent border border-accent/25 hover:bg-accent/20 transition-colors"
                    >
                      {eid}
                    </button>
                  ))}
                  {selectedInfo.evidenceIds.length === 0 && (
                    <span className="text-text-muted font-mono">None</span>
                  )}
                </div>
              </div>
            </div>
          )}
        </Panel>
      </div>
    </div>
  );
}
