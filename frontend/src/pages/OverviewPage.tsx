import React, { useEffect, useState } from "react";
import { ArrowRight, CheckCircle2 } from "lucide-react";
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell, CartesianGrid } from "recharts";
import { api } from "../api/client";
import type { OverviewData } from "../types/api";
import { ReplayBadge, SeverityBadge, SimulatedBadge, VerdictBadge } from "../components/Badges";
import { EmptyState, ErrorBanner, LoadingSkeleton, MetricCard, PageHeader, Panel, PrimaryButton, SectionLabel } from "../components/ui";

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
        <PageHeader title="Overview" subtitle="Loading investigation telemetry" />
        <LoadingSkeleton rows={4} />
      </div>
    );
  }
  if (error) return <ErrorBanner message={`Failed to load overview: ${error}`} />;
  if (!data) return null;

  const verdictData = Object.entries(data.by_verdict).map(([name, value]) => ({ name, value }));
  const severityEntries = Object.entries(data.by_severity).sort((a, b) => a[0].localeCompare(b[0]));
  const totalSeverity = severityEntries.reduce((acc, [, v]) => acc + v, 0);
  const verifiedCount = data.by_verdict["CONFIRMED"] || 0;
  const pendingReviewCount = data.recent_investigations.filter((i) => i.state === "AWAITING_HUMAN_REVIEW").length;
  const activeCount = data.recent_investigations.filter(
    (i) => i.state !== "AWAITING_HUMAN_REVIEW" && i.state !== "FAILED"
  ).length;
  const latest = data.recent_investigations[0];

  const pipelineStages = [
    {
      name: "OBSERVE & DETECT",
      role: "Validate alert signal, filter false alarms, classify domain and severity",
      state: latest
        ? ["INTAKE", "TRIAGE"].includes(latest.state)
          ? "active"
          : latest.state === "FAILED"
            ? "unknown"
            : "done"
        : "idle",
    },
    {
      name: "INVESTIGATE",
      role: "Form competing hypotheses and run read-only diagnostic tools",
      state: latest
        ? ["HYPOTHESIZE", "PLAN", "ACT", "EVALUATE"].includes(latest.state)
          ? "active"
          : ["CHALLENGE", "VERIFY", "REPORT", "AWAITING_HUMAN_REVIEW"].includes(latest.state)
            ? "done"
            : "idle"
        : "idle",
    },
    {
      name: "DIAGNOSE",
      role: "Challenge findings, verify evidence citations, and assemble RCA report",
      state: latest
        ? ["CHALLENGE", "VERIFY", "REPORT"].includes(latest.state)
          ? "active"
          : latest.state === "AWAITING_HUMAN_REVIEW"
            ? "done"
            : latest.state === "FAILED"
              ? "failed"
              : "idle"
        : "idle",
    },
  ];

  const sevBarColor: Record<string, string> = {
    SEV1: "bg-status-critical",
    SEV2: "bg-status-warning",
    SEV3: "bg-accent",
    SEV4: "bg-text-secondary",
    NONE: "bg-text-muted",
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Overview"
        subtitle="Level 01 read-only incident investigation workspace. Evidence-grounded root-cause analysis ending in human review."
        actions={
          <>
            <SimulatedBadge />
            <PrimaryButton onClick={onNavigateWorkspace}>
              New investigation
              <ArrowRight className="w-4 h-4" strokeWidth={1.5} />
            </PrimaryButton>
          </>
        }
      />

      {/* KPI Row — numbers only, uniform height */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <MetricCard
          label="Active incidents"
          value={data.incident_count}
          hint={`${activeCount} currently running`}
        />
        <MetricCard
          label="Total investigations"
          value={data.investigation_count}
          hint={`Avg duration ${data.avg_duration_seconds}s`}
        />
        <MetricCard
          label="Verified diagnoses"
          value={verifiedCount}
          hint={`${data.recommendations_count ?? 0} L02 recommendation(s)`}
          accent
        />
        <MetricCard
          label="Pending approvals"
          value={data.pending_approvals_count ?? pendingReviewCount}
          hint={`${data.approved_packages_count ?? 0} approved · ${data.rejected_packages_count ?? 0} rejected`}
        />
      </div>

      {/* Three-Agent Pipeline Strip */}
      <Panel className="p-5">
        <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
          <SectionLabel>Latest three-agent workflow</SectionLabel>
          {latest ? (
            <button
              onClick={() => onSelectInvestigation(latest.id)}
              className="text-xs font-mono text-text-secondary hover:text-text-primary transition-colors"
            >
              {latest.id} · {latest.state}
            </button>
          ) : (
            <span className="text-xs text-text-muted">No runs recorded yet</span>
          )}
        </div>

        <div className="grid grid-cols-1 md:grid-cols-[1fr_auto_1fr_auto_1fr] items-stretch gap-3">
          {pipelineStages.map((stage, idx) => (
            <React.Fragment key={stage.name}>
              <div
                className={`p-4 rounded-lg border ${
                  stage.state === "active"
                    ? "bg-bg-elevated border-accent/40"
                    : stage.state === "failed"
                      ? "bg-bg-elevated border-status-critical/35"
                      : "bg-bg-surface border-border-subtle"
                }`}
              >
                <div className="flex items-center justify-between gap-2 mb-1.5">
                  <span className="text-xs font-mono font-medium text-text-primary">{stage.name}</span>
                  <span
                    className={`w-1.5 h-1.5 rounded-full shrink-0 ${
                      stage.state === "active"
                        ? "bg-accent"
                        : stage.state === "done"
                          ? "bg-status-confirmed"
                          : stage.state === "failed"
                            ? "bg-status-critical"
                            : "bg-text-muted/40"
                    }`}
                  />
                </div>
                <p className="text-xs text-text-secondary leading-relaxed">{stage.role}</p>
              </div>
              {idx < 2 && (
                <div className="hidden md:flex items-center justify-center text-text-muted">
                  <ArrowRight className="w-4 h-4" strokeWidth={1.5} />
                </div>
              )}
            </React.Fragment>
          ))}
        </div>
      </Panel>

      {/* Asymmetric Data Row: One Main Chart + Ranked Severity List */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <Panel className="lg:col-span-2 p-5">
          <div className="flex items-center justify-between mb-4">
            <SectionLabel>Investigation outcomes</SectionLabel>
            <span className="text-xs font-mono text-text-muted">{data.investigation_count} total</span>
          </div>
          {verdictData.length === 0 ? (
            <div className="h-56 flex items-center justify-center text-xs text-text-muted">
              No completed investigations yet.
            </div>
          ) : (
            <div className="h-56">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={verdictData} margin={{ top: 8, right: 8, left: -16, bottom: 0 }}>
                  <CartesianGrid stroke="rgba(237,237,237,0.06)" vertical={false} />
                  <XAxis
                    dataKey="name"
                    stroke="#85858b"
                    fontSize={11}
                    tickLine={false}
                    axisLine={{ stroke: "rgba(237,237,237,0.08)" }}
                  />
                  <YAxis
                    stroke="#85858b"
                    fontSize={11}
                    allowDecimals={false}
                    tickLine={false}
                    axisLine={false}
                  />
                  <Tooltip
                    cursor={{ fill: "rgba(237,237,237,0.04)" }}
                    contentStyle={{
                      backgroundColor: "#232325",
                      borderColor: "rgba(237,237,237,0.14)",
                      borderRadius: 8,
                      color: "#ededed",
                      fontSize: 12,
                      fontFamily: "JetBrains Mono, monospace",
                    }}
                  />
                  <Bar dataKey="value" radius={[6, 6, 0, 0]} maxBarSize={56}>
                    {verdictData.map((entry, idx) => (
                      <Cell
                        key={idx}
                        fill={entry.name === "CONFIRMED" ? "#2dd4bf" : "#3a3a3f"}
                      />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </Panel>

        <Panel className="p-5 flex flex-col">
          <div className="flex items-center justify-between mb-4">
            <SectionLabel>Severity distribution</SectionLabel>
            <span className="text-xs font-mono text-text-muted">{totalSeverity} classified</span>
          </div>
          {severityEntries.length === 0 ? (
            <div className="flex-1 flex items-center justify-center text-xs text-text-muted">
              No severity data yet.
            </div>
          ) : (
            <div className="space-y-4">
              {severityEntries.map(([sev, count]) => {
                const pct = totalSeverity > 0 ? Math.round((count / totalSeverity) * 100) : 0;
                return (
                  <div key={sev} className="space-y-1.5">
                    <div className="flex items-center justify-between text-xs">
                      <SeverityBadge severity={sev} />
                      <span className="font-mono text-text-secondary tabular-nums">
                        {count} ({pct}%)
                      </span>
                    </div>
                    <div className="h-1.5 bg-bg-elevated rounded-full overflow-hidden">
                      <div
                        className={`h-full rounded-full ${sevBarColor[sev] || "bg-text-muted"}`}
                        style={{ width: `${pct}%` }}
                      />
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </Panel>
      </div>

      {/* Recent Investigations Table */}
      <Panel className="overflow-hidden">
        <div className="px-5 py-3.5 border-b border-border-subtle flex items-center justify-between">
          <SectionLabel>Recent investigations</SectionLabel>
          <span className="text-xs font-mono text-text-muted">{data.recent_investigations.length} shown</span>
        </div>
        {data.recent_investigations.length === 0 ? (
          <div className="p-6">
            <EmptyState
              icon={<CheckCircle2 className="w-6 h-6" strokeWidth={1.5} />}
              title="No investigations executed yet"
              description="Open the Incident Workspace to launch an alert investigation or generate a simulated logistics fault bundle."
              action={
                <PrimaryButton onClick={onNavigateWorkspace}>Open Incident Workspace</PrimaryButton>
              }
            />
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-border-subtle text-text-muted">
                <tr>
                  <th className="px-5 py-3 font-medium">Investigation</th>
                  <th className="px-5 py-3 font-medium">Bundle</th>
                  <th className="px-5 py-3 font-medium">Severity</th>
                  <th className="px-5 py-3 font-medium">State</th>
                  <th className="px-5 py-3 font-medium">Verdict</th>
                  <th className="px-5 py-3 font-medium text-right">Usage</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border-subtle">
                {data.recent_investigations.map((inv) => (
                  <tr
                    key={inv.id}
                    onClick={() => onSelectInvestigation(inv.id)}
                    className="hover:bg-bg-elevated/60 cursor-pointer transition-colors duration-150"
                  >
                    <td className="px-5 py-3.5 font-mono text-text-primary">
                      <div className="flex items-center gap-2">
                        <span>{inv.id}</span>
                        {inv.replay_mode && <ReplayBadge />}
                      </div>
                    </td>
                    <td className="px-5 py-3.5 font-mono text-text-secondary">
                      <div>{inv.bundle_id}</div>
                      {inv.failure_domain && (
                        <div className="text-[11px] text-text-muted mt-0.5">{inv.failure_domain}</div>
                      )}
                    </td>
                    <td className="px-5 py-3.5">
                      <SeverityBadge severity={inv.severity} />
                    </td>
                    <td className="px-5 py-3.5 font-mono text-text-secondary">{inv.state}</td>
                    <td className="px-5 py-3.5">
                      <VerdictBadge verdict={inv.verdict} />
                    </td>
                    <td className="px-5 py-3.5 font-mono text-text-secondary text-right tabular-nums">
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
