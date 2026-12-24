import React, { useEffect, useState } from "react";
import { Search, ShieldAlert } from "lucide-react";
import { api } from "../api/client";
import type { Evidence } from "../types/api";
import { SimulatedBadge, TrustFlagBadge } from "../components/Badges";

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
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold tracking-tight">Evidence Explorer</h1>
          <p className="text-sm text-text-secondary">
            Redacted, hash-verified, read-only evidence records collected during investigation.
          </p>
        </div>
        <SimulatedBadge />
      </div>

      {/* Filters */}
      <div className="flex flex-wrap items-center gap-3 bg-bg-surface border border-border-subtle rounded-lg p-3">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="w-4 h-4 text-text-muted absolute left-3 top-2.5" />
          <input
            type="text"
            placeholder="Search evidence ID, reference, or content..."
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            className="w-full bg-bg-elevated border border-border-strong rounded-md pl-9 pr-3 py-1.5 text-sm focus:outline-none focus:border-accent"
          />
        </div>
        <select
          value={sourceFilter}
          onChange={(e) => setSourceFilter(e.target.value)}
          className="bg-bg-elevated border border-border-strong rounded-md px-3 py-1.5 text-sm font-mono"
        >
          {sources.map((s) => (
            <option key={s} value={s}>
              {s}
            </option>
          ))}
        </select>
        <label className="inline-flex items-center gap-1.5 text-xs text-text-secondary cursor-pointer">
          <input
            type="checkbox"
            checked={flaggedOnly}
            onChange={(e) => setFlaggedOnly(e.target.checked)}
            className="rounded border-border-strong bg-bg-elevated"
          />
          <ShieldAlert className="w-3.5 h-3.5 text-amber-400" /> Trust Flags Only
        </label>
      </div>

      {filtered.length === 0 ? (
        <div className="p-8 text-center text-sm text-text-muted bg-bg-surface border border-border-subtle rounded-lg">
          No matching evidence records.
        </div>
      ) : (
        <div className="space-y-3">
          {filtered.map((ev) => {
            const isHighlighted = highlightedEvidenceId === ev.id;
            return (
              <div
                key={ev.id}
                className={`bg-bg-surface border rounded-lg p-4 space-y-2 ${
                  isHighlighted ? "border-accent ring-1 ring-accent" : "border-border-subtle"
                }`}
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2 font-mono text-xs">
                    <span className="px-2 py-0.5 rounded bg-accent/15 text-accent font-semibold">{ev.id}</span>
                    <span className="px-2 py-0.5 rounded bg-bg-elevated border border-border-strong">{ev.source_type}</span>
                    <span className="text-text-secondary">{ev.source_reference}</span>
                    {ev.simulated && <SimulatedBadge />}
                  </div>
                  <div className="text-xs font-mono text-text-muted">
                    {ev.event_timestamp || ev.retrieved_at} • sha256:{ev.content_hash}
                  </div>
                </div>

                {ev.trust_flags.length > 0 && (
                  <div className="flex flex-wrap gap-1.5">
                    {ev.trust_flags.map((tf, i) => (
                      <TrustFlagBadge key={i} flagType={tf.flag_type} />
                    ))}
                  </div>
                )}

                <pre className="p-3 bg-bg-canvas border border-border-subtle rounded text-xs font-mono text-text-secondary overflow-x-auto max-h-64 whitespace-pre-wrap">
                  {ev.redacted_content}
                </pre>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
