import React, { useEffect, useState } from "react";
import { CheckCircle2, Download, HelpCircle, ShieldCheck, XCircle } from "lucide-react";
import { api } from "../api/client";
import type { ApprovalDecision, ApprovalPackage } from "../types/api";
import { EmptyState, ErrorBanner, LoadingSkeleton, PageHeader, Panel, PrimaryButton, SecondaryButton, SectionLabel } from "../components/ui";

interface Props {
  investigationId: string;
  onJumpEvidence: (evidenceId: string) => void;
}

export function ApprovalPackagePage({ investigationId, onJumpEvidence }: Props) {
  const [packages, setPackages] = useState<ApprovalPackage[]>([]);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [reviewer, setReviewer] = useState("sre-lead");
  const [comment, setComment] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    try {
      const items = await api.listApprovalPackages(investigationId);
      setPackages(items);
      setError(null);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Failed to load approval packages");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [investigationId]);

  const handleGenerate = async () => {
    setGenerating(true);
    setError(null);
    try {
      await api.generateLevel2(investigationId, comment);
      setComment("");
      await load();
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Failed to generate approval package");
    } finally {
      setGenerating(false);
    }
  };

  const handleDecision = async (decision: ApprovalDecision) => {
    setSaving(true);
    setError(null);
    try {
      await api.submitApprovalDecision(investigationId, { decision, reviewer, comment });
      setComment("");
      await load();
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Failed to record decision");
    } finally {
      setSaving(false);
    }
  };

  const pkg = packages[0];

  const handleExportJson = () => {
    if (!pkg) return;
    const blob = new Blob([JSON.stringify(pkg, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${pkg.package_id}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleExportMarkdown = async () => {
    const md = await api.getApprovalPackageMarkdown(investigationId);
    const blob = new Blob([md], { type: "text/markdown" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${investigationId}-approval-package.md`;
    a.click();
    URL.revokeObjectURL(url);
  };

  if (loading) {
    return (
      <div className="space-y-6">
        <PageHeader title="Approval Package" subtitle="Loading Level 02 artifact" />
        <LoadingSkeleton rows={4} />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Level 02 · Mandatory human approval gate"
        title="Approval Package"
        subtitle="Complete engineer-ready Level 01 + Level 02 artifact. TRACEON recommends. Engineers decide. No changes are applied."
        actions={
          pkg && (
            <div className="flex flex-wrap items-center gap-2">
              <SecondaryButton onClick={handleExportMarkdown}>
                <Download className="w-3.5 h-3.5" strokeWidth={1.5} /> Markdown
              </SecondaryButton>
              <SecondaryButton onClick={handleExportJson}>
                <Download className="w-3.5 h-3.5" strokeWidth={1.5} /> JSON
              </SecondaryButton>
            </div>
          )
        }
      />

      {error && <ErrorBanner message={error} />}

      {!pkg ? (
        <EmptyState
          icon={<ShieldCheck className="w-6 h-6" strokeWidth={1.5} />}
          title="No approval package generated yet"
          description="Generate the Level 02 recommendation and approval package from the completed Level 01 investigation."
          action={
            <PrimaryButton onClick={handleGenerate} disabled={generating}>
              {generating ? "Generating..." : "Generate approval package"}
            </PrimaryButton>
          }
        />
      ) : (
        <div className="space-y-6">
          {/* Mandatory Safety Banner */}
          <div className="px-4 py-3.5 rounded-lg bg-bg-panel border border-border-strong flex flex-wrap items-center justify-between gap-2 text-xs">
            <div className="flex items-center gap-2 text-text-primary">
              <ShieldCheck className="w-4 h-4 text-status-confirmed shrink-0" strokeWidth={1.5} />
              <span>{pkg.disclaimer}</span>
            </div>
            <span className="font-mono text-[11px] text-text-muted">
              {pkg.package_id} · v{pkg.version} · status: <span className="text-accent">{pkg.status}</span> · changes_applied: <span className="text-status-confirmed">false</span>
            </span>
          </div>

          {/* Sections A & B */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <Panel className="p-5 space-y-2.5 text-xs">
              <SectionLabel>Section A — Incident summary</SectionLabel>
              <div className="font-mono text-text-primary">{String(pkg.incident_summary.description || "")}</div>
              <div className="text-text-secondary font-mono">
                {pkg.incident_id} · {String(pkg.incident_summary.severity)} · {String(pkg.incident_summary.failure_domain)}
              </div>
              <div className="text-text-muted">
                Affected: {((pkg.incident_summary.affected_systems as string[]) || []).join(", ") || "None"}
              </div>
            </Panel>

            <Panel className="p-5 space-y-2.5 text-xs">
              <SectionLabel>Section B — Root-cause analysis</SectionLabel>
              <div className="font-mono text-status-confirmed">{String(pkg.root_cause_analysis.verdict || "")}</div>
              <div className="text-text-secondary leading-relaxed">
                {String(pkg.root_cause_analysis.symptom_vs_actual_cause || "")}
              </div>
            </Panel>
          </div>

          {/* Section C */}
          <Panel className="p-5 space-y-3">
            <SectionLabel>Section C — Remediation recommendation (NOT APPLIED)</SectionLabel>
            <div className="text-sm font-medium text-text-primary">{pkg.recommendation.title}</div>
            <p className="text-xs text-text-secondary leading-relaxed">{pkg.recommendation.summary}</p>
            <div className="flex flex-wrap gap-1.5">
              {pkg.recommendation.evidence_refs.map((eid) => (
                <button
                  key={eid}
                  onClick={() => onJumpEvidence(eid)}
                  className="px-2 py-0.5 font-mono text-[11px] rounded-md bg-accent/10 text-accent border border-accent/25 hover:bg-accent/20"
                >
                  {eid}
                </button>
              ))}
            </div>
          </Panel>

          {/* Sections D, E, F, G */}
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4 text-xs">
            <Panel className="p-4 space-y-1.5">
              <SectionLabel>D · Risk & impact</SectionLabel>
              <div className="font-mono text-text-primary">{pkg.recommendation.risk_assessment.overall_risk_level}</div>
              <div className="text-text-muted">{pkg.recommendation.risk_assessment.risks.length} risk item(s)</div>
            </Panel>
            <Panel className="p-4 space-y-1.5">
              <SectionLabel>E · Validation</SectionLabel>
              <div className="font-mono text-text-primary">PROPOSED</div>
              <div className="text-text-muted">{pkg.validation_plan.steps.length} step(s) · not executed</div>
            </Panel>
            <Panel className="p-4 space-y-1.5">
              <SectionLabel>F · Rollback</SectionLabel>
              <div className="font-mono text-text-primary">Reversible: {pkg.rollback_plan.reversible}</div>
              <div className="text-text-muted">{pkg.rollback_plan.steps.length} step(s) · not executed</div>
            </Panel>
            <Panel className="p-4 space-y-1.5">
              <SectionLabel>G · Safety & audit</SectionLabel>
              <div className="font-mono text-status-confirmed">Read-only verified</div>
              <div className="text-text-muted font-mono">
                {String(pkg.safety_and_audit.remediation_verification_status || "")}
              </div>
            </Panel>
          </div>

          {/* Section H — Human Approval Gate */}
          <Panel elevated className="p-6 space-y-4 border-border-strong">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <SectionLabel>Section H — Human approval decision</SectionLabel>
              <span className="text-[11px] font-mono text-text-muted">No remediation is executed on approval</span>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              <input
                type="text"
                value={reviewer}
                onChange={(e) => setReviewer(e.target.value)}
                placeholder="Reviewer ID"
                className="h-9 bg-bg-canvas border border-border-subtle rounded-lg px-3 text-xs font-mono text-text-primary focus:outline-none focus:border-accent"
              />
              <input
                type="text"
                value={comment}
                onChange={(e) => setComment(e.target.value)}
                placeholder="Approval comment or send-back feedback"
                className="sm:col-span-2 h-9 bg-bg-canvas border border-border-subtle rounded-lg px-3 text-xs text-text-primary focus:outline-none focus:border-accent"
              />
            </div>

            <div className="flex flex-wrap gap-2">
              <button
                disabled={saving}
                onClick={() => handleDecision("APPROVE")}
                className="inline-flex items-center gap-1.5 h-9 px-4 text-xs font-medium rounded-lg bg-status-confirmed hover:opacity-90 disabled:opacity-45 text-bg-surface transition-opacity"
              >
                <CheckCircle2 className="w-4 h-4" strokeWidth={1.5} /> Approve (no execution)
              </button>
              <button
                disabled={saving}
                onClick={() => handleDecision("SEND_BACK")}
                className="inline-flex items-center gap-1.5 h-9 px-4 text-xs font-medium rounded-lg bg-bg-canvas hover:bg-bg-panel border border-status-warning/35 text-[#ecc573] disabled:opacity-45 transition-colors"
              >
                <HelpCircle className="w-4 h-4" strokeWidth={1.5} /> Send back
              </button>
              <button
                disabled={saving}
                onClick={() => handleDecision("REJECT")}
                className="inline-flex items-center gap-1.5 h-9 px-4 text-xs font-medium rounded-lg bg-bg-canvas hover:bg-bg-panel border border-status-critical/35 text-[#f29b9e] disabled:opacity-45 transition-colors"
              >
                <XCircle className="w-4 h-4" strokeWidth={1.5} /> Reject
              </button>
            </div>

            {pkg.human_decisions.length > 0 && (
              <div className="pt-4 border-t border-border-subtle space-y-2">
                {pkg.human_decisions.map((d) => (
                  <div
                    key={d.id}
                    className="text-xs flex flex-wrap items-center justify-between gap-2 bg-bg-canvas border border-border-subtle px-3.5 py-2.5 rounded-lg"
                  >
                    <span>
                      <span className="font-mono font-medium text-accent">{d.decision}</span> →{" "}
                      <span className="font-mono text-text-primary">{d.resulting_state}</span> by{" "}
                      <span className="font-mono text-text-primary">{d.reviewer}</span> — {d.comment || "No comment"}
                    </span>
                    <span className="font-mono text-[11px] text-text-muted tabular-nums">
                      changes_applied: false · {new Date(d.created_at).toLocaleString()}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </Panel>

          {/* Package History */}
          {packages.length > 1 && (
            <Panel className="p-5 space-y-2.5">
              <SectionLabel>Package version history ({packages.length})</SectionLabel>
              <div className="space-y-1.5 text-xs font-mono">
                {packages.map((p) => (
                  <div key={p.package_id} className="flex flex-wrap justify-between gap-2 px-3 py-2 bg-bg-surface border border-border-subtle rounded-lg">
                    <span className="text-text-primary">{p.package_id} (v{p.version})</span>
                    <span className="text-text-muted">{p.status} · {new Date(p.created_at).toLocaleString()}</span>
                  </div>
                ))}
              </div>
            </Panel>
          )}
        </div>
      )}
    </div>
  );
}

