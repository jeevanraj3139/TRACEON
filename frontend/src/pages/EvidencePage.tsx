import React, { useEffect, useState } from "react";
import { Search, ShieldAlert, FileSearch } from "lucide-react";
import { api } from "../api/client";
import type { Evidence } from "../types/api";
import { SimulatedBadge, TrustFlagBadge } from "../components/Badges";
import { EmptyState, PageHeader, Panel } from "../components/ui";

interface Props {
  investigationId: string;
  highlightedEvidenceId?: string | null;
}

export function EvidencePage({ investigationId, highlightedEvidenceId }: Props) {
  const [items, setItems] = useState<Evidence[]>([]);
  const [query, setQuery] = useState("");
  const [sourceFilter, setSourceFilter] = useState("ALL");
  const [flaggedOnly, setFlaggedOnly] = useState(false);

  useEffect(() => {
    api.getEvidence(investigationId).then(setItems);
  }, [investigationId]);

  const sources = ["ALL", ...Array.from(new Set(items.map((i) => i.source_type)))];
  const filtered = items.filter((ev) => {
    if (sourceFilter !== "ALL" && ev.source_type !== sourceFilter) return false;
    if (flaggedOnly && ev.trust_flags.length === 0) return false;
    if (query) {
      const q = query.toLowerCase();
      return (
        ev.id.toLowerCase().includes(q) ||
        ev.source_reference.toLowerCase().includes(q) ||
        ev.redacted_content.toLowerCase().includes(q)
      );
    }
    return true;
  });

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Forensic evidence"
        title="Evidence Explorer"
        subtitle={`Full redacted, SHA-256 verified evidence records persisted for ${investigationId}.`}
        actions={<SimulatedBadge />}
      />

      {/* Filter Toolbar */}
      <Panel className="p-3.5 flex flex-wrap items-center gap-3">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="w-4 h-4 text-text-muted absolute left-3 top-2.5" strokeWidth={1.5} />
          <input
            type="text"
            placeholder="Search evidence"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            className="w-full h-9 bg-bg-elevated border border-border-subtle rounded-lg pl-9 pr-3 text-xs font-mono text-text-primary focus:outline-none focus:border-accent transition-colors"
          />
        </div>
        <select
          value={sourceFilter}
          onChange={(e) => setSourceFilter(e.target.value)}
          className="h-9 bg-bg-elevated border border-border-subtle rounded-lg px-3 text-xs font-mono text-text-primary focus:outline-none focus:border-accent transition-colors"
        >
          {sources.map((s) => (
            <option key={s} value={s}>
              {s}
            </option>
          ))}
        </select>
        <label className="inline-flex items-center gap-2 text-xs text-text-secondary cursor-pointer px-1">
          <input
            type="checkbox"
            checked={flaggedOnly}
            onChange={(e) => setFlaggedOnly(e.target.checked)}
            className="rounded border-border-strong bg-bg-elevated accent-[#2dd4bf]"
          />
          <ShieldAlert className="w-4 h-4 text-status-warning" strokeWidth={1.5} />
          Trust flags only
        </label>
        <span className="text-xs font-mono text-text-muted ml-auto">
          {filtered.length} of {items.length}
        </span>
      </Panel>

      {filtered.length === 0 ? (
        <EmptyState
          icon={<FileSearch className="w-6 h-6" strokeWidth={1.5} />}
          title="No matching evidence records"
          description="Adjust your search query or source filter to inspect collected evidence."
        />
      ) : (
        <div className="space-y-3">
          {filtered.map((ev) => {
            const isHighlighted = highlightedEvidenceId === ev.id;
            return (
              <Panel
                key={ev.id}
                className={`p-5 space-y-3 ${
                  isHighlighted ? "border-accent/60 bg-bg-elevated" : "border-border-subtle"
                }`}
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2 font-mono text-xs">
                    <span className="px-2 py-0.5 rounded-md bg-accent/10 text-accent border border-accent/25 font-medium">
                      {ev.id}
                    </span>
                    <span className="px-2 py-0.5 rounded-md bg-bg-elevated border border-border-subtle text-text-primary">
                      {ev.source_type}
                    </span>
                    <span className="text-text-secondary">{ev.source_reference}</span>
                  </div>
                  <div className="text-[11px] font-mono text-text-muted tabular-nums">
                    {ev.event_timestamp || ev.retrieved_at} · sha256:{ev.content_hash.slice(0, 12)}
                  </div>
                </div>

                {ev.trust_flags.length > 0 && (
                  <div className="flex flex-wrap gap-1.5">
                    {ev.trust_flags.map((tf, i) => (
                      <TrustFlagBadge key={i} flagType={tf.flag_type} />
                    ))}
                  </div>
                )}

                <pre className="p-3.5 bg-bg-surface border border-border-subtle rounded-lg text-xs font-mono text-text-secondary overflow-x-auto max-h-64 whitespace-pre-wrap leading-relaxed">
                  {ev.redacted_content}
                </pre>
              </Panel>
            );
          })}
        </div>
      )}
    </div>
  );
}
