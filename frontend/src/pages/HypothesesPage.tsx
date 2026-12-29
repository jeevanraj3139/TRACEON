import React, { useCallback, useEffect, useState } from "react";
import { ShieldCheck, CheckCircle2, XCircle, RefreshCw, Layers } from "lucide-react";
import { api } from "../api/client";
import type { Hypothesis } from "../types/api";
import { EmptyState, ErrorBanner, LoadingSkeleton, PageHeader, Panel, SecondaryButton } from "../components/ui";

interface Props {
  investigationId: string;
  onJumpEvidence: (evidenceId: string) => void;
}

function extractEvidenceId(raw: string): string {
  const m = String(raw || "").trim().match(/^(EV-[A-Za-z0-9-]+)/);
  return m ? m[1] : String(raw || "").trim();
}

function formatScore(score: unknown): { label: string; pct: number } | null {
  if (typeof score !== "number" || !Number.isFinite(score)) return null;
  const normalized = score > 1 ? Math.min(100, Math.max(0, score)) : Math.min(100, Math.max(0, score * 100));
  return { label: `${Math.round(normalized)}%`, pct: Math.round(normalized) };
}

function toStringList(value: unknown): string[] {
  if (Array.isArray(value)) return value.map((v) => String(v)).filter(Boolean);
  if (typeof value === "string" && value.trim()) return [value.trim()];
  return [];
}

