import React, { useEffect, useState } from "react";
import { Activity, Clock, Cpu, ArrowRight, CheckCircle2, ShieldCheck, Bot } from "lucide-react";
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell } from "recharts";
import { api } from "../api/client";
import type { OverviewData } from "../types/api";
import { ReplayBadge, SeverityBadge, VerdictBadge } from "../components/Badges";
import { EmptyState, ErrorBanner, LoadingSkeleton, MetricCard, PageHeader, Panel, SectionLabel } from "../components/ui";

interface Props {
  onSelectInvestigation: (id: string) => void;
  onNavigateWorkspace: () => void;
}

export function OverviewPage({ onSelectInvestigation, onNavigateWorkspace }: Props) {
  const [data, setData] = useState<OverviewData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setLoading(true);
    api
      .overview()
      .then((res) => {
        setData(res);
        setError(null);
      })
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <div className="space-y-6">
        <PageHeader eyebrow="AUTONOMOUS INCIDENT INTELLIGENCE" title="Incident Command Centre" />
        <LoadingSkeleton rows={4} />
      </div>
    );
  }
  if (error) return <ErrorBanner message={`Failed to load overview: ${error}`} />;
  if (!data) return null;

  const verdictData = Object.entries(data.by_verdict).map(([name, value]) => ({ name, value }));
  const severityData = Object.entries(data.by_severity).map(([name, value]) => ({ name, value }));
  const verifiedCount = data.by_verdict["CONFIRMED"] || 0;
  const activeCount = data.recent_investigations.filter(
    (i) => i.state !== "AWAITING_HUMAN_REVIEW" && i.state !== "FAILED"
  ).length;
  const latest = data.recent_investigations[0];

  const pipelineStages = [
    {
      name: "OBSERVE & DETECT",
      role: "Signal triage, false-alarm filtering, domain & SEV classification",
      active: latest ? ["INTAKE", "TRIAGE"].includes(latest.state) : false,
      done: latest ? !["INTAKE", "TRIAGE", "FAILED"].includes(latest.state) : false,
    },
    {
      name: "INVESTIGATE",
      role: "Adaptive read-only tool dispatch, competing hypotheses & timeline",
      active: latest ? ["HYPOTHESIZE", "PLAN", "ACT", "EVALUATE"].includes(latest.state) : false,
      done: latest ? ["CHALLENGE", "VERIFY", "REPORT", "AWAITING_HUMAN_REVIEW"].includes(latest.state) : false,
    },
    {
      name: "DIAGNOSE",
      role: "Deterministic evidence verification, causal chain & confidence",
      active: latest ? ["CHALLENGE", "VERIFY", "REPORT"].includes(latest.state) : false,
      done: latest ? latest.state === "AWAITING_HUMAN_REVIEW" : false,
    },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="AUTONOMOUS INCIDENT INTELLIGENCE"
        title="Incident Command Centre"
        subtitle="Level 01 read-only multi-agent reliability console — Observe, Detect, Investigate, and Diagnose with mandatory human review."
        actions={
          <button
            onClick={onNavigateWorkspace}
            className="inline-flex items-center gap-2 px-4 py-2 text-xs font-mono font-semibold uppercase tracking-wider rounded bg-accent hover:bg-accent-hover text-accent-ink transition-colors"
          >
            Launch Investigation <ArrowRight className="w-3.5 h-3.5" />
          </button>
        }
      />

      {/* KPI Row */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3.5">
        <MetricCard label="Active Incidents" value={data.incident_count} hint={`${activeCount} running now`} icon={<Activity className="w-4 h-4" />} accent />
        <MetricCard label="Investigations" value={data.investigation_count} hint="SQLite persisted" icon={<Bot className="w-4 h-4" />} />
        <MetricCard label="Verified Diagnoses" value={verifiedCount} hint="CONFIRMED verdict" icon={<ShieldCheck className="w-4 h-4" />} />
        <MetricCard label="Avg Latency" value={`${data.avg_duration_seconds}s`} hint="End-to-end flow" icon={<Clock className="w-4 h-4" />} />
        <MetricCard label="Total Tokens" value={data.total_tokens.toLocaleString()} hint="Tracked usage" icon={<Cpu className="w-4 h-4" />} />
      </div>

      {/* Central Three-Agent Pipeline */}
      <Panel className="p-5">
        <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
          <div className="flex items-center gap-2">
            <span className="w-1.5 h-1.5 rounded-full bg-accent" />
            <SectionLabel>Three-Agent Investigation Pipeline</SectionLabel>
          </div>
          {latest ? (
            <button
              onClick={() => onSelectInvestigation(latest.id)}
              className="text-[11px] font-mono text-accent hover:underline"
            >
              Latest: {latest.id} ({latest.state})
            </button>
          ) : (
            <span className="text-[11px] font-mono text-text-muted">Awaiting first investigation</span>
          )}
        </div>

        <div className="grid grid-cols-1 md:grid-cols-[1fr_auto_1fr_auto_1fr] items-center gap-3">
          {pipelineStages.map((stage, idx) => (
            <React.Fragment key={stage.name}>
              <div
                className={`p-3.5 rounded border transition-colors ${
                  stage.active
                    ? "bg-bg-elevated border-accent animate-lime-pulse"
                    : stage.done
                      ? "bg-bg-elevated border-emerald-500/35"
                      : "bg-bg-surface border-border-subtle"
                }`}
              >
                <div className="flex items-center justify-between gap-2 mb-1.5">
                  <span className="text-xs font-mono font-semibold text-text-primary">{stage.name}</span>
                  <span
                    className={`w-2 h-2 rounded-full ${
                      stage.active ? "bg-accent" : stage.done ? "bg-emerald-400" : "bg-text-muted/40"
                    }`}
                  />
                </div>
                <p className="text-[11px] text-text-secondary leading-relaxed">{stage.role}</p>
              </div>
              {idx < 2 && (
                <div className="hidden md:flex items-center justify-center px-1">
                  <svg width="36" height="12" viewBox="0 0 36 12" fill="none" aria-hidden="true">
                    <line
                      x1="0"
                      y1="6"
                      x2="30"
                      y2="6"
                      stroke={stage.done || stage.active ? "#B7E36B" : "#343F37"}
                      strokeWidth="1.5"
                      className={stage.active || stage.done ? "animate-flow-dash" : ""}
                    />
                    <path d="M27 2L33 6L27 10" stroke={stage.done || stage.active ? "#B7E36B" : "#343F37"} strokeWidth="1.5" fill="none" />
                  </svg>
                </div>
              )}
            </React.Fragment>
          ))}
        </div>
      </Panel>

      {/* Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <Panel className="p-4">
          <SectionLabel className="mb-3">Verdict Distribution</SectionLabel>
          {verdictData.length === 0 ? (
            <div className="h-44 flex items-center justify-center text-xs font-mono text-text-muted">
              No completed investigations yet.
            </div>
          ) : (
            <div className="h-44">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={verdictData}>
                  <XAxis dataKey="name" stroke="#929B93" fontSize={11} tickLine={false} axisLine={{ stroke: "#28302A" }} />
                  <YAxis stroke="#929B93" fontSize={11} allowDecimals={false} tickLine={false} axisLine={{ stroke: "#28302A" }} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "#151A17",
                      borderColor: "#343F37",
                      color: "#E8EDE8",
                      fontSize: 12,
                      fontFamily: "JetBrains Mono, monospace",
                    }}
                  />
                  <Bar dataKey="value" radius={[2, 2, 0, 0]}>
                    {verdictData.map((entry, idx) => (
                      <Cell
                        key={idx}
                        fill={
                          entry.name === "CONFIRMED"
                            ? "#4ADE80"
                            : entry.name === "UNCONFIRMED" || entry.name === "INCONCLUSIVE"
                              ? "#F59E0B"
                              : "#B7E36B"
                        }
                      />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </Panel>

        <Panel className="p-4">
          <SectionLabel className="mb-3">Severity Breakdown</SectionLabel>
          {severityData.length === 0 ? (
            <div className="h-44 flex items-center justify-center text-xs font-mono text-text-muted">
              No severity data yet.
            </div>
          ) : (
            <div className="h-44">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={severityData}>
                  <XAxis dataKey="name" stroke="#929B93" fontSize={11} tickLine={false} axisLine={{ stroke: "#28302A" }} />
                  <YAxis stroke="#929B93" fontSize={11} allowDecimals={false} tickLine={false} axisLine={{ stroke: "#28302A" }} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "#151A17",
                      borderColor: "#343F37",
                      color: "#E8EDE8",
                      fontSize: 12,
                      fontFamily: "JetBrains Mono, monospace",
                    }}
                  />
                  <Bar dataKey="value" fill="#B7E36B" radius={[2, 2, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </Panel>
      </div>

      {/* Recent Investigations Table */}
      <Panel className="overflow-hidden">
        <div className="px-4 py-3 border-b border-border-subtle flex items-center justify-between bg-bg-surface">
          <SectionLabel>Recent Investigations</SectionLabel>
          <span className="text-[11px] text-text-muted font-mono">{data.recent_investigations.length} shown</span>
        </div>
        {data.recent_investigations.length === 0 ? (
          <div className="p-8">
            <EmptyState
              icon={<CheckCircle2 className="w-7 h-7" />}
              title="No investigations executed yet"
              description="Open the Incident Workspace to submit an alert or generate a simulated logistics fault bundle."
              action={
                <button
                  onClick={onNavigateWorkspace}
                  className="px-3 py-1.5 text-xs font-mono rounded bg-accent text-accent-ink hover:bg-accent-hover"
                >
                  Open Incident Workspace
                </button>
              }
            />
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-bg-elevated text-[10px] font-mono text-text-muted uppercase tracking-wider">
                <tr>
                  <th className="px-4 py-2.5">Investigation</th>
                  <th className="px-4 py-2.5">Bundle / Domain</th>
                  <th className="px-4 py-2.5">Severity</th>
                  <th className="px-4 py-2.5">Status</th>
                  <th className="px-4 py-2.5">Verdict</th>
                  <th className="px-4 py-2.5">Tokens · Elapsed</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border-subtle">
                {data.recent_investigations.map((inv) => (
                  <tr
                    key={inv.id}
                    onClick={() => onSelectInvestigation(inv.id)}
                    className="hover:bg-bg-hover cursor-pointer transition-colors"
                  >
                    <td className="px-4 py-3 font-mono text-accent flex items-center gap-2">
                      {inv.id}
                      {inv.replay_mode && <ReplayBadge />}
                    </td>
                    <td className="px-4 py-3 font-mono text-text-secondary">
                      <div>{inv.bundle_id}</div>
                      {inv.failure_domain && <div className="text-[10px] text-text-muted">{inv.failure_domain}</div>}
                    </td>
                    <td className="px-4 py-3">
                      <SeverityBadge severity={inv.severity} />
                    </td>
                    <td className="px-4 py-3 font-mono text-text-primary">{inv.state}</td>
                    <td className="px-4 py-3">
                      <VerdictBadge verdict={inv.verdict} />
                    </td>
                    <td className="px-4 py-3 font-mono text-text-secondary tabular-nums">
                      {inv.budget_usage.tokens.toLocaleString()} tok · {inv.budget_usage.elapsed_seconds}s
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>
    </div>
  );
}
