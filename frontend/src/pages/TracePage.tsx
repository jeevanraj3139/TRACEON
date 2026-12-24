import React, { useEffect, useState } from "react";
import { Terminal } from "lucide-react";
import { api } from "../api/client";
import type { ToolCall } from "../types/api";

interface Props {
  investigationId: string;
  onJumpEvidence: (evidenceId: string) => void;
}

export function TracePage({ investigationId, onJumpEvidence }: Props) {
  const [toolCalls, setToolCalls] = useState<ToolCall[]>([]);

  useEffect(() => {
    api.getTrace(investigationId).then((res) => setToolCalls(res.tool_calls));
  }, [investigationId]);

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-xl font-semibold tracking-tight">Reasoning & Tool Trace</h1>
        <p className="text-sm text-text-secondary">
          Ordered read-only tool calls, arguments, concise decision rationales, durations, and produced evidence.
        </p>
      </div>

      {toolCalls.length === 0 ? (
        <div className="p-8 text-center text-sm text-text-muted bg-bg-surface border border-border-subtle rounded-lg">
          No tool calls recorded yet.
        </div>
      ) : (
        <div className="space-y-3">
          {toolCalls.map((tc) => (
            <div key={tc.id} className="bg-bg-surface border border-border-subtle rounded-lg p-4 space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2 font-mono text-xs">
                <div className="flex items-center gap-2">
                  <Terminal className="w-4 h-4 text-accent" />
                  <span className="font-semibold text-text-primary">
                    #{tc.sequence} {tc.tool_name}
                  </span>
                  <span className="px-2 py-0.5 rounded bg-bg-elevated border border-border-subtle">{tc.status}</span>
                  {tc.hypothesis_id && (
                    <span className="px-2 py-0.5 rounded bg-accent/15 text-accent">Tests {tc.hypothesis_id}</span>
                  )}
                </div>
                <span className="text-text-muted">{tc.duration_ms}ms</span>
              </div>

              <div className="text-sm text-text-primary">{tc.reason}</div>
              <div className="text-xs font-mono text-text-secondary bg-bg-canvas p-2 rounded border border-border-subtle">
                args={JSON.stringify(tc.arguments)} → {tc.result_summary}
              </div>

              <div className="flex flex-wrap gap-1.5">
                {tc.evidence_ids.map((eid) => (
                  <button
                    key={eid}
                    onClick={() => onJumpEvidence(eid)}
                    className="px-2 py-0.5 text-xs font-mono rounded bg-accent/15 text-accent hover:bg-accent/25"
                  >
                    {eid}
                  </button>
                ))}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
