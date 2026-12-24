import React, { useEffect, useState } from "react";
import { Activity, Clock, Cpu, AlertCircle, ArrowRight } from "lucide-react";
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell } from "recharts";
import { api } from "../api/client";
import type { OverviewData } from "../types/api";
import { ReplayBadge, SeverityBadge, VerdictBadge } from "../components/Badges";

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
    return <div className="p-6 text-sm text-text-secondary">Loading platform overview...</div>;
  }
  if (error) {
    return (
      <div className="p-6 bg-red-500/10 border border-red-500/30 rounded-lg text-sm text-red-300 flex items-center gap-2">
        <AlertCircle className="w-4 h-4" />
        Failed to load overview: {error}
      </div>
    );
  }
  if (!data) return null;

  const verdictData = Object.entries(data.by_verdict).map(([name, value]) => ({ name, value }));
  const severityData = Object.entries(data.by_severity).map(([name, value]) => ({ name, value }));

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold tracking-tight">Platform Overview</h1>
          <p className="text-sm text-text-secondary">
            Level 01 Autonomous Incident Intelligence — Observe, Detect, Investigate, Diagnose
          </p>
        </div>
        <button
          onClick={onNavigateWorkspace}
          className="inline-flex items-center gap-2 px-3.5 py-2 text-sm font-medium rounded-md bg-accent hover:bg-accent-hover text-white transition-colors"
        >
          New Investigation <ArrowRight className="w-4 h-4" />
        </button>
      </div>

      {/* KPI Row */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-bg-surface border border-border-subtle rounded-lg p-4">
          <div className="flex items-center justify-between text-xs text-text-secondary uppercase tracking-wider">
            <span>Incidents</span>
            <Activity className="w-4 h-4 text-accent" />
          </div>
          <div className="mt-2 text-2xl font-semibold font-mono">{data.incident_count}</div>
        </div>
        <div className="bg-bg-surface border border-border-subtle rounded-lg p-4">
          <div className="flex items-center justify-between text-xs text-text-secondary uppercase tracking-wider">
            <span>Investigations</span>
            <Activity className="w-4 h-4 text-emerald-400" />
          </div>
          <div className="mt-2 text-2xl font-semibold font-mono">{data.investigation_count}</div>
        </div>
        <div className="bg-bg-surface border border-border-subtle rounded-lg p-4">
          <div className="flex items-center justify-between text-xs text-text-secondary uppercase tracking-wider">
            <span>Avg Duration</span>
            <Clock className="w-4 h-4 text-amber-400" />
          </div>
          <div className="mt-2 text-2xl font-semibold font-mono">{data.avg_duration_seconds}s</div>
        </div>
        <div className="bg-bg-surface border border-border-subtle rounded-lg p-4">
          <div className="flex items-center justify-between text-xs text-text-secondary uppercase tracking-wider">
            <span>Total Tokens</span>
            <Cpu className="w-4 h-4 text-blue-400" />
          </div>
          <div className="mt-2 text-2xl font-semibold font-mono">{data.total_tokens.toLocaleString()}</div>
        </div>
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="bg-bg-surface border border-border-subtle rounded-lg p-4">
          <h2 className="text-sm font-medium text-text-secondary mb-3">Verdict Distribution</h2>
          {verdictData.length === 0 ? (
            <div className="h-44 flex items-center justify-center text-xs text-text-muted">No completed investigations yet.</div>
          ) : (
            <div className="h-44">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={verdictData}>
                  <XAxis dataKey="name" stroke="#94A3B8" fontSize={11} />
                  <YAxis stroke="#94A3B8" fontSize={11} allowDecimals={false} />
                  <Tooltip contentStyle={{ backgroundColor: "#11161F", borderColor: "#2C374B", fontSize: 12 }} />
                  <Bar dataKey="value" radius={[4, 4, 0, 0]}>
                    {verdictData.map((entry, idx) => (
                      <Cell
                        key={idx}
                        fill={
                          entry.name === "CONFIRMED"
                            ? "#10B981"
                            : entry.name === "UNCONFIRMED"
                              ? "#F59E0B"
                              : "#3B82F6"
                        }
                      />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        <div className="bg-bg-surface border border-border-subtle rounded-lg p-4">
          <h2 className="text-sm font-medium text-text-secondary mb-3">Severity Breakdown</h2>
          {severityData.length === 0 ? (
            <div className="h-44 flex items-center justify-center text-xs text-text-muted">No severity data yet.</div>
          ) : (
            <div className="h-44">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={severityData}>
                  <XAxis dataKey="name" stroke="#94A3B8" fontSize={11} />
                  <YAxis stroke="#94A3B8" fontSize={11} allowDecimals={false} />
                  <Tooltip contentStyle={{ backgroundColor: "#11161F", borderColor: "#2C374B", fontSize: 12 }} />
                  <Bar dataKey="value" fill="#3B82F6" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>
      </div>

      {/* Recent Investigations Table */}
      <div className="bg-bg-surface border border-border-subtle rounded-lg overflow-hidden">
        <div className="px-4 py-3 border-b border-border-subtle flex items-center justify-between">
          <h2 className="text-sm font-medium">Recent Investigations</h2>
          <span className="text-xs text-text-muted font-mono">{data.recent_investigations.length} shown</span>
        </div>
        {data.recent_investigations.length === 0 ? (
          <div className="p-8 text-center text-sm text-text-muted">
            No investigations run yet. Go to the Incident Workspace to generate or submit an incident.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-bg-elevated text-xs text-text-secondary uppercase">
                <tr>
                  <th className="px-4 py-2.5">ID</th>
                  <th className="px-4 py-2.5">Bundle</th>
                  <th className="px-4 py-2.5">State</th>
                  <th className="px-4 py-2.5">Severity</th>
                  <th className="px-4 py-2.5">Verdict</th>
                  <th className="px-4 py-2.5">Tokens / Time</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border-subtle">
                {data.recent_investigations.map((inv) => (
                  <tr
                    key={inv.id}
                    onClick={() => onSelectInvestigation(inv.id)}
                    className="hover:bg-bg-hover cursor-pointer transition-colors"
                  >
                    <td className="px-4 py-3 font-mono text-xs text-accent flex items-center gap-2">
                      {inv.id}
                      {inv.replay_mode && <ReplayBadge />}
                    </td>
                    <td className="px-4 py-3 font-mono text-xs text-text-secondary">{inv.bundle_id}</td>
                    <td className="px-4 py-3 font-mono text-xs">{inv.state}</td>
                    <td className="px-4 py-3"><SeverityBadge severity={inv.severity} /></td>
                    <td className="px-4 py-3"><VerdictBadge verdict={inv.verdict} /></td>
                    <td className="px-4 py-3 font-mono text-xs text-text-secondary">
                      {inv.budget_usage.tokens.toLocaleString()} tok / {inv.budget_usage.elapsed_seconds}s
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