export function HypothesesPage({ investigationId, onJumpEvidence }: Props) {
  const [hyps, setHyps] = useState<Hypothesis[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback((isCancelled?: () => boolean) => {
    setLoading(true);
    setError(null);
    api
      .getHypotheses(investigationId)
      .then((res) => {
        if (isCancelled?.()) return;
        setHyps(Array.isArray(res) ? res : []);
      })
      .catch((e: unknown) => {
        if (isCancelled?.()) return;
        setHyps([]);
        setError(e instanceof Error ? e.message : "Failed to load hypotheses.");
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
        <PageHeader title="Hypothesis Board" subtitle={`Loading competing hypotheses for ${investigationId}`} />
        <LoadingSkeleton rows={3} />
      </div>
    );
  }

  const statusBadgeStyle: Record<string, string> = {
    CONFIRMED: "text-status-confirmed border-status-confirmed/25 bg-status-confirmed/10",
    SUPPORTED: "text-accent border-accent/25 bg-accent/10",
    REJECTED: "text-[#f29b9e] border-status-critical/25 bg-status-critical/10",
    REOPENED: "text-[#ecc573] border-status-warning/25 bg-status-warning/10",
    TESTING: "text-text-primary border-border-strong bg-bg-elevated",
    PROPOSED: "text-text-secondary border-border-subtle bg-bg-surface",
    UNRESOLVED: "text-text-secondary border-border-subtle bg-bg-surface",
  };

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Competing root-cause analysis"
        title="Hypothesis Board"
        subtitle={`Candidate explanations, confidence scores, refutation status, and evidence links for ${investigationId}.`}
      />

      {error && (
        <div className="space-y-3">
          <ErrorBanner message={error} />
          <SecondaryButton onClick={() => load()}>
            <RefreshCw className="w-3.5 h-3.5" strokeWidth={1.5} /> Retry
          </SecondaryButton>
        </div>
      )}

      {!error && hyps.length === 0 ? (
        <EmptyState
          icon={<Layers className="w-6 h-6" strokeWidth={1.5} />}
          title="No hypotheses generated yet"
          description="Hypotheses appear once the INVESTIGATE agent begins testing competing explanations. False alarms that short-circuit at OBSERVE & DETECT do not generate competing hypotheses."
        />
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          {hyps.map((h) => {
            const scoreInfo = formatScore(h.score);
            const supporting = toStringList(h.supporting_evidence_ids);
            const contradicting = toStringList(h.contradicting_evidence_ids);
            const history = Array.isArray(h.status_history) ? h.status_history : [];
            const statusKey = String(h.status || "PROPOSED").toUpperCase();
            return (
              <Panel
                key={`${h.investigation_id || investigationId}-${h.id}`}
                className={`p-5 space-y-4 ${statusKey === "REJECTED" ? "opacity-85" : ""}`}
              >
                <div className="flex items-start justify-between gap-3">
                  <div className="flex flex-wrap items-center gap-2 font-mono text-xs">
                    <span className="px-2 py-0.5 rounded-md bg-bg-elevated border border-border-strong text-text-primary font-medium">
                      {h.id}
                    </span>
                    <span className="text-text-secondary">{h.failure_class}</span>
                    {h.component && <span className="text-text-muted">{h.component}</span>}
                  </div>
                  <div className="flex items-center gap-2 font-mono text-xs shrink-0">
                    {scoreInfo ? (
                      <span className="text-text-primary tabular-nums">{scoreInfo.label}</span>
                    ) : (
                      <span className="text-text-muted">—</span>
                    )}
                    <span className={`px-2 py-0.5 text-[11px] rounded-md border ${statusBadgeStyle[statusKey] || statusBadgeStyle.UNRESOLVED}`}>
                      {statusKey}
                    </span>
                  </div>
                </div>

                <p className="text-sm text-text-primary leading-relaxed">{h.statement}</p>

                {scoreInfo && (
                  <div className="h-1.5 bg-bg-elevated rounded-full overflow-hidden">
                    <div
                      className={`h-full rounded-full ${statusKey === "REJECTED" ? "bg-status-critical" : "bg-accent"}`}
                      style={{ width: `${scoreInfo.pct}%` }}
                    />
                  </div>
                )}

                {h.challenge_run && (
                  <div className="flex items-center gap-1.5 text-xs font-mono text-status-confirmed">
                    <ShieldCheck className="w-4 h-4" strokeWidth={1.5} />
                    Adversarial challenge: {h.challenge_survived ? "survived" : "refuted"}
                  </div>
                )}

                <div className="grid grid-cols-2 gap-4 text-xs">
                  <div>
                    <div className="text-text-secondary flex items-center gap-1.5 mb-2">
                      <CheckCircle2 className="w-3.5 h-3.5 text-status-confirmed" strokeWidth={1.5} />
                      <span>Supporting ({supporting.length})</span>
                    </div>
                    <div className="flex flex-wrap gap-1.5">
                      {supporting.map((raw) => {
                        const eid = extractEvidenceId(raw);
                        return (
                          <button
                            key={raw}
                            onClick={() => onJumpEvidence(eid)}
                            className="px-2 py-0.5 font-mono text-[11px] rounded-md bg-status-confirmed/10 text-status-confirmed border border-status-confirmed/25 hover:bg-status-confirmed/20 transition-colors"
                          >
                            {eid}
                          </button>
                        );
                      })}
                      {supporting.length === 0 && (
                        <span className="text-text-muted font-mono">None</span>
                      )}
                    </div>
                  </div>

                  <div>
                    <div className="text-text-secondary flex items-center gap-1.5 mb-2">
                      <XCircle className="w-3.5 h-3.5 text-status-critical" strokeWidth={1.5} />
                      <span>Contradicting ({contradicting.length})</span>
                    </div>
                    <div className="flex flex-wrap gap-1.5">
                      {contradicting.map((raw) => {
                        const eid = extractEvidenceId(raw);
                        return (
                          <button
                            key={raw}
                            onClick={() => onJumpEvidence(eid)}
                            className="px-2 py-0.5 font-mono text-[11px] rounded-md bg-status-critical/10 text-[#f29b9e] border border-status-critical/25 hover:bg-status-critical/20 transition-colors"
                          >
                            {eid}
                          </button>
                        );
                      })}
                      {contradicting.length === 0 && (
                        <span className="text-text-muted font-mono">None</span>
                      )}
                    </div>
                  </div>
                </div>

                {history.length > 0 && (
                  <div className="pt-3 border-t border-border-subtle space-y-1.5">
                    <div className="text-xs text-text-muted flex items-center gap-1.5">
                      <RefreshCw className="w-3 h-3" strokeWidth={1.5} /> Status history
                    </div>
                    {history.map((sh, i) => (
                      <div key={i} className="text-xs text-text-secondary leading-relaxed">
                        <span className="font-mono text-text-primary">{sh.to_status}</span>: {sh.reason}
                      </div>
                    ))}
                  </div>
                )}
              </Panel>
            );
          })}
        </div>
      )}
    </div>
  );
}
