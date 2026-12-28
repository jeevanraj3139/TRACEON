import React, { useEffect, useState } from "react";
import { CheckSquare, RotateCcw, AlertTriangle } from "lucide-react";
import { api } from "../api/client";
import type { RemediationRecommendation } from "../types/api";
import { EmptyState, LoadingSkeleton, PageHeader, Panel, SectionLabel } from "../components/ui";

interface Props {
  investigationId: string;
}

export function ValidationRollbackPage({ investigationId }: Props) {
  const [rec, setRec] = useState<RemediationRecommendation | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    api
      .getRecommendations(investigationId)
      .then((recs) => setRec(recs[0] || null))
      .catch(() => setRec(null))
      .finally(() => setLoading(false));
  }, [investigationId]);

  if (loading) {
    return (
      <div className="space-y-6">
        <PageHeader title="Validation & Rollback" subtitle="Loading advisory plans" />
        <LoadingSkeleton rows={4} />
      </div>
    );
  }

  if (!rec) {
    return (
      <div className="space-y-6">
        <PageHeader eyebrow="Level 02 · Advisory plans" title="Validation & Rollback" />
        <EmptyState
          title="No validation or rollback plan generated yet"
          description="Open Remediation Studio and generate the Level 02 package first."
        />
      </div>
    );
  }

  const vp = rec.validation_plan;
  const rb = rec.rollback_plan;

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Level 02 · Proposed instructions only"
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

          {vp.pre_change_checks.length > 0 && (
            <div className="space-y-2">
              <div className="text-xs font-medium text-text-secondary">Pre-change checks</div>
              <ul className="list-disc list-inside text-xs text-text-primary space-y-1">
                {vp.pre_change_checks.map((c, i) => (
                  <li key={i}>{c}</li>
                ))}
              </ul>
            </div>
          )}

          <div className="space-y-2.5">
            <div className="text-xs font-medium text-text-secondary">Validation steps ({vp.steps.length})</div>
            {vp.steps.length === 0 ? (
              <p className="text-xs font-mono text-text-muted">No explicit validation steps recorded.</p>
            ) : (
              vp.steps.map((s) => (
                <div key={s.step_id} className="p-3.5 bg-bg-surface border border-border-subtle rounded-lg text-xs space-y-1">
                  <div className="flex items-center justify-between font-mono">
                    <span className="text-accent">{s.step_id}</span>
                    <span className="text-text-muted">{s.component}</span>
                  </div>
                  <div className="text-text-primary font-medium">{s.description}</div>
                  {s.expected_outcome && (
                    <div className="text-text-secondary">Expected: {s.expected_outcome}</div>
                  )}
                </div>
              ))
            )}
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 pt-3 border-t border-border-subtle text-xs">
            <div className="space-y-1.5">
              <div className="font-medium text-status-confirmed">Success criteria</div>
              <ul className="list-disc list-inside text-text-secondary space-y-1">
                {vp.success_criteria.length ? vp.success_criteria.map((c, i) => <li key={i}>{c}</li>) : <li>None specified</li>}
              </ul>
            </div>
            <div className="space-y-1.5">
              <div className="font-medium text-[#f29b9e]">Failure criteria</div>
              <ul className="list-disc list-inside text-text-secondary space-y-1">
                {vp.failure_criteria.length ? vp.failure_criteria.map((c, i) => <li key={i}>{c}</li>) : <li>None specified</li>}
              </ul>
            </div>
          </div>

          {vp.metrics_to_monitor.length > 0 && (
            <div className="pt-3 border-t border-border-subtle space-y-1.5">
              <div className="text-xs font-medium text-text-secondary">Metrics to monitor</div>
              <div className="flex flex-wrap gap-1.5">
                {vp.metrics_to_monitor.map((m, i) => (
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
              <div className="font-mono text-text-primary mt-1">{rb.reversible}</div>
            </div>
            <div className="p-3 bg-bg-surface border border-border-subtle rounded-lg">
              <div className="text-text-muted">Previous known-good</div>
              <div className="text-text-secondary mt-1 leading-relaxed">{rb.previous_known_good_state}</div>
            </div>
          </div>

          {rb.triggers.length > 0 && (
            <div className="space-y-1.5 text-xs">
              <div className="font-medium text-text-secondary">Rollback triggers</div>
              <ul className="list-disc list-inside text-text-primary space-y-1">
                {rb.triggers.map((t, i) => (
                  <li key={i}>{t}</li>
                ))}
              </ul>
            </div>
          )}

          {rb.steps.length > 0 && (
            <div className="space-y-2 text-xs">
              <div className="font-medium text-text-secondary">Suggested rollback sequence</div>
              <ol className="list-decimal list-inside text-text-primary space-y-1.5">
                {rb.steps.map((s, i) => (
                  <li key={i} className="leading-relaxed">{s}</li>
                ))}
              </ol>
            </div>
          )}

          {(rb.rollback_risks.length > 0 || rb.unsafe_conditions.length > 0 || rb.missing_information.length > 0) && (
            <div className="p-4 bg-status-warning/10 border border-status-warning/25 rounded-lg text-xs space-y-2">
              <div className="flex items-center gap-1.5 font-medium text-[#ecc573]">
                <AlertTriangle className="w-3.5 h-3.5" strokeWidth={1.5} />
                Rollback risks & limitations
              </div>
              <ul className="list-disc list-inside text-text-secondary space-y-1">
                {[...rb.rollback_risks, ...rb.unsafe_conditions, ...rb.missing_information].map((item, i) => (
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

