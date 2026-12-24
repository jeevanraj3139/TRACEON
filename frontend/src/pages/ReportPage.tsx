import React, { useEffect, useState } from "react";
import { Download, CheckCircle2, XCircle, HelpCircle, ShieldCheck, AlertTriangle } from "lucide-react";
import { api } from "../api/client";
import type { DiagnosticReport, HumanReview, HumanReviewDecision } from "../types/api";
import { SeverityBadge, SimulatedBadge, VerdictBadge } from "../components/Badges";
import { ErrorBanner, LoadingSkeleton, PageHeader, Panel, SectionLabel } from "../components/ui";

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

  if (error) return <ErrorBanner message={error} />;
  if (!report) {
    return (
      <div className="space-y-6">
        <PageHeader eyebrow="ENGINEERING INCIDENT REPORT" title="Diagnostic Report" />
        <LoadingSkeleton rows={4} />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="LEVEL 01 VERIFIED RCA REPORT"
        title={`Diagnostic Report · ${investigationId}`}
        subtitle="Evidence-grounded root-cause analysis. Level 01 ends at human review — no automated remediation is executed."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <VerdictBadge verdict={report.verdict} />
            <SeverityBadge severity={report.severity} />
            {report.simulated && <SimulatedBadge />}
            <button
              onClick={handleExportMarkdown}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-mono rounded bg-bg-elevated border border-border-strong hover:bg-bg-hover text-text-primary transition-colors"
            >
              <Download className="w-3.5 h-3.5 text-accent" /> Markdown
            </button>
            <button
              onClick={handleExportJson}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-mono rounded bg-bg-elevated border border-border-strong hover:bg-bg-hover text-text-primary transition-colors"
            >
              <Download className="w-3.5 h-3.5 text-accent" /> JSON
            </button>
          </div>
        }
      />

      {/* Summary Grid */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <Panel className="p-4 space-y-1.5">
          <SectionLabel>Classification & Component</SectionLabel>
          <div className="font-mono text-sm font-semibold text-text-primary">{report.classification}</div>
          <div className="text-xs text-text-secondary font-mono">First affected: {report.first_affected_component}</div>
        </Panel>
        <Panel className="p-4 space-y-1.5">
          <SectionLabel>Heuristic Confidence</SectionLabel>
          <div className="font-mono text-lg font-semibold text-accent tabular-nums">
            {report.confidence.level} ({(report.confidence.score * 100).toFixed(0)}%)
          </div>
          <div className="text-[11px] text-text-muted">{report.confidence.note}</div>
        </Panel>
        <Panel className="p-4 space-y-1.5">
          <SectionLabel>Blast Radius</SectionLabel>
          <div className="flex flex-wrap gap-1 pt-1">
            {report.blast_radius.length === 0 ? (
              <span className="text-xs font-mono text-text-muted">None</span>
            ) : (
              report.blast_radius.map((b) => (
                <span key={b} className="px-2 py-0.5 text-[11px] font-mono rounded bg-bg-elevated border border-border-subtle text-text-primary">
                  {b}
                </span>
              ))
            )}
          </div>
        </Panel>
      </div>

      {/* Prominent Root Cause Section */}
      <Panel className="p-5 space-y-4 border-l-2 border-l-accent">
        <SectionLabel>Verified Root-Cause Claims</SectionLabel>
        {report.root_causes.length === 0 ? (
          <p className="text-sm text-text-muted font-mono">No verified root-cause claims produced.</p>
        ) : (
          <div className="space-y-3">
            {report.root_causes.map((c) => (
              <div key={c.id} className="p-4 bg-bg-elevated border border-border-subtle rounded space-y-2.5">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono text-xs text-text-muted">{c.id}</span>
                  <span
                    className={`inline-flex items-center gap-1 px-2 py-0.5 text-[10px] font-mono uppercase rounded border ${
                      c.verified
                        ? "bg-emerald-500/12 text-emerald-400 border-emerald-500/35"
                        : "bg-amber-500/12 text-amber-400 border-amber-500/35"
                    }`}
                  >
                    <ShieldCheck className="w-3 h-3" /> {c.verification_status}
                  </span>
                </div>
                <p className="text-sm font-medium text-text-primary leading-relaxed">{c.statement}</p>
                <div className="flex flex-wrap gap-1.5">
                  {c.evidence_ids.map((eid) => (
                    <button
                      key={eid}
                      onClick={() => onJumpEvidence(eid)}
                      className="px-2 py-0.5 text-[11px] font-mono rounded bg-accent/12 text-accent border border-accent/25 hover:bg-accent/20"
                    >
                      {eid}
                    </button>
                  ))}
                </div>
              </div>
            ))}
          </div>
        )}
        <div className="pt-3 border-t border-border-subtle text-xs leading-relaxed">
          <span className="font-mono uppercase text-text-muted mr-2">Symptom vs Actual Cause:</span>
          <span className="text-text-primary">{report.symptom_vs_actual_cause}</span>
        </div>
      </Panel>

      {/* Causal Chain & Timeline */}
      {(report.causal_chain.length > 0 || report.timeline.length > 0) && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <Panel className="p-4 space-y-3">
            <SectionLabel>Causal Chain</SectionLabel>
            {report.causal_chain.length === 0 ? (
              <p className="text-xs font-mono text-text-muted">No causal chain links recorded.</p>
            ) : (
              <div className="space-y-2 text-xs">
                {report.causal_chain.map((link, i) => (
                  <div key={i} className="p-2.5 bg-bg-elevated border border-border-subtle rounded space-y-1">
                    <div className="font-mono text-accent">
                      {link.source_component} → {link.target_component}
                    </div>
                    <div className="text-text-secondary">{link.mechanism}</div>
                  </div>
                ))}
              </div>
            )}
          </Panel>

          <Panel className="p-4 space-y-3">
            <SectionLabel>Incident Timeline</SectionLabel>
            {report.timeline.length === 0 ? (
              <p className="text-xs font-mono text-text-muted">No timeline entries recorded.</p>
            ) : (
              <div className="space-y-2 text-xs max-h-60 overflow-y-auto pr-1">
                {report.timeline.map((t, i) => (
                  <div key={i} className="p-2.5 bg-bg-elevated border border-border-subtle rounded space-y-1">
                    <div className="font-mono text-[11px] text-text-muted">
                      {t.timestamp} · {t.component}
                    </div>
                    <div className="text-text-primary">{t.event}</div>
                  </div>
                ))}
              </div>
            )}
          </Panel>
        </div>
      )}

      {/* Confidence Breakdown & Severity Rules */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <Panel className="p-4 space-y-2.5">
          <SectionLabel>Confidence Breakdown</SectionLabel>
          <ul className="space-y-1.5 text-xs font-mono text-text-secondary">
            {report.confidence.factors.map((f, i) => (
              <li key={i}>· {f}</li>
            ))}
          </ul>
        </Panel>
        <Panel className="p-4 space-y-2.5">
          <SectionLabel>Severity Rules Fired</SectionLabel>
          <ul className="space-y-1.5 text-xs">
            {report.severity_rules_fired.map((r) => (
              <li key={r.rule_id} className="flex items-center justify-between gap-2">
                <span className={r.matched ? "text-text-primary" : "text-text-muted"}>
                  <span className="font-mono">{r.rule_id}</span>: {r.description}
                </span>
                <span className={`font-mono text-[11px] ${r.matched ? "text-amber-400" : "text-text-muted"}`}>
                  {r.matched ? "MATCHED" : "NO"}
                </span>
              </li>
            ))}
          </ul>
        </Panel>
      </div>

      {/* Missing Evidence & Rejected Hypotheses */}
      {(report.missing_evidence.length > 0 || report.rejected_hypotheses.length > 0) && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <Panel className="p-4 space-y-2.5">
            <SectionLabel className="flex items-center gap-1.5">
              <AlertTriangle className="w-3.5 h-3.5 text-amber-400" /> Missing Evidence ({report.missing_evidence.length})
            </SectionLabel>
            {report.missing_evidence.length === 0 ? (
              <p className="text-xs font-mono text-text-muted">None.</p>
            ) : (
              <ul className="space-y-1.5 text-xs text-text-secondary">
                {report.missing_evidence.map((m, i) => (
                  <li key={i} className="p-2 bg-bg-elevated border border-border-subtle rounded">
                    <div className="font-mono text-amber-300">{m.description}</div>
                    <div className="text-text-muted mt-0.5">{m.how_to_obtain}</div>
                  </li>
                ))}
              </ul>
            )}
          </Panel>

          <Panel className="p-4 space-y-2.5">
            <SectionLabel>Rejected Hypotheses ({report.rejected_hypotheses.length})</SectionLabel>
            {report.rejected_hypotheses.length === 0 ? (
              <p className="text-xs font-mono text-text-muted">None.</p>
            ) : (
              <ul className="space-y-1.5 text-xs text-text-secondary">
                {report.rejected_hypotheses.map((rh) => (
                  <li key={rh.hypothesis_id} className="p-2 bg-bg-elevated border border-border-subtle rounded">
                    <span className="font-mono text-red-400">{rh.hypothesis_id}</span>: {rh.statement}{" "}
                    <span className="text-text-muted">({rh.reason})</span>
                  </li>
                ))}
              </ul>
            )}
          </Panel>
        </div>
      )}

      {/* Suggested Next Checks (Advice Only) */}
      <Panel className="p-4 space-y-2.5">
        <SectionLabel>Suggested Next Checks for Human Operator (Advice Only — Level 01 Never Executes)</SectionLabel>
        <ul className="list-disc list-inside text-xs text-text-primary space-y-1.5 leading-relaxed">
          {report.suggested_next_checks.map((s, i) => (
            <li key={i}>{s}</li>
          ))}
        </ul>
      </Panel>

      {/* Human Review Panel */}
      <Panel elevated className="p-5 space-y-4 border-border-strong">
        <SectionLabel>Human Review & Sign-Off (Records Review Only)</SectionLabel>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          <input
            type="text"
            value={reviewer}
            onChange={(e) => setReviewer(e.target.value)}
            placeholder="Reviewer ID"
            className="bg-bg-canvas border border-border-strong rounded px-3 py-2 text-xs font-mono text-text-primary focus:outline-none focus:border-accent"
          />
          <input
            type="text"
            value={note}
            onChange={(e) => setNote(e.target.value)}
            placeholder="Review note (optional)..."
            className="sm:col-span-2 bg-bg-canvas border border-border-strong rounded px-3 py-2 text-xs text-text-primary focus:outline-none focus:border-accent"
          />
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            disabled={saving}
            onClick={() => submitDecision("ACCEPT")}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-mono font-semibold rounded bg-emerald-600 hover:bg-emerald-500 text-white transition-colors"
          >
            <CheckCircle2 className="w-3.5 h-3.5" /> Accept Diagnosis
          </button>
          <button
            disabled={saving}
            onClick={() => submitDecision("REQUEST_MORE_INVESTIGATION")}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-mono font-semibold rounded bg-amber-600 hover:bg-amber-500 text-white transition-colors"
          >
            <HelpCircle className="w-3.5 h-3.5" /> Request More Investigation
          </button>
          <button
            disabled={saving}
            onClick={() => submitDecision("REJECT")}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-mono font-semibold rounded bg-red-600 hover:bg-red-500 text-white transition-colors"
          >
            <XCircle className="w-3.5 h-3.5" /> Reject Diagnosis
          </button>
        </div>

        {reviews.length > 0 && (
          <div className="pt-3 border-t border-border-subtle space-y-2">
            {reviews.map((rev) => (
              <div key={rev.id} className="text-xs flex flex-wrap items-center justify-between gap-2 bg-bg-canvas border border-border-subtle px-3 py-2 rounded">
                <span>
                  <span className="font-mono font-semibold text-accent">{rev.decision}</span> by{" "}
                  <span className="font-mono text-text-primary">{rev.reviewer}</span> — {rev.note || "No note"}
                </span>
                <span className="font-mono text-[11px] text-text-muted">{new Date(rev.created_at).toLocaleString()}</span>
              </div>
            ))}
          </div>
        )}
      </Panel>
    </div>
  );
}
