import React, { useEffect, useMemo, useState } from "react";
import {
  ReactFlow,
  Background,
  Controls,
  type Node,
  type Edge,
  MarkerType,
} from "@xyflow/react";
import { api } from "../api/client";
import type { InvestigationGraph } from "../types/api";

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
      ROOT_CAUSE: { border: "#EF4444", bg: "#2B1215" },
      FIRST_AFFECTED: { border: "#F59E0B", bg: "#291E0F" },
      AFFECTED: { border: "#3B82F6", bg: "#121E33" },
      HEALTHY: { border: "#10B981", bg: "#0F241D" },
    };

    const rfNodes: Node[] = graph.nodes.map((n) => {
      const layerList = byLayer[n.layer] || [n];
      const idx = layerList.findIndex((x) => x.id === n.id);
      const st = statusStyle[n.status] || statusStyle.HEALTHY;
      return {
        id: n.id,
        position: { x: n.layer * 240, y: idx * 110 + 40 },
        data: {
          label: `${n.label}\n[${n.status}]`,
          raw: n,
        },
        style: {
          background: st.bg,
          color: "#E6EDF6",
          border: `2px solid ${st.border}`,
          borderRadius: 8,
          padding: 10,
          fontSize: 11,
          fontFamily: "JetBrains Mono, monospace",
          width: 190,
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
        stroke: e.is_causal_path ? "#EF4444" : "#334155",
        strokeWidth: e.is_causal_path ? 2.5 : 1.2,
      },
      labelStyle: { fill: "#94A3B8", fontSize: 10 },
      markerEnd: {
        type: MarkerType.ArrowClosed,
        color: e.is_causal_path ? "#EF4444" : "#334155",
      },
      data: e as unknown as Record<string, unknown>,
    }));

    return { nodes: rfNodes, edges: rfEdges };
  }, [graph]);

  if (!graph) return <div className="p-6 text-sm text-text-secondary">Loading dependency & causal graph...</div>;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold tracking-tight">Causal & Dependency Graph</h1>
          <p className="text-sm text-text-secondary">Click any node or edge to inspect its causal mechanism and cited evidence.</p>
        </div>
        <div className="flex items-center gap-3 text-xs font-mono">
          <span className="text-red-400">■ ROOT_CAUSE</span>
          <span className="text-amber-400">■ FIRST_AFFECTED</span>
          <span className="text-blue-400">■ AFFECTED</span>
          <span className="text-emerald-400">■ HEALTHY</span>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-4 gap-4">
        <div className="lg:col-span-3 h-[500px] bg-bg-surface border border-border-subtle rounded-lg overflow-hidden">
          <ReactFlow
            nodes={nodes}
            edges={edges}
            fitView
            onNodeClick={(_, node) => {
              const raw = node.data.raw as InvestigationGraph["nodes"][0];
              setSelectedInfo({
                title: `Node: ${raw.label} (${raw.status})`,
                detail: `Component ID: ${raw.id} • Type: ${raw.component_type} • Layer: ${raw.layer}`,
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
            <Background color="#1E2634" gap={20} />
            <Controls />
          </ReactFlow>
        </div>

        <div className="bg-bg-surface border border-border-subtle rounded-lg p-4 space-y-3">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-text-secondary">Selection Details</h2>
          {!selectedInfo ? (
            <p className="text-xs text-text-muted">Click a node or edge on the graph to inspect details.</p>
          ) : (
            <div className="space-y-2 text-xs">
              <div className="font-mono font-semibold text-text-primary">{selectedInfo.title}</div>
              <div className="text-text-secondary">{selectedInfo.detail}</div>
              <div className="pt-2">
                <div className="text-text-muted mb-1">Cited Evidence:</div>
                <div className="flex flex-wrap gap-1">
                  {selectedInfo.evidenceIds.map((eid) => (
                    <button
                      key={eid}
                      onClick={() => onJumpEvidence(eid)}
                      className="px-2 py-0.5 font-mono rounded bg-accent/15 text-accent hover:bg-accent/25"
                    >
                      {eid}
                    </button>
                  ))}
                  {selectedInfo.evidenceIds.length === 0 && <span className="text-text-muted">None</span>}
                </div>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
