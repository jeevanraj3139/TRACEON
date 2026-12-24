import React, { useEffect, useState } from "react";
import { Play, BarChart3 } from "lucide-react";
import { BarChart, Bar, XAxis, YAxis, Tooltip, Legend, ResponsiveContainer } from "recharts";
import { api } from "../api/client";
import type { EvaluationReport } from "../types/api";
import { EmptyState, ErrorBanner, PageHeader, Panel, SectionLabel } from "../components/ui";

export function EvaluationPage() {
  const [reports, setReports] = useState<EvaluationReport[]>([]);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = () => {
    api
      .listEvaluationResults()
      .then(setReports)
      .catch((e) => setError(e.message));
  };

  useEffect(() => {
    load();
  }, []);

  const handleRun = async () => {
    setRunning(true);
    setError(null);
    try {
      const rep = await api.runEvaluation(3, true);
      setReports((prev) => [rep, ...prev]);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Evaluation failed");
    } finally {
      setRunning(false);
    }
  };

  const latest = reports[0];
  const chartData = latest
    ? [
        {
          metric: "Root-Cause Acc",
          agent: Math.round((latest.summaries.find((s) => s.runner_type === "adaptive_agent")?.root_cause_accuracy || 0) * 100),
          baseline: Math.round((latest.summaries.find((s) => s.runner_type === "fixed_baseline")?.root_cause_accuracy || 0) * 100),
        },
        {
          metric: "Held-Out Acc",
          agent: Math.round((latest.summaries.find((s) => s.runner_type === "adaptive_agent")?.held_out_accuracy || 0) * 100),
          baseline: Math.round((latest.summaries.find((s) => s.runner_type === "fixed_baseline")?.held_out_accuracy || 0) * 100),
        },
        {
          metric: "Evidence Cov",
          agent: Math.round((latest.summaries.find((s) => s.runner_type === "adaptive_agent")?.evidence_coverage_ratio || 0) * 100),
          baseline: Math.round((latest.summaries.find((s) => s.runner_type === "fixed_baseline")?.evidence_coverage_ratio || 0) * 100),
        },
        {
          metric: "Valid Citations",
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
        eyebrow="BENCHMARK & ABLATION"
        title="Evaluation"
        subtitle="Adaptive TRACEON multi-agent workflow vs Fixed-Sequence Baseline across all scenarios."
        actions={
          <button
            onClick={handleRun}
            disabled={running}
            className="inline-flex items-center gap-2 px-4 py-2 text-xs font-mono font-semibold uppercase tracking-wider rounded bg-accent hover:bg-accent-hover disabled:opacity-50 text-accent-ink transition-colors"
          >
            <Play className="w-3.5 h-3.5" />
            {running ? "Running Suite (3x)..." : "Run Evaluation Suite"}
          </button>
        }
      />

      {error && <ErrorBanner message={error} />}

      {!latest ? (
        <EmptyState
          icon={<BarChart3 className="w-8 h-8" />}
          title="No evaluation runs recorded yet"
          description='Click "Run Evaluation Suite" to benchmark the adaptive agent against the fixed baseline.'
        />
      ) : (
        <>
          <Panel className="p-5">
            <div className="flex items-center justify-between mb-4">
              <SectionLabel>Adaptive Agent vs Fixed Baseline (%)</SectionLabel>
              <span className="text-[11px] font-mono text-text-muted">Run ID: {latest.id}</span>
            </div>
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={chartData}>
                  <XAxis dataKey="metric" stroke="#929B93" fontSize={11} tickLine={false} axisLine={{ stroke: "#28302A" }} />
                  <YAxis stroke="#929B93" fontSize={11} domain={[0, 100]} tickLine={false} axisLine={{ stroke: "#28302A" }} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "#151A17",
                      borderColor: "#343F37",
                      color: "#E8EDE8",
                      fontSize: 12,
                      fontFamily: "JetBrains Mono, monospace",
                    }}
                  />
                  <Legend wrapperStyle={{ fontSize: 12, fontFamily: "JetBrains Mono, monospace" }} />
                  <Bar dataKey="agent" name="Adaptive Agent" fill="#B7E36B" radius={[2, 2, 0, 0]} />
                  <Bar dataKey="baseline" name="Fixed Baseline" fill="#626B64" radius={[2, 2, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </Panel>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {latest.summaries.map((s) => (
              <Panel key={s.runner_type} className="p-4 space-y-3 text-xs font-mono">
                <div className="flex items-center justify-between border-b border-border-subtle pb-2">
                  <span className="text-sm font-semibold text-accent">{s.runner_type}</span>
                  <span className="text-text-muted">{s.total_runs} runs</span>
                </div>
                <div className="grid grid-cols-2 gap-2.5 text-text-secondary tabular-nums">
                  <div>Root-Cause Acc: {(s.root_cause_accuracy * 100).toFixed(1)}%</div>
                  <div>Held-Out Acc: {(s.held_out_accuracy * 100).toFixed(1)}%</div>
                  <div>Evidence Cov: {(s.evidence_coverage_ratio * 100).toFixed(1)}%</div>
                  <div>False Positive Rate: {(s.false_positive_rate * 100).toFixed(1)}%</div>
                  <div>Abstention Acc: {(s.abstention_accuracy * 100).toFixed(1)}%</div>
                  <div>Avg Tool Calls: {s.avg_tool_calls.toFixed(1)}</div>
                  <div>Avg Tokens: {s.avg_tokens.toFixed(0)}</div>
                  <div>Avg Latency: {s.avg_latency_seconds.toFixed(2)}s</div>
                </div>
              </Panel>
            ))}
          </div>
        </>
      )}
    </div>
  );
}
