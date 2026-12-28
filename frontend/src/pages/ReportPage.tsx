import React, { useEffect, useState } from "react";
import { Download, CheckCircle2, XCircle, HelpCircle, ShieldCheck, AlertTriangle } from "lucide-react";
import { api } from "../api/client";
import type { DiagnosticReport, HumanReview, HumanReviewDecision } from "../types/api";
import { SeverityBadge, SimulatedBadge, VerdictBadge } from "../components/Badges";
import { ErrorBanner, LoadingSkeleton, PageHeader, Panel, SecondaryButton, SectionLabel } from "../components/ui";

interface Props {
  investigationId: string;
  onJumpEvidence: (evidenceId: string) => void;
  onOpenRemediation?: () => void;
}

export function ReportPage({ investigationId, onJumpEvidence, onOpenRemediation }: Props) {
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
        <PageHeader title="RCA Report" subtitle="Loading diagnostic report" />
        <LoadingSkeleton rows={4} />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Verified RCA report"
        title={`Diagnostic Report · ${investigationId}`}
        subtitle="Evidence-grounded root-cause analysis. Level 01 ends at human review with no automated remediation."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <VerdictBadge verdict={report.verdict} />
            <SeverityBadge severity={report.severity} />
            {report.simulated && <SimulatedBadge />}
            <SecondaryButton onClick={handleExportMarkdown}>
              <Download className="w-3.5 h-3.5" strokeWidth={1.5} /> Markdown
            </SecondaryButton>
            <SecondaryButton onClick={handleExportJson}>
              <Download className="w-3.5 h-3.5" strokeWidth={1.5} /> JSON
            </SecondaryButton>
            {onOpenRemediation && (
              <SecondaryButton onClick={onOpenRemediation}>
                Remediation Studio →
              </SecondaryButton>
            )}
          </div>
        }
      />

      {/* Summary Row */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <Panel className="p-5 space-y-2">
          <SectionLabel>Classification & component</SectionLabel>
          <div className="font-mono text-sm font-medium text-text-primary">{report.classification}</div>
          <div className="text-xs text-text-secondary font-mono">
            First affected: {report.first_affected_component}
          </div>
        </Panel>
        <Panel className="p-5 space-y-2">
          <SectionLabel>Confidence</SectionLabel>
          <div className="font-mono text-xl font-medium text-accent tabular-nums">
            {report.confidence.level} ({(report.confidence.score * 100).toFixed(0)}%)
          </div>
          <div className="text-xs text-text-muted leading-relaxed">{report.confidence.note}</div>
        </Panel>
        <Panel className="p-5 space-y-2">
          <SectionLabel>Blast radius</SectionLabel>
          <div className="flex flex-wrap gap-1.5 pt-1">
            {report.blast_radius.length === 0 ? (
              <span className="text-xs font-mono text-text-muted">None</span>
            ) : (
              report.blast_radius.map((b) => (
                <span
                  key={b}
                  className="px-2 py-0.5 text-[11px] font-mono rounded-md bg-bg-elevated border border-border-subtle text-text-primary"
                >
                  {b}
                </span>
              ))
            )}
          </div>
        </Panel>
      </div>

      {/* Verified Root-Cause Claims */}
      <Panel className="p-6 space-y-4">
        <SectionLabel>Verified root-cause claims</SectionLabel>
        {report.root_causes.length === 0 ? (
          <p className="text-sm text-text-muted font-mono">No verified root-cause claims produced.</p>
        ) : (
          <div className="space-y-3">
            {report.root_causes.map((c) => (
              <div key={c.id} className="p-4 bg-bg-surface border border-border-subtle rounded-lg space-y-3">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono text-xs text-text-muted">{c.id}</span>
                  <span
                    className={`inline-flex items-center gap-1.5 px-2 py-0.5 text-[11px] font-mono rounded-md border ${
                      c.verified
                        ? "bg-status-confirmed/10 text-status-confirmed border-status-confirmed/25"
                        : "bg-status-warning/10 text-[#ecc573] border-status-warning/25"
                    }`}
                  >
                    <ShieldCheck className="w-3.5 h-3.5" strokeWidth={1.5} />
                    {c.verification_status}
                  </span>
                </div>
                <p className="text-sm text-text-primary leading-relaxed">{c.statement}</p>
                <div className="flex flex-wrap gap-1.5">
                  {c.evidence_ids.map((eid) => (
                    <button
                      key={eid}
                      onClick={() => onJumpEvidence(eid)}
                      className="px-2 py-0.5 text-[11px] font-mono rounded-md bg-accent/10 text-accent border border-accent/25 hover:bg-accent/20 transition-colors"
                    >
                      {eid}
                    </button>
                  ))}
                </div>
              </div>
            ))}
          </div>
        )}
        <div className="pt-4 border-t border-border-subtle text-xs leading-relaxed">
          <span className="text-text-muted font-medium mr-2">Symptom vs actual cause:</span>
          <span className="text-text-primary">{report.symptom_vs_actual_cause}</span>
        </div>
      </Panel>

      {/* Causal Chain & Timeline */}
      {(report.causal_chain.length > 0 || report.timeline.length > 0) && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <Panel className="p-5 space-y-3">
            <SectionLabel>Causal chain</SectionLabel>
            {report.causal_chain.length === 0 ? (
              <p className="text-xs font-mono text-text-muted">No causal chain links recorded.</p>
            ) : (
              <div className="space-y-2 text-xs">
                {report.causal_chain.map((link, i) => (
                  <div key={i} className="p-3 bg-bg-surface border border-border-subtle rounded-lg space-y-1">
                    <div className="font-mono text-text-primary">
                      {link.source_component} → {link.target_component}
                    </div>
                    <div className="text-text-secondary leading-relaxed">{link.mechanism}</div>
                  </div>
                ))}
              </div>
            )}
          </Panel>

          <Panel className="p-5 space-y-3">
            <SectionLabel>Incident timeline</SectionLabel>
            {report.timeline.length === 0 ? (
              <p className="text-xs font-mono text-text-muted">No timeline entries recorded.</p>
            ) : (
              <div className="space-y-2 text-xs max-h-64 overflow-y-auto pr-1">
                {report.timeline.map((t, i) => (
                  <div key={i} className="p-3 bg-bg-surface border border-border-subtle rounded-lg space-y-1">
                    <div className="font-mono text-[11px] text-text-muted tabular-nums">
                      {t.timestamp} · {t.component}
                    </div>
                    <div className="text-text-primary leading-relaxed">{t.event}</div>
                  </div>
                ))}
              </div>
            )}
          </Panel>
        </div>
      )}

      {/* Confidence Breakdown & Severity Rules */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <Panel className="p-5 space-y-3">
          <SectionLabel>Confidence breakdown</SectionLabel>
          <ul className="space-y-2 text-xs font-mono text-text-secondary">
            {report.confidence.factors.map((f, i) => (
              <li key={i}>· {f}</li>
            ))}
          </ul>
        </Panel>
        <Panel className="p-5 space-y-3">
          <SectionLabel>Severity rules evaluated</SectionLabel>
          <ul className="space-y-2 text-xs">
            {report.severity_rules_fired.map((r) => (
              <li key={r.rule_id} className="flex items-center justify-between gap-2">
                <span className={r.matched ? "text-text-primary" : "text-text-muted"}>
                  <span className="font-mono">{r.rule_id}</span>: {r.description}
                </span>
                <span className={`font-mono text-[11px] ${r.matched ? "text-[#ecc573]" : "text-text-muted"}`}>
                  {r.matched ? "Matched" : "No"}
                </span>
              </li>
            ))}
          </ul>
        </Panel>
      </div>

      {/* Missing Evidence & Rejected Hypotheses */}
      {(report.missing_evidence.length > 0 || report.rejected_hypotheses.length > 0) && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <Panel className="p-5 space-y-3">
            <SectionLabel className="flex items-center gap-1.5">
              <AlertTriangle className="w-3.5 h-3.5 text-status-warning" strokeWidth={1.5} />
              Missing evidence ({report.missing_evidence.length})
            </SectionLabel>
            <ul className="space-y-2 text-xs text-text-secondary">
              {report.missing_evidence.map((m, i) => (
                <li key={i} className="p-3 bg-bg-surface border border-border-subtle rounded-lg">
                  <div className="font-mono text-[#ecc573]">{m.description}</div>
                  <div className="text-text-muted mt-1">{m.how_to_obtain}</div>
                </li>
              ))}
            </ul>
          </Panel>

          <Panel className="p-5 space-y-3">
            <SectionLabel>Rejected hypotheses ({report.rejected_hypotheses.length})</SectionLabel>
            <ul className="space-y-2 text-xs text-text-secondary">
              {report.rejected_hypotheses.map((rh) => (
                <li key={rh.hypothesis_id} className="p-3 bg-bg-surface border border-border-subtle rounded-lg leading-relaxed">
                  <span className="font-mono text-[#f29b9e]">{rh.hypothesis_id}</span>: {rh.statement}{" "}
                  <span className="text-text-muted">({rh.reason})</span>
                </li>
              ))}
            </ul>
          </Panel>
        </div>
      )}

      {/* Next Checks */}
      <Panel className="p-5 space-y-3">
        <SectionLabel>Suggested next checks (advice only — never executed)</SectionLabel>
        <ul className="list-disc list-inside text-xs text-text-primary space-y-1.5 leading-relaxed">
          {report.suggested_next_checks.map((s, i) => (
            <li key={i}>{s}</li>
          ))}
        </ul>
      </Panel>

      {/* Human Review */}
      <Panel elevated className="p-6 space-y-4 border-border-strong">
        <SectionLabel>Human review sign-off</SectionLabel>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          <input
            type="text"
            value={reviewer}
            onChange={(e) => setReviewer(e.target.value)}
            placeholder="Reviewer ID"
            className="h-9 bg-bg-canvas border border-border-subtle rounded-lg px-3 text-xs font-mono text-text-primary focus:outline-none focus:border-accent transition-colors"
          />
          <input
            type="text"
            value={note}
            onChange={(e) => setNote(e.target.value)}
            placeholder="Review note (optional)"
            className="sm:col-span-2 h-9 bg-bg-canvas border border-border-subtle rounded-lg px-3 text-xs text-text-primary focus:outline-none focus:border-accent transition-colors"
          />
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            disabled={saving}
            onClick={() => submitDecision("ACCEPT")}
            className="inline-flex items-center gap-1.5 h-9 px-3.5 text-xs font-medium rounded-lg bg-status-confirmed hover:opacity-90 disabled:opacity-45 text-bg-surface transition-opacity"
          >
            <CheckCircle2 className="w-4 h-4" strokeWidth={1.5} /> Accept diagnosis
          </button>
          <button
            disabled={saving}
            onClick={() => submitDecision("REQUEST_MORE_INVESTIGATION")}
            className="inline-flex items-center gap-1.5 h-9 px-3.5 text-xs font-medium rounded-lg bg-bg-canvas hover:bg-bg-panel border border-status-warning/35 text-[#ecc573] disabled:opacity-45 transition-colors"
          >
            <HelpCircle className="w-4 h-4" strokeWidth={1.5} /> Request more investigation
          </button>
          <button
            disabled={saving}
            onClick={() => submitDecision("REJECT")}
            className="inline-flex items-center gap-1.5 h-9 px-3.5 text-xs font-medium rounded-lg bg-bg-canvas hover:bg-bg-panel border border-status-critical/35 text-[#f29b9e] disabled:opacity-45 transition-colors"
          >
            <XCircle className="w-4 h-4" strokeWidth={1.5} /> Reject diagnosis
          </button>
        </div>

        {reviews.length > 0 && (
          <div className="pt-4 border-t border-border-subtle space-y-2">
            {reviews.map((rev) => (
              <div
                key={rev.id}
                className="text-xs flex flex-wrap items-center justify-between gap-2 bg-bg-canvas border border-border-subtle px-3.5 py-2.5 rounded-lg"
              >
                <span>
                  <span className="font-mono font-medium text-accent">{rev.decision}</span> by{" "}
                  <span className="font-mono text-text-primary">{rev.reviewer}</span> — {rev.note || "No note"}
                </span>
                <span className="font-mono text-[11px] text-text-muted tabular-nums">
                  {new Date(rev.created_at).toLocaleString()}
                </span>
              </div>
            ))}
          </div>
        )}
      </Panel>
    </div>
  );
}
