import React, { useEffect, useState } from "react";
import { ArrowRight, ShieldCheck, RefreshCw, AlertTriangle } from "lucide-react";
import { api } from "../api/client";
import type { RemediationRecommendation } from "../types/api";
import { EmptyState, ErrorBanner, LoadingSkeleton, PageHeader, Panel, PrimaryButton, SecondaryButton, SectionLabel } from "../components/ui";

interface Props {
  investigationId: string;
  onJumpEvidence: (evidenceId: string) => void;
  onOpenApproval: () => void;
}

export function RemediationStudioPage({ investigationId, onJumpEvidence, onOpenApproval }: Props) {
  const [recs, setRecs] = useState<RemediationRecommendation[]>([]);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    try {
      const items = await api.getRecommendations(investigationId);
      setRecs(items);
      setError(null);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Failed to load recommendations");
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
      await api.generateLevel2(investigationId);
      await load();
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Failed to generate Level 02 recommendation");
    } finally {
      setGenerating(false);
    }
  };

  const rec = recs[0];

  const riskColor = (level: string) => {
    if (level === "CRITICAL" || level === "HIGH") return "text-[#f29b9e] border-status-critical/25 bg-status-critical/10";
    if (level === "MEDIUM") return "text-[#ecc573] border-status-warning/25 bg-status-warning/10";
    if (level === "LOW") return "text-status-confirmed border-status-confirmed/25 bg-status-confirmed/10";
    return "text-text-secondary border-border-subtle bg-bg-elevated";
  };

  const renderDiff = (diff: string) => {
    const lines = diff.split("\n");
    return (
      <pre className="p-3.5 bg-bg-surface border border-border-subtle rounded-lg text-xs font-mono overflow-x-auto leading-relaxed">
        {lines.map((line, i) => {
          const isAdd = line.startsWith("+") && !line.startsWith("+++");
          const isDel = line.startsWith("-") && !line.startsWith("---");
          return (
            <div
              key={i}
              className={
                isAdd
                  ? "bg-status-confirmed/10 text-status-confirmed px-2 -mx-2"
                  : isDel
                    ? "bg-status-critical/10 text-[#f29b9e] px-2 -mx-2"
                    : "text-text-secondary"
              }
            >
              {line || " "}
            </div>
          );
        })}
      </pre>
    );
  };

  if (loading) {
    return (
      <div className="space-y-6">
        <PageHeader title="Remediation Studio" subtitle="Loading Level 02 recommendations" />
        <LoadingSkeleton rows={4} />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Level 02 · Proposed changes only"
        title="Remediation Studio"
        subtitle="Evidence-grounded remediation recommendations, alternatives comparison, and read-only change previews. Nothing is executed."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <span className="px-2.5 py-1 text-[11px] font-mono rounded-md bg-bg-elevated text-text-secondary border border-border-subtle">
              PROPOSED CHANGE — NOT APPLIED
            </span>
            <SecondaryButton onClick={handleGenerate} disabled={generating}>
              <RefreshCw className="w-3.5 h-3.5" strokeWidth={1.5} />
              {generating ? "Generating..." : rec ? "Regenerate v" + (rec.version + 1) : "Generate recommendation"}
            </SecondaryButton>
            {rec && (
              <PrimaryButton onClick={onOpenApproval}>
                Approval package <ArrowRight className="w-4 h-4" strokeWidth={1.5} />
              </PrimaryButton>
            )}
          </div>
        }
      />

      {error && <ErrorBanner message={error} />}

      {!rec ? (
        <EmptyState
          icon={<ShieldCheck className="w-6 h-6" strokeWidth={1.5} />}
          title="No Level 02 remediation generated yet"
          description="Generate an evidence-grounded recommendation, risk assessment, validation plan, rollback strategy, and approval package from the completed Level 01 diagnosis."
          action={
            <PrimaryButton onClick={handleGenerate} disabled={generating}>
              {generating ? "Running RECOMMEND agent..." : "Generate Level 02 package"}
            </PrimaryButton>
          }
        />
      ) : (
        <div className="space-y-6">
          {/* Advisory Guard Banner */}
          <div className="px-4 py-3 rounded-lg bg-bg-panel border border-border-strong text-xs text-text-secondary flex flex-wrap items-center justify-between gap-2">
            <span>TRACEON recommends. Engineers decide. No changes are applied.</span>
            <span className="font-mono text-[11px] text-text-muted">
              execution_allowed: <span className="text-status-confirmed">false</span> · {rec.recommendation_id} (v{rec.version})
            </span>
          </div>

          {/* Summary Row */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <Panel className="p-5 space-y-2">
              <SectionLabel>Verification status</SectionLabel>
              <div className="font-mono text-sm font-medium text-text-primary">{rec.verification.status}</div>
              <div className="text-xs text-text-muted">{rec.recommendation_type}</div>
            </Panel>
            <Panel className="p-5 space-y-2">
              <SectionLabel>Overall risk</SectionLabel>
              <div>
                <span className={`inline-flex px-2 py-0.5 text-xs font-mono rounded-md border ${riskColor(rec.risk_assessment.overall_risk_level)}`}>
                  {rec.risk_assessment.overall_risk_level}
                </span>
              </div>
              <div className="text-xs text-text-muted line-clamp-2">{rec.risk_assessment.rationale}</div>
            </Panel>
            <Panel className="p-5 space-y-2">
              <SectionLabel>Grounding confidence</SectionLabel>
              <div className="font-mono text-xl font-medium text-accent tabular-nums">
                {Math.round(rec.confidence * 100)}%
              </div>
              <div className="text-xs text-text-muted">{rec.confidence_note}</div>
            </Panel>
          </div>

          {/* Main Recommendation */}
          <Panel className="p-6 space-y-4">
            <div className="space-y-1.5">
              <SectionLabel>Preferred recommendation</SectionLabel>
              <h2 className="text-lg font-medium text-text-primary">{rec.title}</h2>
              <p className="text-sm text-text-secondary leading-relaxed">{rec.summary}</p>
            </div>

            <div className="p-4 rounded-lg bg-bg-surface border border-border-subtle space-y-1.5 text-xs">
              <div className="text-text-muted font-medium">Root cause addressed</div>
              <div className="text-text-primary leading-relaxed">{rec.root_cause_addressed}</div>
            </div>

            {rec.selection_rationale && (
              <div className="text-xs text-text-secondary leading-relaxed">
                <span className="text-text-muted font-medium mr-2">Selection rationale:</span>
                {rec.selection_rationale}
              </div>
            )}

            <div className="flex flex-wrap gap-1.5">
              {rec.evidence_refs.map((eid) => (
                <button
                  key={eid}
                  onClick={() => onJumpEvidence(eid)}
                  className="px-2 py-0.5 font-mono text-[11px] rounded-md bg-accent/10 text-accent border border-accent/25 hover:bg-accent/20 transition-colors"
                >
                  {eid}
                </button>
              ))}
            </div>
          </Panel>

          {/* Proposed Change Previews (Read-Only Diff Viewer) */}
          {rec.proposed_changes.length > 0 && (
            <Panel className="p-6 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <SectionLabel>Proposed change preview</SectionLabel>
                <span className="text-[11px] font-mono text-[#ecc573] px-2 py-0.5 rounded-md bg-status-warning/10 border border-status-warning/25">
                  PROPOSED CHANGE — NOT APPLIED
                </span>
              </div>
              <div className="space-y-4">
                {rec.proposed_changes.map((chg) => (
                  <div key={chg.change_id} className="space-y-2.5 p-4 bg-bg-canvas border border-border-subtle rounded-lg">
                    <div className="flex flex-wrap items-center justify-between gap-2 text-xs font-mono">
                      <span className="text-text-primary font-medium">{chg.file_or_config_ref}</span>
                      <span className="text-text-muted">
                        {chg.change_type}{chg.is_conceptual ? " · conceptual" : ""} · applied: false
                      </span>
                    </div>
                    <p className="text-xs text-text-secondary leading-relaxed">{chg.explanation}</p>
                    {chg.unified_diff ? (
                      renderDiff(chg.unified_diff)
                    ) : (
                      (chg.observed_content || chg.proposed_content) && (
                        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                          {chg.observed_content && (
                            <pre className="p-3 bg-bg-surface border border-border-subtle rounded-lg text-xs font-mono text-[#f29b9e] overflow-x-auto whitespace-pre-wrap">
                              {chg.observed_content}
                            </pre>
                          )}
                          {chg.proposed_content && (
                            <pre className="p-3 bg-bg-surface border border-border-subtle rounded-lg text-xs font-mono text-status-confirmed overflow-x-auto whitespace-pre-wrap">
                              {chg.proposed_content}
                            </pre>
                          )}
                        </div>
                      )
                    )}
                  </div>
                ))}
              </div>
            </Panel>
          )}

          {/* Alternatives Comparison */}
          {rec.alternatives.length > 0 && (
            <div className="space-y-3">
              <SectionLabel>Remediation alternatives ({rec.alternatives.length})</SectionLabel>
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                {rec.alternatives.map((alt) => (
                  <Panel
                    key={alt.alternative_id}
                    className={`p-5 space-y-3 ${alt.is_preferred ? "border-accent/45" : "border-border-subtle"}`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <div className="text-xs font-mono text-text-muted">{alt.alternative_id}</div>
                        <div className="text-sm font-medium text-text-primary mt-0.5">{alt.title}</div>
                      </div>
                      <div className="flex items-center gap-1.5 shrink-0">
                        {alt.is_preferred && (
                          <span className="px-2 py-0.5 text-[11px] font-mono rounded-md bg-accent/10 text-accent border border-accent/25">
                            Preferred
                          </span>
                        )}
                        <span className={`px-2 py-0.5 text-[11px] font-mono rounded-md border ${riskColor(alt.risk_level)}`}>
                          {alt.risk_level}
                        </span>
                      </div>
                    </div>
                    <p className="text-xs text-text-secondary leading-relaxed">{alt.description}</p>
                    <div className="grid grid-cols-2 gap-2 text-[11px] font-mono text-text-muted">
                      <div>Complexity: <span className="text-text-secondary">{alt.complexity}</span></div>
                      <div>Reversibility: <span className="text-text-secondary">{alt.reversibility}</span></div>
                    </div>
                    {alt.tradeoffs && (
                      <div className="text-xs text-text-secondary border-t border-border-subtle pt-2.5">
                        <span className="text-text-muted mr-1.5">Tradeoffs:</span>{alt.tradeoffs}
                      </div>
                    )}
                  </Panel>
                ))}
              </div>
            </div>
          )}

          {/* Uncertainties & Limitations */}
          {(rec.missing_information.length > 0 || rec.limitations.length > 0) && (
            <Panel className="p-5 space-y-2.5">
              <SectionLabel className="flex items-center gap-1.5">
                <AlertTriangle className="w-3.5 h-3.5 text-status-warning" strokeWidth={1.5} />
                Limitations & missing information
              </SectionLabel>
              <ul className="list-disc list-inside text-xs text-text-secondary space-y-1">
                {[...rec.missing_information, ...rec.limitations].map((item, i) => (
                  <li key={i}>{item}</li>
                ))}
              </ul>
            </Panel>
          )}
        </div>
      )}
    </div>
  );
}

