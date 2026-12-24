import React, { useEffect, useState } from "react";
import { Play, BarChart3 } from "lucide-react";
import { BarChart, Bar, XAxis, YAxis, Tooltip, Legend, ResponsiveContainer } from "recharts";
import { api } from "../api/client";
import type { EvaluationReport } from "../types/api";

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
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold tracking-tight">Evaluation Benchmark</h1>
          <p className="text-sm text-text-secondary">
            Adaptive TRACEON Agent vs Fixed-Sequence Baseline across all scenarios (3x repeat runs).
          </p>
        </div>
        <button
          onClick={handleRun}
          disabled={running}
          className="inline-flex items-center gap-2 px-4 py-2 text-sm font-medium rounded-md bg-accent hover:bg-accent-hover disabled:opacity-50 text-white"
        >
          <Play className="w-4 h-4" />
          {running ? "Running Suite (3x)..." : "Run Evaluation Suite"}
        </button>
      </div>

      {error && <div className="p-3 bg-red-500/10 border border-red-500/30 rounded text-sm text-red-300">{error}</div>}

      {!latest ? (
        <div className="p-10 text-center text-sm text-text-muted bg-bg-surface border border-border-subtle rounded-lg">
          <BarChart3 className="w-8 h-8 mx-auto mb-2 text-text-muted" />
          No evaluation runs recorded yet. Click "Run Evaluation Suite" to benchmark adaptive agent vs fixed baseline.
        </div>
      ) : (
        <>
          <div className="bg-bg-surface border border-border-subtle rounded-lg p-5">
            <h2 className="text-sm font-medium text-text-secondary mb-4">Agent vs Baseline (%)</h2>
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={chartData}>
                  <XAxis dataKey="metric" stroke="#94A3B8" fontSize={12} />
                  <YAxis stroke="#94A3B8" fontSize={12} domain={[0, 100]} />
                  <Tooltip contentStyle={{ backgroundColor: "#11161F", borderColor: "#2C374B" }} />
                  <Legend />
                  <Bar dataKey="agent" name="Adaptive Agent" fill="#3B82F6" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="baseline" name="Fixed Baseline" fill="#64748B" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {latest.summaries.map((s) => (
              <div key={s.runner_type} className="bg-bg-surface border border-border-subtle rounded-lg p-4 space-y-2 text-xs font-mono">
                <div className="text-sm font-semibold text-text-primary">{s.runner_type}</div>
                <div className="grid grid-cols-2 gap-2 text-text-secondary">
                  <div>Total Runs: {s.total_runs}</div>
                  <div>False Positive Rate: {(s.false_positive_rate * 100).toFixed(1)}%</div>
                  <div>Abstention Acc: {(s.abstention_accuracy * 100).toFixed(1)}%</div>
                  <div>Avg Tool Calls: {s.avg_tool_calls.toFixed(1)}</div>
                  <div>Avg Tokens: {s.avg_tokens.toFixed(0)}</div>
                  <div>Avg Latency: {s.avg_latency_seconds.toFixed(2)}s</div>
                </div>
              </div>
            ))}
          </div>
        </>
      )}
    </div>
  );
}
