import React, { useEffect, useState } from "react";
import { ShieldCheck, CheckCircle2, XCircle, RefreshCw, Layers } from "lucide-react";
import { api } from "../api/client";
import type { Hypothesis } from "../types/api";
import { EmptyState, LoadingSkeleton, PageHeader, Panel } from "../components/ui";

interface Props {
  investigationId: string;
  onJumpEvidence: (evidenceId: string) => void;
}

export function HypothesesPage({ investigationId, onJumpEvidence }: Props) {
  const [hyps, setHyps] = useState<Hypothesis[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    api
      .getHypotheses(investigationId)
      .then(setHyps)
      .finally(() => setLoading(false));
  }, [investigationId]);

  if (loading) {
    return (
      <div className="space-y-6">
        <PageHeader eyebrow="COMPETING ROOT-CAUSE ANALYSIS" title="Hypothesis Board" />
        <LoadingSkeleton rows={3} />
      </div>
    );
  }

  const statusStyle: Record<string, string> = {
    CONFIRMED: "border-emerald-500/45 bg-emerald-500/5",
    SUPPORTED: "border-accent/45 bg-accent/5",
    REJECTED: "border-red-500/35 bg-red-500/5 opacity-80",
    REOPENED: "border-amber-500/45 bg-amber-500/5",
    TESTING: "border-accent/30 bg-bg-panel",
    PROPOSED: "border-border-subtle bg-bg-panel",
    UNRESOLVED: "border-border-subtle bg-bg-panel",
  };

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="COMPETING ROOT-CAUSE ANALYSIS"
        title="Hypothesis Board"
        subtitle={`Structured competing hypotheses, confidence scores, refutation checks, and evidence links for ${investigationId}.`}
      />

      {hyps.length === 0 ? (
        <EmptyState
          icon={<Layers className="w-7 h-7" />}
          title="No hypotheses generated yet"
          description="Hypotheses appear once the INVESTIGATE agent begins testing competing explanations."
        />
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          {hyps.map((h) => (
            <Panel key={h.id} className={`p-4 space-y-3.5 ${statusStyle[h.status] || "border-border-subtle bg-bg-panel"}`}>
              <div className="flex items-start justify-between gap-2">
                <div className="flex flex-wrap items-center gap-1.5 font-mono text-[11px]">
                  <span className="px-2 py-0.5 rounded bg-bg-elevated border border-border-strong font-semibold text-text-primary">
                    {h.id}
                  </span>
                  <span className="px-2 py-0.5 rounded bg-bg-elevated text-text-secondary">{h.failure_class}</span>
                  <span className="text-text-muted">{h.component}</span>
                </div>
                <div className="flex items-center gap-2 font-mono text-xs shrink-0">
                  <span className="font-semibold text-accent tabular-nums">{(h.score * 100).toFixed(0)}%</span>
                  <span className="px-2 py-0.5 text-[10px] uppercase rounded bg-bg-elevated border border-border-strong">
                    {h.status}
                  </span>
                </div>
              </div>

              <p className="text-sm font-medium text-text-primary leading-relaxed">{h.statement}</p>

              <div className="h-1.5 bg-bg-elevated rounded-full overflow-hidden">
                <div
                  className={`h-full transition-all ${h.status === "REJECTED" ? "bg-status-critical" : "bg-accent"}`}
                  style={{ width: `${Math.round(h.score * 100)}%` }}
                />
              </div>

              {h.challenge_run && (
                <div className="flex items-center gap-1.5 text-xs font-mono text-emerald-400">
                  <ShieldCheck className="w-3.5 h-3.5" />
                  Adversarial challenge: {h.challenge_survived ? "SURVIVED" : "REFUTED"}
                </div>
              )}

              <div className="grid grid-cols-2 gap-3 text-xs">
                <div>
                  <div className="text-emerald-400 font-mono text-[11px] flex items-center gap-1 mb-1.5">
                    <CheckCircle2 className="w-3.5 h-3.5" /> Supporting ({h.supporting_evidence_ids.length})
                  </div>
                  <div className="flex flex-wrap gap-1">
                    {h.supporting_evidence_ids.map((eid) => (
                      <button
                        key={eid}
                        onClick={() => onJumpEvidence(eid)}
                        className="px-1.5 py-0.5 font-mono text-[11px] rounded bg-emerald-500/12 text-emerald-300 border border-emerald-500/25 hover:bg-emerald-500/20"
                      >
                        {eid}
                      </button>
                    ))}
                    {h.supporting_evidence_ids.length === 0 && <span className="text-text-muted font-mono">None</span>}
                  </div>
                </div>

                <div>
                  <div className="text-red-400 font-mono text-[11px] flex items-center gap-1 mb-1.5">
                    <XCircle className="w-3.5 h-3.5" /> Contradicting ({h.contradicting_evidence_ids.length})
                  </div>
                  <div className="flex flex-wrap gap-1">
                    {h.contradicting_evidence_ids.map((eid) => (
                      <button
                        key={eid}
                        onClick={() => onJumpEvidence(eid)}
                        className="px-1.5 py-0.5 font-mono text-[11px] rounded bg-red-500/12 text-red-300 border border-red-500/25 hover:bg-red-500/20"
                      >
                        {eid}
                      </button>
                    ))}
                    {h.contradicting_evidence_ids.length === 0 && <span className="text-text-muted font-mono">None</span>}
                  </div>
                </div>
              </div>

              {h.status_history.length > 0 && (
                <div className="pt-2.5 border-t border-border-subtle space-y-1">
                  <div className="text-[10px] font-mono text-text-muted uppercase tracking-wider flex items-center gap-1">
                    <RefreshCw className="w-3 h-3" /> Status History
                  </div>
                  {h.status_history.map((sh, i) => (
                    <div key={i} className="text-[11px] text-text-secondary">
                      <span className="font-mono text-text-primary">{sh.to_status}</span>: {sh.reason}
                    </div>
                  ))}
                </div>
              )}
            </Panel>
          ))}
        </div>
      )}
    </div>
  );
}
