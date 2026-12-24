import React, { useEffect, useState } from "react";
import { Download, CheckCircle2, XCircle, HelpCircle, ShieldCheck } from "lucide-react";
import { api } from "../api/client";
import type { DiagnosticReport, HumanReview, HumanReviewDecision } from "../types/api";
import { SeverityBadge, SimulatedBadge, VerdictBadge } from "../components/Badges";

interface Props {
  investigationId: string;
  onJumpEvidence: (evidenceId: string) => void;
}

export function ReportPage({ investigationId, onJumpEvidence }: Props) {
  const [report, setReport] = useState<DiagnosticReport | null>(null);
  const [reviews, setReviews] = useState<HumanReview[]>([]);
  const [reviewer, setReviewer] = useState("sre-operator");
  const [note, setNote] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const load = async () => {
    try {
      const [rep, revs] = await Promise.all([
        api.getReport(investigationId),
        api.listReviews(investigationId),
      ]);
      setReport(rep);
      setReviews(revs);
      setError(null);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Report not available yet.");
    }
  };

  useEffect(() => {
    load();
  }, [investigationId]);

  const handleExportJson = () => {
    if (!report) return;
    const blob = new Blob([JSON.stringify(report, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${investigationId}-report.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleExportMarkdown = async () => {
    const md = await api.getReportMarkdown(investigationId);
    const blob = new Blob([md], { type: "text/markdown" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${investigationId}-report.md`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const submitDecision = async (decision: HumanReviewDecision) => {
    setSaving(true);
    try {
      await api.submitReview(investigationId, { decision, reviewer, note });
      setNote("");
      await load();
    } finally {
      setSaving(false);
    }
  };

  if (error) return <div className="p-6 text-sm text-amber-300 bg-amber-500/10 border border-amber-500/30 rounded-lg">{error}</div>;
  if (!report) return <div className="p-6 text-sm text-text-secondary">Loading diagnostic report...</div>;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex flex-wrap items-center gap-2.5">
          <h1 className="text-xl font-semibold tracking-tight">Diagnostic Report</h1>
          <VerdictBadge verdict={report.verdict} />
          <SeverityBadge severity={report.severity} />
          {report.simulated && <SimulatedBadge />}
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={handleExportMarkdown}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded bg-bg-surface border border-border-strong hover:bg-bg-hover"
          >
            <Download className="w-3.5 h-3.5" /> Export Markdown
          </button>
          <button
            onClick={handleExportJson}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded bg-bg-surface border border-border-strong hover:bg-bg-hover"
          >
            <Download className="w-3.5 h-3.5" /> Export JSON
          </button>
        </div>
      </div>

      {/* Summary Grid */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="bg-bg-surface border border-border-subtle rounded-lg p-4 space-y-1">
          <div className="text-xs text-text-secondary uppercase">Classification & Component</div>
          <div className="font-mono text-sm font-medium">{report.classification}</div>
          <div className="text-xs text-text-muted font-mono">First affected: {report.first_affected_component}</div>
        </div>
        <div className="bg-bg-surface border border-border-subtle rounded-lg p-4 space-y-1">
          <div className="text-xs text-text-secondary uppercase">Heuristic Confidence</div>
          <div className="font-mono text-sm font-semibold text-accent">
            {report.confidence.level} ({(report.confidence.score * 100).toFixed(0)}%)
          </div>
          <div className="text-[11px] text-text-muted">{report.confidence.note}</div>
        </div>
        <div className="bg-bg-surface border border-border-subtle rounded-lg p-4 space-y-1">
          <div className="text-xs text-text-secondary uppercase">Blast Radius</div>
          <div className="flex flex-wrap gap-1 pt-1">
            {report.blast_radius.length === 0 ? (
              <span className="text-xs text-text-muted">None</span>
            ) : (
              report.blast_radius.map((b) => (
                <span key={b} className="px-1.5 py-0.5 text-[11px] font-mono rounded bg-bg-elevated border border-border-subtle">
                  {b}
                </span>
              ))
            )}
          </div>
        </div>
      </div>

      {/* Root Causes with clickable evidence chips */}
      <div className="bg-bg-surface border border-border-subtle rounded-lg p-5 space-y-3">
        <h2 className="text-sm font-semibold uppercase tracking-wider text-text-secondary">Verified Root-Cause Claims</h2>
        {report.root_causes.length === 0 ? (
          <p className="text-sm text-text-muted">No verified root-cause claims produced.</p>
        ) : (
          report.root_causes.map((c) => (
            <div key={c.id} className="p-3 bg-bg-elevated border border-border-subtle rounded-md space-y-2">
              <div className="flex items-center justify-between gap-2">
                <span className="font-mono text-xs text-text-muted">{c.id}</span>
                <span
                  className={`inline-flex items-center gap-1 px-2 py-0.5 text-[11px] font-mono rounded ${
                    c.verified ? "bg-emerald-500/15 text-emerald-400" : "bg-amber-500/15 text-amber-400"
                  }`}
                >
                  <ShieldCheck className="w-3 h-3" /> {c.verification_status}
                </span>
              </div>
              <p className="text-sm text-text-primary">{c.statement}</p>
              <div className="flex flex-wrap gap-1.5">
                {c.evidence_ids.map((eid) => (
                  <button
                    key={eid}
                    onClick={() => onJumpEvidence(eid)}
                    className="px-2 py-0.5 text-xs font-mono rounded bg-accent/15 text-accent hover:bg-accent/25"
                  >
                    {eid}
                  </button>
                ))}
              </div>
            </div>
          ))
        )}
        <div className="pt-2 border-t border-border-subtle text-sm">
          <span className="font-medium text-text-secondary">Symptom vs Actual Cause: </span>
          <span className="text-text-primary">{report.symptom_vs_actual_cause}</span>
        </div>
      </div>

      {/* Confidence Breakdown & Severity Rules */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="bg-bg-surface border border-border-subtle rounded-lg p-4 space-y-2">
          <h3 className="text-xs font-semibold uppercase tracking-wider text-text-secondary">Confidence Breakdown</h3>
          <ul className="space-y-1 text-xs font-mono text-text-secondary">
            {report.confidence.factors.map((f, i) => (
              <li key={i}>• {f}</li>
            ))}
          </ul>
        </div>
        <div className="bg-bg-surface border border-border-subtle rounded-lg p-4 space-y-2">
          <h3 className="text-xs font-semibold uppercase tracking-wider text-text-secondary">Severity Rules Fired</h3>
          <ul className="space-y-1 text-xs">
            {report.severity_rules_fired.map((r) => (
              <li key={r.rule_id} className="flex items-center justify-between gap-2">
                <span className={r.matched ? "text-text-primary" : "text-text-muted"}>
                  <span className="font-mono">{r.rule_id}</span>: {r.description}
                </span>
                <span className={`font-mono ${r.matched ? "text-amber-400" : "text-text-muted"}`}>
                  {r.matched ? "MATCHED" : "NO"}
                </span>
              </li>
            ))}
          </ul>
        </div>
      </div>

      {/* Suggested Next Checks (Advice Only) */}
      <div className="bg-bg-surface border border-border-subtle rounded-lg p-4 space-y-2">
        <h3 className="text-xs font-semibold uppercase tracking-wider text-text-secondary">
          Suggested Next Checks for Human Operator (Advice Only — Level 01 Never Executes)
        </h3>
        <ul className="list-disc list-inside text-sm text-text-primary space-y-1">
          {report.suggested_next_checks.map((s, i) => (
            <li key={i}>{s}</li>
          ))}
        </ul>
      </div>

      {/* Human Review Panel */}
      <div className="bg-bg-surface border border-border-strong rounded-lg p-5 space-y-4">
        <h2 className="text-sm font-semibold uppercase tracking-wider text-text-secondary">
          Human Review & Sign-Off (Records Review Only)
        </h2>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          <input
            type="text"
            value={reviewer}
            onChange={(e) => setReviewer(e.target.value)}
            placeholder="Reviewer ID"
            className="bg-bg-elevated border border-border-strong rounded px-3 py-2 text-sm font-mono"
          />
          <input
            type="text"
            value={note}
            onChange={(e) => setNote(e.target.value)}
            placeholder="Review note (optional)..."
            className="sm:col-span-2 bg-bg-elevated border border-border-strong rounded px-3 py-2 text-sm"
          />
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            disabled={saving}
            onClick={() => submitDecision("ACCEPT")}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-medium rounded bg-emerald-600 hover:bg-emerald-500 text-white"
          >
            <CheckCircle2 className="w-4 h-4" /> Accept Diagnosis
          </button>
          <button
            disabled={saving}
            onClick={() => submitDecision("REQUEST_MORE_INVESTIGATION")}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-medium rounded bg-amber-600 hover:bg-amber-500 text-white"
          >
            <HelpCircle className="w-4 h-4" /> Request More Investigation
          </button>
          <button
            disabled={saving}
            onClick={() => submitDecision("REJECT")}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-medium rounded bg-red-600 hover:bg-red-500 text-white"
          >
            <XCircle className="w-4 h-4" /> Reject Diagnosis
          </button>
        </div>

        {reviews.length > 0 && (
          <div className="pt-3 border-t border-border-subtle space-y-2">
            {reviews.map((rev) => (
              <div key={rev.id} className="text-xs flex items-center justify-between bg-bg-elevated px-3 py-2 rounded">
                <span>
                  <span className="font-mono font-semibold text-accent">{rev.decision}</span> by{" "}
                  <span className="font-mono">{rev.reviewer}</span> — {rev.note || "No note"}
                </span>
                <span className="font-mono text-text-muted">{new Date(rev.created_at).toLocaleString()}</span>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
