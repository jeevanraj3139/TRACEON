import React, { useCallback, useEffect, useState } from "react";
import { CheckSquare, RotateCcw, AlertTriangle, RefreshCw, Info } from "lucide-react";
import { api } from "../api/client";
import type { RemediationRecommendation } from "../types/api";
import { EmptyState, ErrorBanner, LoadingSkeleton, PageHeader, Panel, SecondaryButton, SectionLabel } from "../components/ui";

interface Props {
  investigationId: string;
}

function toStringList(value: unknown): string[] {
  if (Array.isArray(value)) return value.map((v) => String(v)).filter((s) => s.trim().length > 0);
  if (typeof value === "string" && value.trim().length > 0) return [value.trim()];
  return [];
}

export function ValidationRollbackPage({ investigationId }: Props) {
  const [rec, setRec] = useState<RemediationRecommendation | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback((isCancelled?: () => boolean) => {
    setLoading(true);
    setError(null);
    api
      .getRecommendations(investigationId)
      .then((recs) => {
        if (isCancelled?.()) return;
        setRec(Array.isArray(recs) && recs.length > 0 ? recs[0] : null);
      })
      .catch((e: unknown) => {
        if (isCancelled?.()) return;
        setRec(null);
        setError(e instanceof Error ? e.message : "Failed to load validation and rollback plans.");
      })
      .finally(() => {
        if (isCancelled?.()) return;
        setLoading(false);
      });
  }, [investigationId]);

  useEffect(() => {
    let cancelled = false;
    load(() => cancelled);
    return () => {
      cancelled = true;
    };
  }, [load]);

  if (loading) {
    return (
      <div className="space-y-6">
        <PageHeader title="Validation & Rollback" subtitle={`Loading advisory plans for ${investigationId}`} />
        <LoadingSkeleton rows={4} />
      </div>
    );
  }

  if (error) {
    return (
      <div className="space-y-6">
        <PageHeader eyebrow="Level 02 · Proposed instructions only" title="Validation & Rollback" />
        <ErrorBanner message={error} />
        <SecondaryButton onClick={() => load()}>
          <RefreshCw className="w-3.5 h-3.5" strokeWidth={1.5} /> Retry
        </SecondaryButton>
      </div>
    );
  }

  if (!rec) {
    return (
      <div className="space-y-6">
        <PageHeader
          eyebrow="Level 02 · Advisory plans"
          title="Validation & Rollback"
          subtitle={`No advisory recommendation found yet for ${investigationId}.`}
        />
        <EmptyState
          title="No validation or rollback plan generated yet"
          description="Open Remediation Studio and generate the Level 02 package first."
        />
      </div>
    );
  }

  const vp = rec.validation_plan || ({} as RemediationRecommendation["validation_plan"]);
  const rb = rec.rollback_plan || ({} as RemediationRecommendation["rollback_plan"]);

  const preChecks = toStringList(vp.pre_change_checks);
  const valSteps = Array.isArray(vp.steps) ? vp.steps : [];
  const successCriteria = toStringList(vp.success_criteria);
  const failureCriteria = toStringList(vp.failure_criteria);
  const metrics = toStringList(vp.metrics_to_monitor);

  const triggers = toStringList(rb.triggers);
  const prerequisites = toStringList(rb.prerequisites);
  const rbSteps = toStringList(rb.steps);
  const dataRecovery = toStringList(rb.data_recovery_considerations);
  const depConsiderations = toStringList(rb.dependency_considerations);
  const postRollbackVal = toStringList(rb.post_rollback_validation);
  const rbRisks = toStringList(rb.rollback_risks);
  const unsafeConditions = toStringList(rb.unsafe_conditions);
  const missingInfo = toStringList(rb.missing_information);

  const isNonActionable = rec.recommendation_type === "no_action" || rec.recommendation_type === "more_investigation";

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow={`Level 02 · ${rec.recommendation_id} (v${rec.version}) · ${investigationId}`}
        title="Validation & Rollback"
        subtitle="Human-executed post-change validation checklist and rollback considerations. Neither plan has been executed."
        actions={
          <div className="flex flex-wrap gap-2 text-[11px] font-mono">
            <span className="px-2.5 py-1 rounded-md bg-bg-elevated text-text-secondary border border-border-subtle">
              VALIDATION PROPOSED — NOT EXECUTED
            </span>
            <span className="px-2.5 py-1 rounded-md bg-bg-elevated text-text-secondary border border-border-subtle">
              ROLLBACK PLAN — NOT EXECUTED
            </span>
          </div>
        }
      />

      {isNonActionable && (
        <div className="p-4 bg-bg-elevated border border-border-strong rounded-lg text-xs flex items-start gap-2.5">
          <Info className="w-4 h-4 text-accent shrink-0 mt-0.5" strokeWidth={1.5} />
          <div className="space-y-1">
            <div className="font-medium text-text-primary">
              {rec.recommendation_type === "no_action"
                ? "No actionable remediation required (false alarm)"
                : "Insufficient evidence — additional read-only investigation recommended"}
            </div>
            <p className="text-text-secondary leading-relaxed">{rec.summary}</p>
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        {/* Validation Plan */}
        <Panel className="p-6 space-y-5">
          <div className="flex items-center justify-between pb-3 border-b border-border-subtle">
            <div className="flex items-center gap-2">
              <CheckSquare className="w-4 h-4 text-accent" strokeWidth={1.5} />
              <SectionLabel>Validation plan</SectionLabel>
            </div>
            <span className="text-[11px] font-mono text-text-muted">executed: false</span>
          </div>

          {preChecks.length > 0 && (
            <div className="space-y-2">
              <div className="text-xs font-medium text-text-secondary">Pre-change checks</div>
              <ul className="list-disc list-inside text-xs text-text-primary space-y-1">
                {preChecks.map((c, i) => (
                  <li key={i}>{c}</li>
                ))}
              </ul>
            </div>
          )}

          <div className="space-y-2.5">
            <div className="text-xs font-medium text-text-secondary">Validation steps ({valSteps.length})</div>
            {valSteps.length === 0 ? (
              <p className="text-xs font-mono text-text-muted">No explicit validation steps recorded.</p>
            ) : (
              valSteps.map((s, idx) => (
                <div key={s.step_id || idx} className="p-3.5 bg-bg-surface border border-border-subtle rounded-lg text-xs space-y-1">
                  <div className="flex items-center justify-between font-mono">
                    <span className="text-accent">{s.step_id || `VAL-${idx + 1}`}</span>
                    {s.component && <span className="text-text-muted">{s.component}</span>}
                  </div>
                  <div className="text-text-primary font-medium">{s.description}</div>
                  {s.purpose && (
                    <div className="text-text-secondary">Purpose: {s.purpose}</div>
                  )}
                  {s.expected_outcome && (
                    <div className="text-text-secondary">Expected: {s.expected_outcome}</div>
                  )}
                  {s.evidence_or_rationale && (
                    <div className="text-text-muted font-mono text-[11px]">Rationale: {s.evidence_or_rationale}</div>
                  )}
                </div>
              ))
            )}
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 pt-3 border-t border-border-subtle text-xs">
            <div className="space-y-1.5">
              <div className="font-medium text-status-confirmed">Success criteria</div>
              <ul className="list-disc list-inside text-text-secondary space-y-1">
                {successCriteria.length ? successCriteria.map((c, i) => <li key={i}>{c}</li>) : <li>None specified</li>}
              </ul>
            </div>
            <div className="space-y-1.5">
              <div className="font-medium text-[#f29b9e]">Failure criteria</div>
              <ul className="list-disc list-inside text-text-secondary space-y-1">
                {failureCriteria.length ? failureCriteria.map((c, i) => <li key={i}>{c}</li>) : <li>None specified</li>}
              </ul>
            </div>
          </div>

          {metrics.length > 0 && (
            <div className="pt-3 border-t border-border-subtle space-y-1.5">
              <div className="text-xs font-medium text-text-secondary">Metrics to monitor</div>
              <div className="flex flex-wrap gap-1.5">
                {metrics.map((m, i) => (
                  <span key={i} className="px-2 py-0.5 text-[11px] font-mono rounded-md bg-bg-elevated border border-border-subtle text-text-primary">
                    {m}
                  </span>
                ))}
              </div>
            </div>
          )}
        </Panel>

        {/* Rollback Plan */}
        <Panel className="p-6 space-y-5">
          <div className="flex items-center justify-between pb-3 border-b border-border-subtle">
            <div className="flex items-center gap-2">
              <RotateCcw className="w-4 h-4 text-status-warning" strokeWidth={1.5} />
              <SectionLabel>Rollback strategy</SectionLabel>
            </div>
            <span className="text-[11px] font-mono text-text-muted">executed: false</span>
          </div>

          <div className="grid grid-cols-2 gap-3 text-xs">
            <div className="p-3 bg-bg-surface border border-border-subtle rounded-lg">
              <div className="text-text-muted">Reversible</div>
              <div className="font-mono text-text-primary mt-1">{rb.reversible || "unknown"}</div>
            </div>
            <div className="p-3 bg-bg-surface border border-border-subtle rounded-lg">
              <div className="text-text-muted">Previous known-good</div>
              <div className="text-text-secondary mt-1 leading-relaxed">
                {rb.previous_known_good_state || "Not verified — confirm version/backup availability before applying."}
              </div>
            </div>
          </div>

          {triggers.length > 0 && (
            <div className="space-y-1.5 text-xs">
              <div className="font-medium text-text-secondary">Rollback triggers</div>
              <ul className="list-disc list-inside text-text-primary space-y-1">
                {triggers.map((t, i) => (
                  <li key={i}>{t}</li>
                ))}
              </ul>
            </div>
          )}

          {prerequisites.length > 0 && (
            <div className="space-y-1.5 text-xs">
              <div className="font-medium text-text-secondary">Required prerequisites</div>
              <ul className="list-disc list-inside text-text-primary space-y-1">
                {prerequisites.map((p, i) => (
                  <li key={i}>{p}</li>
                ))}
              </ul>
            </div>
          )}

          {rbSteps.length > 0 && (
            <div className="space-y-2 text-xs">
              <div className="font-medium text-text-secondary">Suggested rollback sequence</div>
              <ol className="list-decimal list-inside text-text-primary space-y-1.5">
                {rbSteps.map((s, i) => (
                  <li key={i} className="leading-relaxed">{s}</li>
                ))}
              </ol>
            </div>
          )}

          {(dataRecovery.length > 0 || depConsiderations.length > 0) && (
            <div className="space-y-3 pt-3 border-t border-border-subtle text-xs">
              {dataRecovery.length > 0 && (
                <div className="space-y-1">
                  <div className="font-medium text-text-secondary">Data recovery considerations</div>
                  <ul className="list-disc list-inside text-text-secondary space-y-1">
                    {dataRecovery.map((d, i) => <li key={i}>{d}</li>)}
                  </ul>
                </div>
              )}
              {depConsiderations.length > 0 && (
                <div className="space-y-1">
                  <div className="font-medium text-text-secondary">Dependency considerations</div>
                  <ul className="list-disc list-inside text-text-secondary space-y-1">
                    {depConsiderations.map((d, i) => <li key={i}>{d}</li>)}
                  </ul>
                </div>
              )}
            </div>
          )}

          {postRollbackVal.length > 0 && (
            <div className="space-y-1.5 pt-3 border-t border-border-subtle text-xs">
              <div className="font-medium text-text-secondary">Post-rollback validation</div>
              <ul className="list-disc list-inside text-text-primary space-y-1">
                {postRollbackVal.map((v, i) => <li key={i}>{v}</li>)}
              </ul>
            </div>
          )}

          {(rbRisks.length > 0 || unsafeConditions.length > 0 || missingInfo.length > 0) && (
            <div className="p-4 bg-status-warning/10 border border-status-warning/25 rounded-lg text-xs space-y-2">
              <div className="flex items-center gap-1.5 font-medium text-[#ecc573]">
                <AlertTriangle className="w-3.5 h-3.5" strokeWidth={1.5} />
                Rollback risks &amp; limitations
              </div>
              <ul className="list-disc list-inside text-text-secondary space-y-1">
                {[...rbRisks, ...unsafeConditions, ...missingInfo].map((item, i) => (
                  <li key={i}>{item}</li>
                ))}
              </ul>
            </div>
          )}
        </Panel>
      </div>
    </div>
  );
}
