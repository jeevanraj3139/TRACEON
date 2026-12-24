import React, { useEffect, useState } from "react";
import { Play, PlusCircle, Upload, AlertCircle, Sparkles } from "lucide-react";
import { api } from "../api/client";
import type { ScenarioInfo } from "../types/api";
import { SimulatedBadge } from "../components/Badges";

interface Props {
  onInvestigationStarted: (investigationId: string) => void;
}

export function WorkspacePage({ onInvestigationStarted }: Props) {
  const [scenarios, setScenarios] = useState<ScenarioInfo[]>([]);
  const [faultTypes, setFaultTypes] = useState<string[]>([]);
  const [selectedBundle, setSelectedBundle] = useState<string>("");
  const [signalTitle, setSignalTitle] = useState("Warehouse freshness SLA breach on dw.fact_deliveries");
  const [signalSource, setSignalSource] = useState("monitoring_alert");
  const [replayMode, setReplayMode] = useState(false);

  const [genFault, setGenFault] = useState("sql_transform");
  const [genSeed, setGenSeed] = useState(202);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const loadData = async () => {
    try {
      const [scens, fts] = await Promise.all([api.listScenarios(), api.listFaultTypes()]);
      setScenarios(scens);
      setFaultTypes(fts);
      if (scens.length > 0 && !selectedBundle) {
        setSelectedBundle(scens[0].bundle_id);
      }
      if (fts.length > 0 && !fts.includes(genFault)) {
        setGenFault(fts[0]);
      }
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Failed to load scenarios");
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleGenerate = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const res = await api.generateScenario(genFault, genSeed);
      await loadData();
      setSelectedBundle(res.bundle_id);
      setNotice(`Generated simulated bundle ${res.bundle_id} (hash ${res.bundle_hash})`);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Failed to generate scenario");
    } finally {
      setBusy(false);
    }
  };

  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const res = await api.uploadBundle(file);
      await loadData();
      setSelectedBundle(res.bundle_id);
      setNotice(`Uploaded bundle ${res.bundle_id} (hash ${res.bundle_hash})`);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Upload failed");
    } finally {
      setBusy(false);
    }
  };

  const handleStartInvestigation = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedBundle) {
      setError("Please select a scenario bundle.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const inc = await api.createIncident({
        signal_title: signalTitle,
        signal_source: signalSource,
        bundle_id: selectedBundle,
      });
      const inv = await api.startInvestigation({
        incident_id: inc.id,
        replay_mode: replayMode,
      });
      onInvestigationStarted(inv.investigation_id);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Failed to start investigation");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold tracking-tight">Incident Workspace</h1>
        <p className="text-sm text-text-secondary">
          Submit an abnormal signal, generate a seeded logistics fault bundle, or upload a custom bundle.
        </p>
      </div>

      {error && (
        <div className="p-3 bg-red-500/10 border border-red-500/30 rounded-md text-sm text-red-300 flex items-center gap-2">
          <AlertCircle className="w-4 h-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}
      {notice && (
        <div className="p-3 bg-emerald-500/10 border border-emerald-500/30 rounded-md text-sm text-emerald-300">
          {notice}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Submit Signal & Start Investigation */}
        <form
          onSubmit={handleStartInvestigation}
          className="lg:col-span-2 bg-bg-surface border border-border-subtle rounded-lg p-5 space-y-4"
        >
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold uppercase tracking-wider text-text-secondary">
              1. Submit Signal & Launch Investigation
            </h2>
            <SimulatedBadge />
          </div>

          <div>
            <label className="block text-xs font-medium text-text-secondary mb-1">Target Incident Bundle</label>
            <select
              value={selectedBundle}
              onChange={(e) => setSelectedBundle(e.target.value)}
              className="w-full bg-bg-elevated border border-border-strong rounded-md px-3 py-2 text-sm font-mono focus:outline-none focus:border-accent"
            >
              {scenarios.map((s) => (
                <option key={s.bundle_id} value={s.bundle_id}>
                  {s.bundle_id} — {s.name} {s.held_out ? "[HELD-OUT]" : ""}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-text-secondary mb-1">Signal Title</label>
            <input
              type="text"
              value={signalTitle}
              onChange={(e) => setSignalTitle(e.target.value)}
              required
              className="w-full bg-bg-elevated border border-border-strong rounded-md px-3 py-2 text-sm focus:outline-none focus:border-accent"
            />
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-medium text-text-secondary mb-1">Signal Source</label>
              <input
                type="text"
                value={signalSource}
                onChange={(e) => setSignalSource(e.target.value)}
                className="w-full bg-bg-elevated border border-border-strong rounded-md px-3 py-2 text-sm font-mono focus:outline-none focus:border-accent"
              />
            </div>
            <div className="flex items-end pb-2">
              <label className="inline-flex items-center gap-2 text-sm text-text-secondary cursor-pointer">
                <input
                  type="checkbox"
                  checked={replayMode}
                  onChange={(e) => setReplayMode(e.target.checked)}
                  className="rounded border-border-strong bg-bg-elevated text-accent focus:ring-accent"
                />
                Use Replay Mode (recorded LLM trace)
              </label>
            </div>
          </div>

          <button
            type="submit"
            disabled={busy || !selectedBundle}
            className="inline-flex items-center gap-2 px-4 py-2 text-sm font-medium rounded-md bg-accent hover:bg-accent-hover disabled:opacity-50 text-white transition-colors"
          >
            <Play className="w-4 h-4" />
            {busy ? "Starting..." : "Start Autonomous Investigation"}
          </button>
        </form>

        {/* Generate or Upload */}
        <div className="space-y-4">
          <form onSubmit={handleGenerate} className="bg-bg-surface border border-border-subtle rounded-lg p-5 space-y-3">
            <h2 className="text-sm font-semibold uppercase tracking-wider text-text-secondary flex items-center gap-1.5">
              <Sparkles className="w-4 h-4 text-accent" /> 2. Generate Scenario
            </h2>
            <div>
              <label className="block text-xs text-text-secondary mb-1">Fault Class</label>
              <select
                value={genFault}
                onChange={(e) => setGenFault(e.target.value)}
                className="w-full bg-bg-elevated border border-border-strong rounded-md px-3 py-2 text-sm font-mono"
              >
                {faultTypes.map((ft) => (
                  <option key={ft} value={ft}>
                    {ft}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs text-text-secondary mb-1">Deterministic Seed</label>
              <input
                type="number"
                value={genSeed}
                onChange={(e) => setGenSeed(Number(e.target.value))}
                className="w-full bg-bg-elevated border border-border-strong rounded-md px-3 py-2 text-sm font-mono"
              />
            </div>
            <button
              type="submit"
              disabled={busy}
              className="w-full inline-flex items-center justify-center gap-2 px-3 py-2 text-sm font-medium rounded-md bg-bg-elevated hover:bg-bg-hover border border-border-strong transition-colors"
            >
              <PlusCircle className="w-4 h-4" /> Generate Bundle
            </button>
          </form>

          <div className="bg-bg-surface border border-border-subtle rounded-lg p-5 space-y-3">
            <h2 className="text-sm font-semibold uppercase tracking-wider text-text-secondary flex items-center gap-1.5">
              <Upload className="w-4 h-4 text-accent" /> 3. Upload Bundle (.zip)
            </h2>
            <p className="text-xs text-text-muted">Max 10 MB. Validated for schema & path traversal.</p>
            <input
              type="file"
              accept=".zip"
              onChange={handleUpload}
              className="block w-full text-xs text-text-secondary file:mr-3 file:py-1.5 file:px-3 file:rounded file:border-0 file:bg-bg-elevated file:text-text-primary hover:file:bg-bg-hover"
            />
          </div>
        </div>
      </div>
    </div>
  );
}
