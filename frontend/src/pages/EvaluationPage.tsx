import React, { useEffect, useState } from "react";
import { Play, BarChart3 } from "lucide-react";
import { BarChart, Bar, XAxis, YAxis, Tooltip, Legend, ResponsiveContainer, CartesianGrid } from "recharts";
import { api } from "../api/client";
import type { EvaluationReport } from "../types/api";
import { EmptyState, ErrorBanner, LoadingSkeleton, PageHeader, Panel, PrimaryButton, SectionLabel } from "../components/ui";

export function EvaluationPage() {
  const [reports, setReports] = useState<EvaluationReport[]>([]);
  const [selectedId, setSelectedId] = useState<string>("");
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [replayMode, setReplayMode] = useState(false);
  const [repeats, setRepeats] = useState(1);
  const [error, setError] = useState<string | null>(null);

  const load = () => {
    setLoading(true);
    api
      .listEvaluationResults()
      .then((res) => {
        setReports(res);
        if (res.length > 0 && !selectedId) {
          setSelectedId(res[0].id);
        }
        setError(null);
      })
      .catch((e) => setError(e instanceof Error ? e.message : "Failed to load evaluation results"))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
  }, []);

  const handleRun = async () => {
    setRunning(true);
    setError(null);
    try {
      const rep = await api.runEvaluation(repeats, replayMode);
      setReports((prev) => [rep, ...prev.filter((x) => x.id !== rep.id)]);
      setSelectedId(rep.id);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Evaluation failed");
    } finally {
      setRunning(false);
    }
  };

  const latest = reports.find((r) => r.id === selectedId) || reports[0];
  const chartData = latest
    ? [
        {
          metric: "Root-cause acc",
          agent: Math.round((latest.summaries.find((s) => s.runner_type === "adaptive_agent")?.root_cause_accuracy || 0) * 100),
          baseline: Math.round((latest.summaries.find((s) => s.runner_type === "fixed_baseline")?.root_cause_accuracy || 0) * 100),
        },
        {
          metric: "Held-out acc",
          agent: Math.round((latest.summaries.find((s) => s.runner_type === "adaptive_agent")?.held_out_accuracy || 0) * 100),
          baseline: Math.round((latest.summaries.find((s) => s.runner_type === "fixed_baseline")?.held_out_accuracy || 0) * 100),
        },
        {
          metric: "Evidence cov",
          agent: Math.round((latest.summaries.find((s) => s.runner_type === "adaptive_agent")?.evidence_coverage_ratio || 0) * 100),
          baseline: Math.round((latest.summaries.find((s) => s.runner_type === "fixed_baseline")?.evidence_coverage_ratio || 0) * 100),
        },
        {
          metric: "Valid citations",
          agent: Math.round((latest.summaries.find((s) => s.runner_type === "adaptive_agent")?.valid_citation_ratio || 0) * 100),
          baseline: Math.round((latest.summaries.find((s) => s.runner_type === "fixed_baseline")?.valid_citation_ratio || 0) * 100),
        },
        {
          metric: "Consistency",
          agent: Math.round((latest.summaries.find((s) => s.runner_type === "adaptive_agent")?.consistency_rate || 0) * 100),
          baseline: Math.round((latest.summaries.find((s) => s.runner_type === "fixed_baseline")?.consistency_rate || 0) * 100),
        },
      ]
    : [];

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Benchmark"
        title="Evaluation"
        subtitle="Compare the adaptive multi-agent workflow against the fixed-sequence baseline across persisted scenarios."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            {reports.length > 0 && (
              <select
                aria-label="Evaluation Run"
                value={latest?.id || ""}
                onChange={(e) => setSelectedId(e.target.value)}
                className="h-9 bg-bg-elevated border border-border-subtle rounded-lg px-2.5 text-xs font-mono text-text-primary focus:outline-none focus:border-accent"
              >
                {reports.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.id} ({r.repeats}x · {new Date(r.created_at).toLocaleDateString()})
                  </option>
                ))}
              </select>
            )}
            <select
              aria-label="Repeats"
              value={repeats}
              onChange={(e) => setRepeats(Number(e.target.value))}
              className="h-9 bg-bg-elevated border border-border-subtle rounded-lg px-2.5 text-xs font-mono text-text-primary focus:outline-none focus:border-accent"
            >
              <option value={1}>1x</option>
              <option value={3}>3x</option>
            </select>
            <label className="inline-flex items-center gap-2 text-xs text-text-secondary px-2 cursor-pointer">
              <input
                type="checkbox"
                checked={replayMode}
                onChange={(e) => setReplayMode(e.target.checked)}
                className="rounded border-border-strong bg-bg-elevated accent-[#2dd4bf]"
              />
              Replay
            </label>
            <PrimaryButton onClick={handleRun} disabled={running}>
              <Play className="w-3.5 h-3.5" strokeWidth={1.5} />
              {running ? `Running (${repeats}x)...` : "Run evaluation"}
            </PrimaryButton>
          </div>
        }
      />

      {error && <ErrorBanner message={error} />}

      {loading ? (
        <LoadingSkeleton rows={3} />
      ) : !latest ? (
        <EmptyState
          icon={<BarChart3 className="w-6 h-6" strokeWidth={1.5} />}
          title="No evaluation runs recorded yet"
          description='Click "Run evaluation" to benchmark the adaptive agent against the fixed baseline.'
        />
      ) : (
        <>
          <Panel className="p-6">
            <div className="flex items-center justify-between mb-4">
              <SectionLabel>Adaptive agent vs fixed baseline (%)</SectionLabel>
              <span className="text-xs font-mono text-text-muted">{latest.id}</span>
            </div>
            <div className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={chartData} margin={{ top: 8, right: 8, left: -16, bottom: 0 }}>
                  <CartesianGrid stroke="rgba(237,237,237,0.06)" vertical={false} />
                  <XAxis
                    dataKey="metric"
                    stroke="#85858b"
                    fontSize={11}
                    tickLine={false}
                    axisLine={{ stroke: "rgba(237,237,237,0.08)" }}
                  />
                  <YAxis
                    stroke="#85858b"
                    fontSize={11}
                    domain={[0, 100]}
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
                  <Legend wrapperStyle={{ fontSize: 12, fontFamily: "Inter, sans-serif" }} />
                  <Bar dataKey="agent" name="Adaptive agent" fill="#2dd4bf" radius={[6, 6, 0, 0]} maxBarSize={36} />
                  <Bar dataKey="baseline" name="Fixed baseline" fill="#3a3a3f" radius={[6, 6, 0, 0]} maxBarSize={36} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </Panel>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {latest.summaries.map((s) => (
              <Panel key={s.runner_type} className="p-5 space-y-4">
                <div className="flex items-center justify-between border-b border-border-subtle pb-3">
                  <span className="text-sm font-mono font-medium text-text-primary">{s.runner_type}</span>
                  <span className="text-xs font-mono text-text-muted tabular-nums">{s.total_runs} runs</span>
                </div>
                <div className="grid grid-cols-2 gap-3 text-xs font-mono text-text-secondary tabular-nums">
                  <div className="flex justify-between pr-2">
                    <span className="text-text-muted">Root-cause</span>
                    <span className="text-text-primary">{(s.root_cause_accuracy * 100).toFixed(1)}%</span>
                  </div>
                  <div className="flex justify-between pr-2">
                    <span className="text-text-muted">Held-out</span>
                    <span className="text-text-primary">{(s.held_out_accuracy * 100).toFixed(1)}%</span>
                  </div>
                  <div className="flex justify-between pr-2">
                    <span className="text-text-muted">Evidence cov</span>
                    <span className="text-text-primary">{(s.evidence_coverage_ratio * 100).toFixed(1)}%</span>
                  </div>
                  <div className="flex justify-between pr-2">
                    <span className="text-text-muted">False pos</span>
                    <span className="text-text-primary">{(s.false_positive_rate * 100).toFixed(1)}%</span>
                  </div>
                  <div className="flex justify-between pr-2">
                    <span className="text-text-muted">Abstention</span>
                    <span className="text-text-primary">{(s.abstention_accuracy * 100).toFixed(1)}%</span>
                  </div>
                  <div className="flex justify-between pr-2">
                    <span className="text-text-muted">Avg tools</span>
                    <span className="text-text-primary">{s.avg_tool_calls.toFixed(1)}</span>
                  </div>
                  <div className="flex justify-between pr-2">
                    <span className="text-text-muted">Avg tokens</span>
                    <span className="text-text-primary">{s.avg_tokens.toFixed(0)}</span>
                  </div>
                  <div className="flex justify-between pr-2">
                    <span className="text-text-muted">Avg latency</span>
                    <span className="text-text-primary">{s.avg_latency_seconds.toFixed(2)}s</span>
                  </div>
                </div>
              </Panel>
            ))}
          </div>
        </>
      )}
    </div>
  );
}
