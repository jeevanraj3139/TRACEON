import React, { useEffect, useRef, useState } from "react";
import { Radio, WifiOff, CheckCircle2, Wrench } from "lucide-react";
import { api } from "../api/client";
import type { Investigation, ToolCall, TraceEvent } from "../types/api";
import { ReplayBadge, SeverityBadge, SimulatedBadge, VerdictBadge } from "../components/Badges";
import { LoadingSkeleton, PageHeader, Panel, SectionLabel } from "../components/ui";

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
      "LLM_RETRY",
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
    return (
      <div className="space-y-6">
        <PageHeader title={investigationId} subtitle="Loading live telemetry" />
        <LoadingSkeleton rows={4} />
      </div>
    );
  }

  const u = inv.budget_usage;
  const c = inv.budget_config;

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Live investigation"
        title={inv.id}
        subtitle={`Real-time state machine, execution budgets, and SSE event stream for ${inv.bundle_id}.`}
        actions={
          <div className="flex flex-wrap items-center gap-2.5">
            <SimulatedBadge />
            {inv.replay_mode && <ReplayBadge />}
            <SeverityBadge severity={inv.severity} />
            <VerdictBadge verdict={inv.verdict} />
            <span className="pl-2 border-l border-border-subtle text-xs font-mono">
              {connected ? (
                <span className="inline-flex items-center gap-1.5 text-accent">
                  <Radio className="w-3.5 h-3.5" strokeWidth={1.5} /> SSE live
                </span>
              ) : inv.state === "AWAITING_HUMAN_REVIEW" ? (
                <span className="inline-flex items-center gap-1.5 text-status-confirmed">
                  <CheckCircle2 className="w-3.5 h-3.5" strokeWidth={1.5} /> Completed
                </span>
              ) : (
                <span className="inline-flex items-center gap-1.5 text-text-muted">
                  <WifiOff className="w-3.5 h-3.5" strokeWidth={1.5} /> Disconnected
                </span>
              )}
            </span>
          </div>
        }
      />

      {/* State Machine Stepper */}
      <Panel className="p-4 overflow-x-auto">
        <SectionLabel className="mb-3">State machine</SectionLabel>
        <div className="flex items-center gap-1.5 min-w-max">
          {STATES.map((st, idx) => {
            const active = inv.state === st;
            const currentIdx = STATES.indexOf(inv.state);
            const passed = currentIdx > idx;
            return (
              <div
                key={st}
                className={`px-2.5 py-1 rounded-md text-[11px] font-mono border ${
                  active
                    ? "bg-accent/12 text-accent border-accent/40 font-medium"
                    : passed
                      ? "bg-bg-elevated text-status-confirmed border-status-confirmed/25"
                      : "bg-bg-surface text-text-muted border-border-subtle"
                }`}
              >
                {st}
              </div>
            );
          })}
        </div>
      </Panel>

      {/* Budget Meters */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {[
          { label: "Tool calls", val: u.tool_calls, max: c.max_tool_calls },
          { label: "LLM calls", val: u.llm_calls, max: c.max_llm_calls },
          { label: "Tokens", val: u.tokens, max: c.max_tokens },
          { label: "Elapsed (s)", val: Math.round(u.elapsed_seconds), max: c.max_seconds },
        ].map((m) => {
          const pct = Math.min(100, Math.round((m.val / Math.max(1, m.max)) * 100));
          return (
            <Panel key={m.label} className="p-4">
              <div className="flex items-baseline justify-between text-xs mb-2.5">
                <span className="text-text-muted font-medium">{m.label}</span>
                <span className="font-mono text-text-primary tabular-nums">
                  {m.val.toLocaleString()} / {m.max.toLocaleString()}
                </span>
              </div>
              <div className="h-1.5 bg-bg-elevated rounded-full overflow-hidden">
                <div
                  className={`h-full rounded-full ${pct > 85 ? "bg-status-critical" : "bg-accent"}`}
                  style={{ width: `${pct}%` }}
                />
              </div>
            </Panel>
          );
        })}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <Panel className="p-5 space-y-3">
          <SectionLabel>Event stream ({events.length})</SectionLabel>
          <div className="space-y-2 max-h-[440px] overflow-y-auto pr-1">
            {events.map((ev) => (
              <div key={ev.id} className="p-3 bg-bg-surface border border-border-subtle rounded-lg text-xs space-y-1">
                <div className="flex items-center justify-between text-text-muted font-mono text-[11px]">
                  <span>
                    #{ev.sequence} · {ev.state} · {ev.event_type}
                  </span>
                  <span>{new Date(ev.timestamp).toLocaleTimeString()}</span>
                </div>
                <div className="text-text-primary leading-relaxed">{ev.message}</div>
              </div>
            ))}
          </div>
        </Panel>

        <Panel className="p-5 space-y-3">
          <div className="flex items-center gap-2">
            <Wrench className="w-4 h-4 text-text-muted" strokeWidth={1.5} />
            <SectionLabel>Tool calls ({toolCalls.length})</SectionLabel>
          </div>
          <div className="space-y-2 max-h-[440px] overflow-y-auto pr-1">
            {toolCalls.map((tc) => (
              <div key={tc.id} className="p-3 bg-bg-surface border border-border-subtle rounded-lg text-xs space-y-1">
                <div className="flex items-center justify-between font-mono">
                  <span className="text-text-primary font-medium">
                    {tc.sequence}. {tc.tool_name}
                  </span>
                  <span className="text-text-muted tabular-nums">{tc.duration_ms}ms</span>
                </div>
                <div className="text-text-secondary">{tc.reason}</div>
                <div className="text-text-muted font-mono text-[11px]">{tc.result_summary}</div>
              </div>
            ))}
          </div>
        </Panel>
      </div>
    </div>
  );
}
