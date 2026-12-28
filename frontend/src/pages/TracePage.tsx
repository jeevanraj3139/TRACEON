import React, { useEffect, useState } from "react";
import { Download, Terminal } from "lucide-react";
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
        eyebrow="Audit log"
        title="Reasoning Trace"
        subtitle={`Ordered read-only tool dispatches, routing events, durations, and produced evidence for ${investigationId}.`}
        actions={
          <div className="flex items-center gap-2">
            <a
              href={`/api/investigations/${investigationId}/trace/export?format=markdown`}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs bg-bg-elevated border border-border-subtle text-text-primary hover:border-border-strong transition-colors"
            >
              <Download className="w-3.5 h-3.5" strokeWidth={1.5} /> Markdown
            </a>
            <a
              href={`/api/investigations/${investigationId}/trace/export?format=json`}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs bg-bg-elevated border border-border-subtle text-text-primary hover:border-border-strong transition-colors"
            >
              <Download className="w-3.5 h-3.5" strokeWidth={1.5} /> JSON
            </a>
          </div>
        }
      />

      {toolCalls.length === 0 && events.length === 0 ? (
        <EmptyState
          icon={<Terminal className="w-6 h-6" strokeWidth={1.5} />}
          title="No trace events recorded yet"
          description="Tool calls and agent routing events appear here during execution."
        />
      ) : (
        <div className="space-y-6">
          {toolCalls.length > 0 && (
            <div className="space-y-3">
              <SectionLabel>Read-only tool dispatches ({toolCalls.length})</SectionLabel>
              {toolCalls.map((tc) => (
                <Panel key={tc.id} className="p-5 space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-2 font-mono text-xs">
                    <div className="flex flex-wrap items-center gap-2">
                      <Terminal className="w-3.5 h-3.5 text-text-muted" strokeWidth={1.5} />
                      <span className="font-medium text-text-primary">
                        #{tc.sequence} {tc.tool_name}
                      </span>
                      <span className="px-2 py-0.5 text-[11px] rounded-md bg-bg-elevated border border-border-subtle text-text-secondary">
                        {tc.status}
                      </span>
                      {tc.hypothesis_id && (
                        <span className="px-2 py-0.5 text-[11px] rounded-md bg-accent/10 text-accent border border-accent/25">
                          Tests {tc.hypothesis_id}
                        </span>
                      )}
                    </div>
                    <span className="text-[11px] text-text-muted tabular-nums">
                      {tc.duration_ms}ms · {new Date(tc.created_at).toLocaleTimeString()}
                    </span>
                  </div>

                  <div className="text-xs text-text-secondary leading-relaxed">{tc.reason}</div>
                  <div className="text-[11px] font-mono text-text-secondary bg-bg-surface p-3 rounded-lg border border-border-subtle overflow-x-auto">
                    args={JSON.stringify(tc.arguments)} → {tc.result_summary}
                  </div>

                  {tc.evidence_ids.length > 0 && (
                    <div className="flex flex-wrap gap-1.5">
                      {tc.evidence_ids.map((eid) => (
                        <button
                          key={eid}
                          onClick={() => onJumpEvidence(eid)}
                          className="px-2 py-0.5 text-[11px] font-mono rounded-md bg-accent/10 text-accent border border-accent/25 hover:bg-accent/20 transition-colors"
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
            <Panel className="p-5 space-y-3">
              <SectionLabel>State & routing events ({events.length})</SectionLabel>
              <div className="space-y-1.5 font-mono text-[11px] max-h-96 overflow-y-auto pr-1">
                {events.map((ev) => (
                  <div
                    key={ev.id}
                    className="flex flex-wrap items-baseline justify-between gap-2 px-3 py-2 bg-bg-surface border border-border-subtle rounded-lg"
                  >
                    <div>
                      <span className="text-accent">#{ev.sequence}</span>{" "}
                      <span className="text-text-muted">[{ev.state}]</span>{" "}
                      <span className="text-text-primary">{ev.event_type}</span> —{" "}
                      <span className="text-text-secondary">{ev.message}</span>
                    </div>
                    <span className="text-text-muted tabular-nums">
                      {new Date(ev.timestamp).toLocaleTimeString()}
                    </span>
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
