import React, { useEffect, useState } from "react";
import { Download, ExternalLink, FileText, ShieldCheck } from "lucide-react";
import { api } from "../api/client";
import type { Investigation } from "../types/api";
import { ErrorBanner, LoadingSkeleton, PageHeader, Panel, SecondaryButton, SectionLabel } from "../components/ui";

interface Props {
  investigations: Investigation[];
  activeInvestigationId: string;
}

interface SubmissionDoc {
  id: string;
  filename: string;
  path: string;
  media_type: string;
  available: boolean;
  size_bytes: number;
}

export function SubmissionCompliancePage({ investigations, activeInvestigationId }: Props) {
  const [docs, setDocs] = useState<SubmissionDoc[]>([]);
  const [usage, setUsage] = useState<Awaited<ReturnType<typeof api.getUsageSummary>> | null>(null);
  const [selectedInv, setSelectedInv] = useState<string>(activeInvestigationId || "");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!selectedInv && investigations.length > 0) {
      setSelectedInv(investigations[0].id);
    }
  }, [investigations, selectedInv]);

  useEffect(() => {
    setLoading(true);
    Promise.all([api.listSubmissionDocs(), api.getUsageSummary()])
      .then(([d, u]) => {
        setDocs(d);
        setUsage(u);
        setError(null);
      })
      .catch((e: unknown) => setError(e instanceof Error ? e.message : "Failed to load submission data"))
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <div className="space-y-6">
        <PageHeader title="Submission & Compliance" subtitle="Loading deliverables and usage summary" />
        <LoadingSkeleton rows={4} />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="IIT Madras SHAASTRA 2027 · FedEx SMART Center"
        title="Submission & Compliance"
        subtitle="Verified hackathon deliverables, auditable traces, live usage declaration, safety controls, and open-source attribution."
        actions={
          <a
            href="https://github.com/jeevanraj3139/TRACEON"
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-2 h-9 px-3.5 text-[13px] font-medium rounded-lg bg-bg-elevated hover:bg-bg-hover border border-border-strong text-text-primary transition-colors"
          >
            GitHub repository <ExternalLink className="w-3.5 h-3.5" strokeWidth={1.5} />
          </a>
        }
      />

      {error && <ErrorBanner message={error} />}

      {/* 1. Official Design Document & Deliverables */}
      <Panel className="p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <SectionLabel>Submission documents (strict allowlist)</SectionLabel>
          <span className="text-xs font-mono text-text-muted">{docs.filter((d) => d.available).length} / {docs.length} available</span>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
          {docs.map((doc) => (
            <div
              key={doc.id}
              className="p-3.5 bg-bg-surface border border-border-subtle rounded-lg flex items-center justify-between gap-3"
            >
              <div className="min-w-0">
                <div className="flex items-center gap-2 text-xs font-mono text-text-primary truncate">
                  <FileText className="w-3.5 h-3.5 text-text-muted shrink-0" strokeWidth={1.5} />
                  <span className="truncate" title={doc.filename}>{doc.filename}</span>
                </div>
                <div className="text-[11px] font-mono text-text-muted mt-1">
                  {doc.available ? `${(doc.size_bytes / 1024).toFixed(1)} kB` : "Missing"}
                </div>
              </div>
              {doc.available && (
                <a
                  href={`/api/submission/docs/${doc.id}`}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1 px-2.5 py-1.5 text-xs font-mono rounded-md bg-bg-elevated hover:bg-bg-hover border border-border-strong text-text-primary shrink-0 transition-colors"
                >
                  <Download className="w-3 h-3" strokeWidth={1.5} />
                  Open
                </a>
              )}
            </div>
          ))}
        </div>
      </Panel>

      {/* 2. Per-Investigation Approval Package & Reasoning Trace Exports */}
      <Panel className="p-6 space-y-4">
        <SectionLabel>Per-investigation exports (approval package &amp; reasoning trace)</SectionLabel>
        <div className="flex flex-wrap items-center gap-3">
          <select
            aria-label="Export Investigation"
            value={selectedInv}
            onChange={(e) => setSelectedInv(e.target.value)}
            className="h-9 bg-bg-elevated border border-border-subtle rounded-lg px-3 text-xs font-mono text-text-primary focus:outline-none focus:border-accent"
          >
            {investigations.length === 0 && <option value="">No investigations</option>}
            {investigations.map((inv) => (
              <option key={inv.id} value={inv.id}>
                {inv.id} · {inv.bundle_id} ({inv.verdict || inv.state})
              </option>
            ))}
          </select>
          {selectedInv && (
            <>
              <a
                href={`/api/investigations/${selectedInv}/approval-package`}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1.5 h-9 px-3 text-xs font-mono rounded-lg bg-bg-elevated hover:bg-bg-hover border border-border-strong text-text-primary"
              >
                <Download className="w-3.5 h-3.5" strokeWidth={1.5} /> Package JSON
              </a>
              <a
                href={`/api/investigations/${selectedInv}/approval-package/markdown`}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1.5 h-9 px-3 text-xs font-mono rounded-lg bg-bg-elevated hover:bg-bg-hover border border-border-strong text-text-primary"
              >
                <Download className="w-3.5 h-3.5" strokeWidth={1.5} /> Package Markdown
              </a>
              <a
                href={`/api/investigations/${selectedInv}/trace/export?format=json`}
                className="inline-flex items-center gap-1.5 h-9 px-3 text-xs font-mono rounded-lg bg-bg-elevated hover:bg-bg-hover border border-border-strong text-text-primary"
              >
                <Download className="w-3.5 h-3.5" strokeWidth={1.5} /> Trace JSON
              </a>
              <a
                href={`/api/investigations/${selectedInv}/trace/export?format=markdown`}
                className="inline-flex items-center gap-1.5 h-9 px-3 text-xs font-mono rounded-lg bg-bg-elevated hover:bg-bg-hover border border-border-strong text-text-primary"
              >
                <Download className="w-3.5 h-3.5" strokeWidth={1.5} /> Trace Markdown
              </a>
            </>
          )}
        </div>
        <p className="text-xs text-text-muted">
          Traces contain observable hypotheses, tool dispatches, evidence hashes, verification checks, and human decisions—never private model chain-of-thought or credentials.
        </p>
      </Panel>

      {/* 3. Live Usage Declaration Summary */}
      {usage && (
        <Panel className="p-6 space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <SectionLabel>Live usage declaration (from SQLite &amp; runtime)</SectionLabel>
            <SecondaryButton
              onClick={() => {
                const blob = new Blob([JSON.stringify(usage, null, 2)], { type: "application/json" });
                const url = URL.createObjectURL(blob);
                const a = document.createElement("a");
                a.href = url;
                a.download = "TRACEON_USAGE_DECLARATION.json";
                a.click();
                URL.revokeObjectURL(url);
              }}
            >
              <Download className="w-3.5 h-3.5" strokeWidth={1.5} /> Download JSON
            </SecondaryButton>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 text-xs">
            <div className="p-4 bg-bg-surface border border-border-subtle rounded-lg space-y-1">
              <div className="text-text-muted">Model</div>
              <div className="font-mono text-text-primary break-all">{usage.configured_model}</div>
              <div className="text-text-muted font-mono">temp={usage.temperature} · max_out={usage.max_output_tokens}</div>
            </div>
            <div className="p-4 bg-bg-surface border border-border-subtle rounded-lg space-y-1">
              <div className="text-text-muted">Investigations</div>
              <div className="font-mono text-xl font-medium text-text-primary tabular-nums">
                {usage.aggregate_usage.total_investigations}
              </div>
              <div className="text-text-muted font-mono">
                {usage.aggregate_usage.live_investigations} live · {usage.aggregate_usage.replay_investigations} replay
              </div>
            </div>
            <div className="p-4 bg-bg-surface border border-border-subtle rounded-lg space-y-1">
              <div className="text-text-muted">Cumulative tokens</div>
              <div className="font-mono text-xl font-medium text-accent tabular-nums">
                {usage.aggregate_usage.total_tokens.toLocaleString()}
              </div>
              <div className="text-text-muted font-mono">
                {usage.aggregate_usage.total_llm_calls} LLM calls · {usage.aggregate_usage.total_retries} retries
              </div>
            </div>
            <div className="p-4 bg-bg-surface border border-border-subtle rounded-lg space-y-1">
              <div className="text-text-muted">Read-only tool calls</div>
              <div className="font-mono text-xl font-medium text-text-primary tabular-nums">
                {usage.aggregate_usage.total_tool_calls}
              </div>
              <div className="text-text-muted font-mono">
                {usage.aggregate_usage.total_elapsed_seconds}s cumulative
              </div>
            </div>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 text-xs font-mono">
            <div className="p-4 bg-bg-surface border border-border-subtle rounded-lg space-y-2">
              <div className="text-text-muted font-sans font-medium">Runtime versions</div>
              <div className="grid grid-cols-2 gap-2 text-text-secondary">
                {Object.entries(usage.runtime_versions).map(([k, v]) => (
                  <div key={k} className="flex justify-between pr-2">
                    <span className="text-text-muted">{k}</span>
                    <span className="text-text-primary">{v}</span>
                  </div>
                ))}
              </div>
            </div>
            <div className="p-4 bg-bg-surface border border-border-subtle rounded-lg space-y-2">
              <div className="text-text-muted font-sans font-medium">Task prompt SHA-256 prefixes</div>
              <div className="space-y-1 text-text-secondary">
                {Object.entries(usage.prompt_hashes_sha256_16).map(([k, v]) => (
                  <div key={k} className="flex justify-between gap-2">
                    <span className="text-text-muted truncate">{k}</span>
                    <span className="text-text-primary">{v}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>

          <p className="text-xs text-text-muted">{usage.token_breakdown_note}</p>
        </Panel>
      )}

      {/* 4. Safety & Attribution Footer */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <Panel className="p-5 space-y-2.5 text-xs">
          <div className="flex items-center gap-2 text-text-primary font-medium">
            <ShieldCheck className="w-4 h-4 text-status-confirmed" strokeWidth={1.5} />
            Safety boundary
          </div>
          <ul className="list-disc list-inside text-text-secondary space-y-1 leading-relaxed">
            <li>19 read-only tools only; <code>RECOMMEND</code> agent has 0 tools.</li>
            <li>Original evidence bundles mounted <code>:ro</code> (348/348 SHA-256 verified unchanged).</li>
            <li>Mandatory human approval gate; no remediation is ever executed.</li>
            <li>Pre-persistence redaction and <code>&lt;untrusted_data&gt;</code> injection isolation enabled.</li>
          </ul>
        </Panel>

        <Panel className="p-5 space-y-2.5 text-xs">
          <SectionLabel>Open-source &amp; design attribution</SectionLabel>
          <p className="text-text-secondary leading-relaxed">
            Built with CrewAI, FastAPI, Pydantic v2, NetworkX, React, TypeScript, Vite, Tailwind CSS, React Flow, Recharts, Lucide, Fontsource (Inter, JetBrains Mono), and NVIDIA NIM (<code>nvidia/nemotron-3.5-lightning-30b-a3b</code>).
          </p>
          <p className="text-text-muted leading-relaxed">
            Visual refinement methodology: <strong>unslop</strong> by Damir Sokolovsky (<code>@heydamir</code>), CC BY 4.0.
          </p>
        </Panel>
      </div>
    </div>
  );
}
