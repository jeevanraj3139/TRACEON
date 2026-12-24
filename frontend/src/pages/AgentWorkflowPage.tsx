import React, { useEffect, useState } from "react";
import { Bot, CheckCircle2, Clock, RefreshCw, AlertTriangle, Wrench } from "lucide-react";
import { api } from "../api/client";
import type { AgentExecution, Investigation } from "../types/api";
import { ErrorBanner, PageHeader, Panel, SectionLabel } from "../components/ui";
import { ReplayBadge, VerdictBadge } from "../components/Badges";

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
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    try {
      const [invData, agData] = await Promise.all([
        api.getInvestigation(investigationId),
        api.getAgents(investigationId),
      ]);
      setInv(invData);
      setAgents(agData);
      setError(null);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Failed to load agent workflow");
    }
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

  const statusPill = (status: string) => {
    const cfg: Record<string, string> = {
      RUNNING: "bg-accent/12 text-accent border-accent/40",
      COMPLETED: "bg-emerald-500/12 text-emerald-400 border-emerald-500/35",
      FAILED: "bg-red-500/12 text-red-400 border-red-500/35",
      WAITING_FOR_INPUT: "bg-amber-500/12 text-amber-400 border-amber-500/35",
      IDLE: "bg-bg-elevated text-text-muted border-border-subtle",
    };
    return (
      <span className={`inline-flex items-center gap-1.5 px-2 py-0.5 text-[10px] font-mono uppercase tracking-wider rounded border ${cfg[status] || cfg.IDLE}`}>
        {status === "RUNNING" && <span className="w-1.5 h-1.5 rounded-full bg-accent animate-pulse" />}
        {status === "COMPLETED" && <span className="w-1.5 h-1.5 rounded-full bg-emerald-400" />}
        {status}
      </span>
    );
  };

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="CREWAI MULTI-AGENT ORCHESTRATION"
        title="Agent Workflow"
        subtitle={`Live CrewAI Flow execution for ${investigationId} across OBSERVE & DETECT, INVESTIGATE, and DIAGNOSE.`}
        actions={
          <div className="flex items-center gap-2">
            {inv?.replay_mode ? (
              <ReplayBadge />
            ) : (
              <span className="px-2 py-0.5 text-[10px] font-mono uppercase tracking-wider rounded bg-accent/12 text-accent border border-accent/35">
                LIVE NVIDIA NIM
              </span>
            )}
            {inv && <VerdictBadge verdict={inv.verdict} />}
          </div>
        }
      />

      {error && <ErrorBanner message={error} />}

      {/* Pipeline Visualization */}
      <Panel className="p-5 overflow-x-auto">
        <div className="flex items-center justify-between mb-3">
          <SectionLabel>Execution Topology</SectionLabel>
          <span className="text-[11px] font-mono text-text-muted">Cycle {maxCycle}</span>
        </div>

        <div className="flex items-center gap-2 min-w-max text-xs font-mono">
          <span className="px-3 py-1.5 rounded bg-bg-elevated border border-border-strong text-text-secondary">
            Signal Intake
          </span>
          {AGENT_ORDER.map((name) => {
            const rec = latestByAgent(name);
            const st = rec?.status || "IDLE";
            const active = st === "RUNNING";
            const done = st === "COMPLETED";
            return (
              <React.Fragment key={name}>
                <svg width="28" height="12" viewBox="0 0 28 12" fill="none" aria-hidden="true">
                  <line
                    x1="0"
                    y1="6"
                    x2="23"
                    y2="6"
                    stroke={active || done ? "#B7E36B" : "#343F37"}
                    strokeWidth="1.5"
                    className={active || done ? "animate-flow-dash" : ""}
                  />
                  <path d="M20 2.5L25 6L20 9.5" stroke={active || done ? "#B7E36B" : "#343F37"} strokeWidth="1.4" fill="none" />
                </svg>
                <span
                  className={`px-3 py-1.5 rounded border transition-colors ${
                    active
                      ? "bg-accent/12 border-accent text-accent animate-lime-pulse"
                      : done
                        ? "bg-emerald-500/10 border-emerald-500/40 text-emerald-400"
                        : "bg-bg-elevated border-border-subtle text-text-muted"
                  }`}
                >
                  {name}
                </span>
              </React.Fragment>
            );
          })}
          <svg width="28" height="12" viewBox="0 0 28 12" fill="none" aria-hidden="true">
            <line
              x1="0"
              y1="6"
              x2="23"
              y2="6"
              stroke={inv?.verdict ? "#4ADE80" : "#343F37"}
              strokeWidth="1.5"
              className={inv?.verdict ? "animate-flow-dash" : ""}
            />
            <path d="M20 2.5L25 6L20 9.5" stroke={inv?.verdict ? "#4ADE80" : "#343F37"} strokeWidth="1.4" fill="none" />
          </svg>
          <span className="px-3 py-1.5 rounded bg-bg-elevated border border-emerald-500/35 text-emerald-400">
            REPORT ({inv?.verdict || inv?.state || "PENDING"})
          </span>
        </div>

        {maxCycle > 1 && (
          <div className="mt-3 inline-flex items-center gap-2 text-xs font-mono text-amber-300 bg-amber-500/10 border border-amber-500/35 px-3 py-1.5 rounded">
            <RefreshCw className="w-3.5 h-3.5 animate-spin" style={{ animationDuration: "4s" }} />
            <span>Conditional Return Path Triggered: DIAGNOSE → INVESTIGATE (Cycle {maxCycle})</span>
          </div>
        )}
      </Panel>

      {/* Three Agent Panels */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        {AGENT_ORDER.map((name, idx) => {
          const rec = latestByAgent(name);
          const status = rec?.status || "IDLE";
          const isRunning = status === "RUNNING";
          const isDone = status === "COMPLETED";
          return (
            <Panel
              key={name}
              className={`p-4 space-y-3.5 flex flex-col relative overflow-hidden ${
                isRunning
                  ? "border-accent animate-lime-pulse"
                  : isDone
                    ? "border-emerald-500/30"
                    : "border-border-subtle"
              }`}
            >
              {isRunning && <div className="absolute top-0 inset-x-0 h-0.5 bg-accent animate-pulse" />}
              {isDone && <div className="absolute top-0 inset-x-0 h-0.5 bg-emerald-500/70" />}

              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2 font-mono text-xs font-semibold text-text-primary">
                  <span className="text-[10px] text-text-muted">0{idx + 1}</span>
                  <Bot className={`w-4 h-4 ${isRunning ? "text-accent" : isDone ? "text-emerald-400" : "text-text-muted"}`} />
                  <span>{name}</span>
                </div>
                {statusPill(status)}
              </div>

              <div className="text-xs text-text-secondary leading-relaxed min-h-[2.25rem]">
                {rec?.current_task || "Waiting for upstream handoff."}
              </div>

              <div className="grid grid-cols-2 gap-2 text-[11px] font-mono text-text-muted bg-bg-elevated border border-border-subtle p-2.5 rounded">
                <div className="flex items-center gap-1.5">
                  <Clock className="w-3 h-3 text-text-muted" />
                  <span>Start: {rec?.started_at ? new Date(rec.started_at).toLocaleTimeString() : "—"}</span>
                </div>
                <div className="flex items-center gap-1.5">
                  <CheckCircle2 className="w-3 h-3 text-text-muted" />
                  <span>Done: {rec?.completed_at ? new Date(rec.completed_at).toLocaleTimeString() : "—"}</span>
                </div>
              </div>

              <div>
                <div className="text-[10px] font-mono uppercase tracking-wider text-text-muted mb-1.5 flex items-center gap-1">
                  <Wrench className="w-3 h-3" /> Tools Called ({rec?.tools_called.length || 0})
                </div>
                <div className="flex flex-wrap gap-1">
                  {rec?.tools_called.length ? (
                    rec.tools_called.map((t, tIdx) => (
                      <span
                        key={tIdx}
                        className="px-1.5 py-0.5 text-[11px] font-mono rounded bg-bg-elevated border border-border-subtle text-text-primary"
                      >
                        {t}
                      </span>
                    ))
                  ) : (
                    <span className="text-xs font-mono text-text-muted">None</span>
                  )}
                </div>
              </div>

              <div>
                <div className="text-[10px] font-mono uppercase tracking-wider text-text-muted mb-1.5">
                  Evidence Collected ({rec?.evidence_discovered.length || 0})
                </div>
                <div className="flex flex-wrap gap-1">
                  {rec?.evidence_discovered.length ? (
                    rec.evidence_discovered.map((eid) => (
                      <button
                        key={eid}
                        onClick={() => onJumpEvidence(eid)}
                        className="px-1.5 py-0.5 text-[11px] font-mono rounded bg-accent/12 text-accent border border-accent/25 hover:bg-accent/20 transition-colors"
                      >
                        {eid}
                      </button>
                    ))
                  ) : (
                    <span className="text-xs font-mono text-text-muted">None</span>
                  )}
                </div>
              </div>

              {rec?.output_summary && (
                <div className="pt-3 border-t border-border-subtle text-xs mt-auto">
                  <div className="font-mono text-[10px] uppercase tracking-wider text-text-muted mb-1">
                    Output Summary · Cycle {rec.cycle}
                  </div>
                  <div className="text-text-primary leading-relaxed">{rec.output_summary}</div>
                </div>
              )}

              {rec?.error_message && (
                <div className="p-2.5 bg-red-500/10 border border-red-500/35 rounded text-xs font-mono text-red-300 flex items-start gap-1.5">
                  <AlertTriangle className="w-3.5 h-3.5 shrink-0 mt-0.5" />
                  <span>{rec.error_message}</span>
                </div>
              )}
            </Panel>
          );
        })}
      </div>
    </div>
  );
}
