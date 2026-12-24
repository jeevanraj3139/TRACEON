import React, { useEffect, useState } from "react";
import { ShieldCheck, CheckCircle2, XCircle, RefreshCw } from "lucide-react";
import { api } from "../api/client";
import type { Hypothesis } from "../types/api";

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

  if (loading) return <div className="p-6 text-sm text-text-secondary">Loading hypotheses...</div>;
  if (hyps.length === 0) return <div className="p-6 text-sm text-text-muted">No hypotheses generated yet.</div>;

  const statusColor: Record<string, string> = {
    CONFIRMED: "border-emerald-500/40 bg-emerald-500/5",
    SUPPORTED: "border-blue-500/40 bg-blue-500/5",
    REJECTED: "border-red-500/30 bg-red-500/5 opacity-80",
    REOPENED: "border-amber-500/40 bg-amber-500/5",
    TESTING: "border-accent/40 bg-bg-surface",
    PROPOSED: "border-border-subtle bg-bg-surface",
    UNRESOLVED: "border-border-subtle bg-bg-surface",
  };

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-xl font-semibold tracking-tight">Hypothesis Board</h1>
        <p className="text-sm text-text-secondary">Competing root-cause hypotheses, scores, refutation checks, and evidence links.</p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {hyps.map((h) => (
          <div key={h.id} className={`border rounded-lg p-4 space-y-3 ${statusColor[h.status] || "border-border-subtle bg-bg-surface"}`}>
            <div className="flex items-start justify-between gap-2">
              <div className="flex items-center gap-2 font-mono text-xs">
                <span className="px-2 py-0.5 rounded bg-bg-elevated border border-border-strong font-semibold">{h.id}</span>
                <span className="px-2 py-0.5 rounded bg-bg-elevated text-text-secondary">{h.failure_class}</span>
                <span className="text-text-muted">{h.component}</span>
              </div>
              <div className="flex items-center gap-2 font-mono text-xs">
                <span className="font-semibold text-accent">{(h.score * 100).toFixed(0)}%</span>
                <span className="px-2 py-0.5 rounded bg-bg-elevated border border-border-strong">{h.status}</span>
              </div>
            </div>

            <p className="text-sm font-medium text-text-primary">{h.statement}</p>

            {/* Score bar */}
            <div className="h-1.5 bg-bg-elevated rounded-full overflow-hidden">
              <div className="h-full bg-accent" style={{ width: `${Math.round(h.score * 100)}%` }} />
            </div>

            {h.challenge_run && (
              <div className="flex items-center gap-1.5 text-xs font-mono text-emerald-400">
                <ShieldCheck className="w-3.5 h-3.5" />
                Adversarial challenge: {h.challenge_survived ? "SURVIVED" : "REFUTED"}
              </div>
            )}

            <div className="grid grid-cols-2 gap-3 text-xs">
              <div>
                <div className="text-emerald-400 font-medium flex items-center gap-1 mb-1">
                  <CheckCircle2 className="w-3.5 h-3.5" /> Supporting ({h.supporting_evidence_ids.length})
                </div>
                <div className="flex flex-wrap gap-1">
                  {h.supporting_evidence_ids.map((eid) => (
                    <button
                      key={eid}
                      onClick={() => onJumpEvidence(eid)}
                      className="px-1.5 py-0.5 font-mono rounded bg-emerald-500/15 text-emerald-300 hover:bg-emerald-500/25"
                    >
                      {eid}
                    </button>
                  ))}
                  {h.supporting_evidence_ids.length === 0 && <span className="text-text-muted">None</span>}
                </div>
              </div>

              <div>
                <div className="text-red-400 font-medium flex items-center gap-1 mb-1">
                  <XCircle className="w-3.5 h-3.5" /> Contradicting ({h.contradicting_evidence_ids.length})
                </div>
                <div className="flex flex-wrap gap-1">
                  {h.contradicting_evidence_ids.map((eid) => (
                    <button
                      key={eid}
                      onClick={() => onJumpEvidence(eid)}
                      className="px-1.5 py-0.5 font-mono rounded bg-red-500/15 text-red-300 hover:bg-red-500/25"
                    >
                      {eid}
                    </button>
                  ))}
                  {h.contradicting_evidence_ids.length === 0 && <span className="text-text-muted">None</span>}
                </div>
              </div>
            </div>

            {h.status_history.length > 0 && (
              <div className="pt-2 border-t border-border-subtle space-y-1">
                <div className="text-[11px] font-mono text-text-muted uppercase flex items-center gap-1">
                  <RefreshCw className="w-3 h-3" /> Status History
                </div>
                {h.status_history.map((sh, i) => (
                  <div key={i} className="text-[11px] text-text-secondary">
                    <span className="font-mono text-text-primary">{sh.to_status}</span>: {sh.reason}
                  </div>
                ))}
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}
