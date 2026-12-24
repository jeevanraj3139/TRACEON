import React, { useEffect, useState } from "react";
import { Terminal } from "lucide-react";
import { api } from "../api/client";
import type { ToolCall, TraceEvent } from "../types/api";
import { EmptyState, PageHeader, Panel, SectionLabel } from "../components/ui";

interface Props {
  investigationId: string;
  onJumpEvidence: (evidenceId: string) => void;
}

export function TracePage({ investigationId, onJumpEvidence }: Props) {
  const [toolCalls, setToolCalls] = useState<ToolCall[]>([]);
  const [events, setEvents] = useState<TraceEvent[]>([]);

  useEffect(() => {
    api.getTrace(investigationId).then((res) => {
      setToolCalls(res.tool_calls);
      setEvents(res.events);
    });
  }, [investigationId]);

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="EXECUTION AUDIT LOG"
        title="Reasoning & Tool Trace"
        subtitle={`Ordered read-only tool calls, state transitions, durations, and produced evidence for ${investigationId}.`}
      />

      {toolCalls.length === 0 && events.length === 0 ? (
        <EmptyState
          icon={<Terminal className="w-7 h-7" />}
          title="No trace events recorded yet"
          description="Tool calls and agent routing events will appear here during execution."
        />
      ) : (
        <div className="space-y-5">
          {toolCalls.length > 0 && (
            <div className="space-y-3">
              <SectionLabel>Read-Only Tool Dispatches ({toolCalls.length})</SectionLabel>
              {toolCalls.map((tc) => (
                <Panel key={tc.id} className="p-4 space-y-2.5">
                  <div className="flex flex-wrap items-center justify-between gap-2 font-mono text-xs">
                    <div className="flex flex-wrap items-center gap-2">
                      <Terminal className="w-3.5 h-3.5 text-accent" />
                      <span className="font-semibold text-text-primary">
                        #{tc.sequence} {tc.tool_name}
                      </span>
                      <span className="px-2 py-0.5 text-[10px] uppercase rounded bg-bg-elevated border border-border-subtle text-text-secondary">
                        {tc.status}
                      </span>
                      {tc.hypothesis_id && (
                        <span className="px-2 py-0.5 text-[10px] rounded bg-accent/12 text-accent border border-accent/25">
                          Tests {tc.hypothesis_id}
                        </span>
                      )}
                    </div>
                    <span className="text-[11px] text-text-muted tabular-nums">
                      {tc.duration_ms}ms · {new Date(tc.created_at).toLocaleTimeString()}
                    </span>
                  </div>

                  <div className="text-xs text-text-primary leading-relaxed">{tc.reason}</div>
                  <div className="text-[11px] font-mono text-text-secondary bg-bg-canvas p-2.5 rounded border border-border-subtle overflow-x-auto">
                    args={JSON.stringify(tc.arguments)} → {tc.result_summary}
                  </div>

                  {tc.evidence_ids.length > 0 && (
                    <div className="flex flex-wrap gap-1.5">
                      {tc.evidence_ids.map((eid) => (
                        <button
                          key={eid}
                          onClick={() => onJumpEvidence(eid)}
                          className="px-2 py-0.5 text-[11px] font-mono rounded bg-accent/12 text-accent border border-accent/25 hover:bg-accent/20"
                        >
                          {eid}
                        </button>
                      ))}
                    </div>
                  )}
                </Panel>
              ))}
            </div>
          )}

          {events.length > 0 && (
            <Panel className="p-4 space-y-2.5">
              <SectionLabel>State & Routing Events ({events.length})</SectionLabel>
              <div className="space-y-1.5 font-mono text-[11px] max-h-80 overflow-y-auto pr-1">
                {events.map((ev) => (
                  <div key={ev.id} className="flex flex-wrap items-baseline justify-between gap-2 p-2 bg-bg-canvas border border-border-subtle rounded">
                    <div>
                      <span className="text-accent">#{ev.sequence}</span>{" "}
                      <span className="text-text-muted">[{ev.state}]</span>{" "}
                      <span className="text-text-primary">{ev.event_type}</span> —{" "}
                      <span className="text-text-secondary">{ev.message}</span>
                    </div>
                    <span className="text-text-muted">{new Date(ev.timestamp).toLocaleTimeString()}</span>
                  </div>
                ))}
              </div>
            </Panel>
          )}
        </div>
      )}
    </div>
  );
}
