import React, { useEffect, useState } from "react";
import { ArrowRight, Bot, CheckCircle2, Clock, RefreshCw, AlertTriangle, Wrench } from "lucide-react";
import { api } from "../api/client";
import type { AgentExecution, Investigation } from "../types/api";

const AGENT_ORDER: Array<"OBSERVE & DETECT" | "INVESTIGATE" | "DIAGNOSE"> = [
  "OBSERVE & DETECT",
  "INVESTIGATE",
  "DIAGNOSE",
];

interface Props {
  investigationId: string;
  onJumpEvidence: (evidenceId: string) => void;
}

export function AgentWorkflowPage({ investigationId, onJumpEvidence }: Props) {
  const [inv, setInv] = useState<Investigation | null>(null);
  const [agents, setAgents] = useState<AgentExecution[]>([]);

  const load = async () => {
    const [invData, agData] = await Promise.all([
      api.getInvestigation(investigationId),
      api.getAgents(investigationId),
    ]);
    setInv(invData);
    setAgents(agData);
  };

  useEffect(() => {
    load().catch(() => {});
    const es = new EventSource(`/api/investigations/${investigationId}/events`);
    const refresh = () => load().catch(() => {});
    ["AGENT_STATUS", "AGENT_HANDOFF", "STATE_CHANGE", "TOOL_CALL", "COMPLETED"].forEach((t) =>
      es.addEventListener(t, refresh)
    );
    return () => es.close();
  }, [investigationId]);

  const latestByAgent = (name: string): AgentExecution | undefined => {
    const matching = agents.filter((a) => a.agent_name === name);
    return matching[matching.length - 1];
  };

  const maxCycle = agents.reduce((acc, a) => Math.max(acc, a.cycle), 1);

  const statusBadge = (status: string) => {
    const cls: Record<string, string> = {
      RUNNING: "bg-blue-500/15 text-blue-400 border-blue-500/30",
      COMPLETED: "bg-emerald-500/15 text-emerald-400 border-emerald-500/30",
      FAILED: "bg-red-500/15 text-red-400 border-red-500/30",
      WAITING_FOR_INPUT: "bg-amber-500/15 text-amber-400 border-amber-500/30",
      IDLE: "bg-slate-500/10 text-slate-400 border-slate-500/20",
    };
    return (
      <span className={`px-2 py-0.5 text-[11px] font-mono rounded border ${cls[status] || cls.IDLE}`}>
        {status}
      </span>
    );
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold tracking-tight">CrewAI Agent Workflow</h1>
        <p className="text-sm text-text-secondary">
          Live execution of OBSERVE &amp; DETECT, INVESTIGATE, and DIAGNOSE orchestrated via CrewAI Flow.
        </p>
      </div>

      {/* Pipeline Visualization */}
      <div className="bg-bg-surface border border-border-subtle rounded-lg p-4 overflow-x-auto">
        <div className="flex items-center gap-2 min-w-max text-xs font-mono">
          <span className="px-2.5 py-1.5 rounded bg-bg-elevated border border-border-strong">Incident Received</span>
          <ArrowRight className="w-4 h-4 text-text-muted" />
          <span className="px-2.5 py-1.5 rounded bg-bg-elevated border border-accent/40 text-accent">OBSERVE &amp; DETECT</span>
          <ArrowRight className="w-4 h-4 text-text-muted" />
          <span className="px-2.5 py-1.5 rounded bg-bg-elevated border border-accent/40 text-accent">INVESTIGATE</span>
          <ArrowRight className="w-4 h-4 text-text-muted" />
          <span className="px-2.5 py-1.5 rounded bg-bg-elevated border border-accent/40 text-accent">DIAGNOSE</span>
          <ArrowRight className="w-4 h-4 text-text-muted" />
          <span className="px-2.5 py-1.5 rounded bg-bg-elevated border border-emerald-500/40 text-emerald-400">
            REPORT ({inv?.verdict || inv?.state || "PENDING"})
          </span>
        </div>
        {maxCycle > 1 && (
          <div className="mt-2 inline-flex items-center gap-1.5 text-xs font-mono text-amber-400 bg-amber-500/10 border border-amber-500/30 px-2.5 py-1 rounded">
            <RefreshCw className="w-3.5 h-3.5" />
            Conditional Return Transition Active: DIAGNOSE → INVESTIGATE (Cycle {maxCycle})
          </div>
        )}
      </div>

      {/* Three Agent Cards */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        {AGENT_ORDER.map((name) => {
          const rec = latestByAgent(name);
          const status = rec?.status || "IDLE";
          return (
            <div key={name} className="bg-bg-surface border border-border-subtle rounded-lg p-4 space-y-3 flex flex-col">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2 font-mono text-xs font-semibold text-text-primary">
                  <Bot className="w-4 h-4 text-accent" />
                  <span>{name}</span>
                </div>
                {statusBadge(status)}
              </div>

              <div className="text-xs text-text-secondary">
                {rec?.current_task || "Waiting for upstream handoff."}
              </div>

              <div className="grid grid-cols-2 gap-2 text-[11px] font-mono text-text-muted bg-bg-elevated p-2 rounded">
                <div className="flex items-center gap-1">
                  <Clock className="w-3 h-3" />
                  Start: {rec?.started_at ? new Date(rec.started_at).toLocaleTimeString() : "—"}
                </div>
                <div className="flex items-center gap-1">
                  <CheckCircle2 className="w-3 h-3" />
                  Done: {rec?.completed_at ? new Date(rec.completed_at).toLocaleTimeString() : "—"}
                </div>
              </div>

              <div>
                <div className="text-[11px] font-mono uppercase text-text-muted mb-1 flex items-center gap-1">
                  <Wrench className="w-3 h-3" /> Tools Called ({rec?.tools_called.length || 0})
                </div>
                <div className="flex flex-wrap gap-1">
                  {rec?.tools_called.length ? (
                    rec.tools_called.map((t, idx) => (
                      <span key={idx} className="px-1.5 py-0.5 text-[11px] font-mono rounded bg-bg-elevated border border-border-subtle">
                        {t}
                      </span>
                    ))
                  ) : (
                    <span className="text-xs text-text-muted">None</span>
                  )}
                </div>
              </div>

              <div>
                <div className="text-[11px] font-mono uppercase text-text-muted mb-1">
                  Evidence Discovered ({rec?.evidence_discovered.length || 0})
                </div>
                <div className="flex flex-wrap gap-1">
                  {rec?.evidence_discovered.length ? (
                    rec.evidence_discovered.map((eid) => (
                      <button
                        key={eid}
                        onClick={() => onJumpEvidence(eid)}
                        className="px-1.5 py-0.5 text-[11px] font-mono rounded bg-accent/15 text-accent hover:bg-accent/25"
                      >
                        {eid}
                      </button>
                    ))
                  ) : (
                    <span className="text-xs text-text-muted">None</span>
                  )}
                </div>
              </div>

              {rec?.output_summary && (
                <div className="pt-2 border-t border-border-subtle text-xs">
                  <div className="font-mono text-[11px] text-text-muted mb-1">Actual Output (Cycle {rec.cycle})</div>
                  <div className="text-text-primary">{rec.output_summary}</div>
                </div>
              )}

              {rec?.error_message && (
                <div className="p-2 bg-red-500/10 border border-red-500/30 rounded text-xs text-red-300 flex items-start gap-1.5">
                  <AlertTriangle className="w-3.5 h-3.5 shrink-0 mt-0.5" />
                  <span>{rec.error_message}</span>
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}
