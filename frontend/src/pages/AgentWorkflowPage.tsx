import React, { useEffect, useState } from "react";
import { ArrowRight, CheckCircle2, Clock, RefreshCw, AlertTriangle, Wrench } from "lucide-react";
import { api } from "../api/client";
import type { AgentExecution, Investigation } from "../types/api";
import { ErrorBanner, PageHeader, Panel, SectionLabel } from "../components/ui";
import { ReplayBadge, VerdictBadge } from "../components/Badges";

const AGENT_ORDER: Array<"OBSERVE & DETECT" | "INVESTIGATE" | "DIAGNOSE" | "RECOMMEND"> = [
  "OBSERVE & DETECT",
  "INVESTIGATE",
  "DIAGNOSE",
  "RECOMMEND",
];

interface Props {
  investigationId: string;
  onJumpEvidence: (evidenceId: string) => void;
}

function formatDuration(start?: string | null, end?: string | null): string {
  if (!start || !end) return "—";
  const ms = new Date(end).getTime() - new Date(start).getTime();
  if (Number.isNaN(ms) || ms < 0) return "—";
  if (ms < 1000) return `${ms}ms`;
  return `${(ms / 1000).toFixed(1)}s`;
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
    ["AGENT_STATUS", "AGENT_HANDOFF", "STATE_CHANGE", "TOOL_CALL", "LLM_RETRY", "COMPLETED"].forEach((t) =>
      es.addEventListener(t, refresh)
    );
    return () => es.close();
  }, [investigationId]);

  const latestByAgent = (name: string): AgentExecution | undefined => {
    const matching = agents.filter((a) => a.agent_name === name);
    return matching[matching.length - 1];
  };

  const maxCycle = agents.reduce((acc, a) => Math.max(acc, a.cycle), 1);

  const statusIndicator = (status: string) => {
    const cfg: Record<string, { dot: string; text: string; label: string }> = {
      RUNNING: { dot: "bg-accent", text: "text-accent", label: "Running" },
      COMPLETED: { dot: "bg-status-confirmed", text: "text-status-confirmed", label: "Completed" },
      FAILED: { dot: "bg-status-critical", text: "text-[#f29b9e]", label: "Failed" },
      WAITING_FOR_INPUT: { dot: "bg-status-warning", text: "text-[#ecc573]", label: "Waiting" },
      IDLE: { dot: "bg-text-muted/50", text: "text-text-muted", label: "Idle" },
    };
    const item = cfg[status] || cfg.IDLE;
    return (
      <span className={`inline-flex items-center gap-1.5 text-xs font-mono ${item.text}`}>
        <span className={`w-1.5 h-1.5 rounded-full ${item.dot}`} />
        {item.label}
      </span>
    );
  };

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="CrewAI flow orchestration"
        title="Agent Workflow"
        subtitle={`Execution state across OBSERVE & DETECT, INVESTIGATE, and DIAGNOSE for ${investigationId}.`}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            {inv?.replay_mode ? (
              <ReplayBadge />
            ) : (
              <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 text-[11px] font-mono rounded-md bg-accent/10 text-accent border border-accent/25">
                <span className="w-1.5 h-1.5 rounded-full bg-accent" />
                Live NVIDIA NIM
              </span>
            )}
            {inv && <VerdictBadge verdict={inv.verdict} />}
          </div>
        }
      />

      {error && <ErrorBanner message={error} />}

      {/* Flow Topology */}
      <Panel className="p-5 overflow-x-auto">
        <div className="flex items-center justify-between mb-4">
          <SectionLabel>Execution topology</SectionLabel>
          <span className="text-xs font-mono text-text-muted">Cycle {maxCycle}</span>
        </div>

        <div className="flex items-center gap-2.5 min-w-max text-xs font-mono">
          <span className="px-3 py-2 rounded-lg bg-bg-surface border border-border-subtle text-text-secondary">
            Signal intake
          </span>
          {AGENT_ORDER.map((name) => {
            const rec = latestByAgent(name);
            const st = rec?.status || "IDLE";
            return (
              <React.Fragment key={name}>
                <ArrowRight className="w-4 h-4 text-text-muted shrink-0" strokeWidth={1.5} />
                <span
                  className={`px-3 py-2 rounded-lg border ${
                    st === "RUNNING"
                      ? "bg-bg-elevated border-accent/50 text-accent"
                      : st === "COMPLETED"
                        ? "bg-bg-elevated border-status-confirmed/30 text-text-primary"
                        : st === "FAILED"
                          ? "bg-bg-elevated border-status-critical/40 text-[#f29b9e]"
                          : "bg-bg-surface border-border-subtle text-text-muted"
                  }`}
                >
                  {name}
                </span>
              </React.Fragment>
            );
          })}
          <ArrowRight className="w-4 h-4 text-text-muted shrink-0" strokeWidth={1.5} />
          <span className="px-3 py-2 rounded-lg bg-bg-surface border border-border-subtle text-text-secondary">
            Report · {inv?.verdict || inv?.state || "Pending"}
          </span>
        </div>

        {maxCycle > 1 && (
          <div className="mt-4 inline-flex items-center gap-2 text-xs font-mono text-[#ecc573] bg-status-warning/10 border border-status-warning/25 px-3 py-1.5 rounded-lg">
            <RefreshCw className="w-3.5 h-3.5" strokeWidth={1.5} />
            <span>Conditional loop triggered: DIAGNOSE → INVESTIGATE (cycle {maxCycle})</span>
          </div>
        )}
      </Panel>

      {/* Four Agent Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-4">
        {AGENT_ORDER.map((name, idx) => {
          const rec = latestByAgent(name);
          const status = rec?.status || "IDLE";
          return (
            <Panel
              key={name}
              className={`p-5 space-y-4 flex flex-col ${
                status === "RUNNING"
                  ? "border-accent/45"
                  : status === "FAILED"
                    ? "border-status-critical/35"
                    : "border-border-subtle"
              }`}
            >
              <div className="flex items-center justify-between gap-2 pb-3 border-b border-border-subtle">
                <div className="flex items-center gap-2 font-mono text-xs font-medium text-text-primary">
                  <span className="text-text-muted">0{idx + 1}</span>
                  <span>{name}</span>
                </div>
                {statusIndicator(status)}
              </div>

              <div className="text-xs text-text-secondary leading-relaxed min-h-[36px]">
                {rec?.current_task || "Waiting for upstream handoff."}
              </div>

              <div className="grid grid-cols-3 gap-2 text-[11px] font-mono text-text-muted bg-bg-surface border border-border-subtle p-3 rounded-lg">
                <div className="space-y-0.5">
                  <div className="flex items-center gap-1 text-text-muted">
                    <Clock className="w-3 h-3" strokeWidth={1.5} /> Start
                  </div>
                  <div className="text-text-secondary tabular-nums">
                    {rec?.started_at ? new Date(rec.started_at).toLocaleTimeString() : "—"}
                  </div>
                </div>
                <div className="space-y-0.5">
                  <div className="flex items-center gap-1 text-text-muted">
                    <CheckCircle2 className="w-3 h-3" strokeWidth={1.5} /> Done
                  </div>
                  <div className="text-text-secondary tabular-nums">
                    {rec?.completed_at ? new Date(rec.completed_at).toLocaleTimeString() : "—"}
                  </div>
                </div>
                <div className="space-y-0.5">
                  <div className="text-text-muted">Duration</div>
                  <div className="text-text-primary tabular-nums">
                    {formatDuration(rec?.started_at, rec?.completed_at)}
                  </div>
                </div>
              </div>

              <div>
                <div className="text-xs text-text-muted mb-2 flex items-center gap-1.5">
                  <Wrench className="w-3.5 h-3.5" strokeWidth={1.5} />
                  <span>Tools called ({rec?.tools_called.length || 0})</span>
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {rec?.tools_called.length ? (
                    rec.tools_called.map((t, tIdx) => (
                      <span
                        key={tIdx}
                        className="px-2 py-0.5 text-[11px] font-mono rounded-md bg-bg-elevated border border-border-subtle text-text-primary"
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
                <div className="text-xs text-text-muted mb-2">
                  Evidence collected ({rec?.evidence_discovered.length || 0})
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {rec?.evidence_discovered.length ? (
                    rec.evidence_discovered.map((eid) => (
                      <button
                        key={eid}
                        onClick={() => onJumpEvidence(eid)}
                        className="px-2 py-0.5 text-[11px] font-mono rounded-md bg-accent/10 text-accent border border-accent/25 hover:bg-accent/20 transition-colors"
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
                <div className="pt-3 border-t border-border-subtle text-xs mt-auto space-y-1">
                  <div className="font-mono text-[11px] text-text-muted">Output · cycle {rec.cycle}</div>
                  <div className="text-text-primary leading-relaxed">{rec.output_summary}</div>
                </div>
              )}

              {rec?.error_message && (
                <div className="p-3 bg-status-critical/10 border border-status-critical/25 rounded-lg text-xs font-mono text-[#f29b9e] flex items-start gap-2">
                  <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5 text-status-critical" strokeWidth={1.5} />
                  <span className="break-words">{rec.error_message}</span>
                </div>
              )}
            </Panel>
          );
        })}
      </div>
    </div>
  );
}
