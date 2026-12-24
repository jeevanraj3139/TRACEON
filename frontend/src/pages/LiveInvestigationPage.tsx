import React, { useEffect, useRef, useState } from "react";
import { Radio, WifiOff, CheckCircle2, Wrench } from "lucide-react";
import { api } from "../api/client";
import type { Investigation, ToolCall, TraceEvent } from "../types/api";
import { ReplayBadge, SeverityBadge, SimulatedBadge, VerdictBadge } from "../components/Badges";

const STATES = [
  "INTAKE",
  "TRIAGE",
  "HYPOTHESIZE",
  "PLAN",
  "ACT",
  "EVALUATE",
  "CHALLENGE",
  "VERIFY",
  "REPORT",
  "AWAITING_HUMAN_REVIEW",
];

interface Props {
  investigationId: string;
}

export function LiveInvestigationPage({ investigationId }: Props) {
  const [inv, setInv] = useState<Investigation | null>(null);
  const [events, setEvents] = useState<TraceEvent[]>([]);
  const [toolCalls, setToolCalls] = useState<ToolCall[]>([]);
  const [connected, setConnected] = useState(false);
  const lastSeqRef = useRef(0);

  const refreshSnapshot = async () => {
    const [invData, traceData] = await Promise.all([
      api.getInvestigation(investigationId),
      api.getTrace(investigationId),
    ]);
    setInv(invData);
    setToolCalls(traceData.tool_calls);
    setEvents(traceData.events);
    if (traceData.events.length > 0) {
      lastSeqRef.current = traceData.events[traceData.events.length - 1].sequence;
    }
  };

  useEffect(() => {
    refreshSnapshot().catch(() => {});

    const es = new EventSource(`/api/investigations/${investigationId}/events?after_sequence=${lastSeqRef.current}`);
    es.onopen = () => setConnected(true);
    es.onerror = () => setConnected(false);

    const handleEvent = (e: MessageEvent) => {
      try {
        const parsed: TraceEvent = JSON.parse(e.data);
        lastSeqRef.current = Math.max(lastSeqRef.current, parsed.sequence);
        setEvents((prev) => (prev.some((x) => x.sequence === parsed.sequence) ? prev : [...prev, parsed]));
        refreshSnapshot().catch(() => {});
      } catch {
        // ignore parse errors
      }
    };

    const eventTypes = [
      "STATE_CHANGE",
      "TOOL_CALL",
      "EVIDENCE_ADDED",
      "HYPOTHESIS_UPDATE",
      "TRIAGE_RESULT",
      "VERIFICATION",
      "BUDGET_EXHAUSTED",
      "ERROR",
      "COMPLETED",
    ];
    eventTypes.forEach((t) => es.addEventListener(t, handleEvent));

    return () => {
      es.close();
      setConnected(false);
    };
  }, [investigationId]);

  if (!inv) {
    return <div className="p-6 text-sm text-text-secondary">Loading investigation {investigationId}...</div>;
  }

  const u = inv.budget_usage;
  const c = inv.budget_config;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <h1 className="text-xl font-semibold font-mono">{inv.id}</h1>
          <SimulatedBadge />
          {inv.replay_mode && <ReplayBadge />}
          <SeverityBadge severity={inv.severity} />
          <VerdictBadge verdict={inv.verdict} />
        </div>
        <div className="flex items-center gap-2 text-xs font-mono">
          {connected ? (
            <span className="inline-flex items-center gap-1.5 text-emerald-400">
              <Radio className="w-3.5 h-3.5 animate-pulse" /> SSE LIVE
            </span>
          ) : inv.state === "AWAITING_HUMAN_REVIEW" ? (
            <span className="inline-flex items-center gap-1.5 text-emerald-400">
              <CheckCircle2 className="w-3.5 h-3.5" /> COMPLETED
            </span>
          ) : (
            <span className="inline-flex items-center gap-1.5 text-amber-400">
              <WifiOff className="w-3.5 h-3.5" /> DISCONNECTED
            </span>
          )}
        </div>
      </div>

      {/* State Machine Stepper */}
      <div className="bg-bg-surface border border-border-subtle rounded-lg p-4 overflow-x-auto">
        <div className="flex items-center gap-1.5 min-w-max">
          {STATES.map((st, idx) => {
            const active = inv.state === st;
            const currentIdx = STATES.indexOf(inv.state);
            const passed = currentIdx > idx;
            return (
              <div
                key={st}
                className={`px-2.5 py-1 rounded text-[11px] font-mono border ${
                  active
                    ? "bg-accent/20 text-accent border-accent font-semibold"
                    : passed
                      ? "bg-emerald-500/10 text-emerald-400 border-emerald-500/30"
                      : "bg-bg-elevated text-text-muted border-border-subtle"
                }`}
              >
                {st}
              </div>
            );
          })}
        </div>
      </div>

      {/* Budget Meters */}
      <div className="grid grid-cols-1 sm:grid-cols-4 gap-3">
        {[
          { label: "Tool Calls", val: u.tool_calls, max: c.max_tool_calls },
          { label: "LLM Calls", val: u.llm_calls, max: c.max_llm_calls },
          { label: "Tokens", val: u.tokens, max: c.max_tokens },
          { label: "Time (s)", val: Math.round(u.elapsed_seconds), max: c.max_seconds },
        ].map((m) => {
          const pct = Math.min(100, Math.round((m.val / Math.max(1, m.max)) * 100));
          return (
            <div key={m.label} className="bg-bg-surface border border-border-subtle rounded-lg p-3">
              <div className="flex justify-between text-xs text-text-secondary mb-1.5">
                <span>{m.label}</span>
                <span className="font-mono">
                  {m.val} / {m.max}
                </span>
              </div>
              <div className="h-1.5 bg-bg-elevated rounded-full overflow-hidden">
                <div
                  className={`h-full ${pct > 85 ? "bg-red-500" : "bg-accent"}`}
                  style={{ width: `${pct}%` }}
                />
              </div>
            </div>
          );
        })}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {/* Live Event Timeline */}
        <div className="bg-bg-surface border border-border-subtle rounded-lg p-4 space-y-3">
          <h2 className="text-sm font-semibold text-text-secondary uppercase tracking-wider">Agent Step Timeline</h2>
          <div className="space-y-2 max-h-[420px] overflow-y-auto pr-1">
            {events.map((ev) => (
              <div key={ev.id} className="p-2.5 bg-bg-elevated border border-border-subtle rounded text-xs space-y-1">
                <div className="flex items-center justify-between text-text-muted font-mono">
                  <span>
                    #{ev.sequence} [{ev.state}] {ev.event_type}
                  </span>
                  <span>{new Date(ev.timestamp).toLocaleTimeString()}</span>
                </div>
                <div className="text-text-primary">{ev.message}</div>
              </div>
            ))}
          </div>
        </div>

        {/* Tool Decisions */}
        <div className="bg-bg-surface border border-border-subtle rounded-lg p-4 space-y-3">
          <h2 className="text-sm font-semibold text-text-secondary uppercase tracking-wider flex items-center gap-1.5">
            <Wrench className="w-4 h-4 text-accent" /> Tool Selection & Rationale
          </h2>
          <div className="space-y-2 max-h-[420px] overflow-y-auto pr-1">
            {toolCalls.map((tc) => (
              <div key={tc.id} className="p-2.5 bg-bg-elevated border border-border-subtle rounded text-xs space-y-1">
                <div className="flex items-center justify-between font-mono">
                  <span className="text-accent font-medium">
                    {tc.sequence}. {tc.tool_name}
                  </span>
                  <span className="text-text-muted">{tc.duration_ms}ms</span>
                </div>
                <div className="text-text-secondary">{tc.reason}</div>
                <div className="text-text-muted font-mono">{tc.result_summary}</div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
