import React, { useEffect, useState } from "react";
import { Play, PlusCircle, Upload, Sparkles, CheckCircle2 } from "lucide-react";
import { api } from "../api/client";
import type { ScenarioInfo } from "../types/api";
import { SimulatedBadge } from "../components/Badges";
import { ErrorBanner, PageHeader, Panel, SectionLabel } from "../components/ui";

interface Props {
  llmConfigured?: boolean | null;
  onInvestigationStarted: (investigationId: string) => void;
}

export function WorkspacePage({ llmConfigured = null, onInvestigationStarted }: Props) {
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

  const selectedMeta = scenarios.find((s) => s.bundle_id === selectedBundle);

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
      <PageHeader
        eyebrow="SIGNAL INTAKE & SCENARIO LAUNCHER"
        title="Incident Workspace"
        subtitle="Select an incident bundle, inspect its metadata, or generate a deterministic logistics fault scenario."
        actions={<SimulatedBadge />}
      />

      {error && <ErrorBanner message={error} />}
      {!replayMode && llmConfigured === false && (
        <ErrorBanner message="LLM_API_KEY is not configured in .env. Add your NVIDIA NIM key and restart the backend to run live investigations, or check Replay Mode if a recording exists." />
      )}
      {notice && (
        <div className="p-3.5 bg-emerald-500/10 border border-emerald-500/35 rounded text-xs font-mono text-emerald-300 flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 shrink-0" />
          <span>{notice}</span>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        {/* Left Column: Launch Investigation */}
        <Panel className="lg:col-span-2 p-5">
          <form onSubmit={handleStartInvestigation} className="space-y-4">
            <div className="flex items-center justify-between pb-3 border-b border-border-subtle">
              <SectionLabel>01 · Launch Autonomous Investigation</SectionLabel>
              <span className="text-[10px] font-mono text-text-muted">READ-ONLY SANDBOX</span>
            </div>

            <div>
              <label className="block text-xs font-mono text-text-secondary mb-1.5">Target Incident Bundle</label>
              <select
                value={selectedBundle}
                onChange={(e) => {
                  setSelectedBundle(e.target.value);
                  setError(null);
                }}
                className="w-full bg-bg-elevated border border-border-strong rounded px-3 py-2 text-xs font-mono text-text-primary focus:outline-none focus:border-accent"
              >
                {scenarios.map((s) => (
                  <option key={s.bundle_id} value={s.bundle_id}>
                    {s.bundle_id} — {s.name} {s.held_out ? "[HELD-OUT]" : ""}
                  </option>
                ))}
              </select>
            </div>

            {selectedMeta && (
              <div className="p-3 rounded bg-bg-elevated border border-border-subtle text-xs space-y-1">
                <div className="flex flex-wrap items-center justify-between gap-2 font-mono">
                  <span className="text-accent">{selectedMeta.bundle_id}</span>
                  <span className="text-[10px] uppercase text-text-muted">
                    {selectedMeta.held_out ? "HELD-OUT TEST SCENARIO" : "BENCHMARK SCENARIO"}
                  </span>
                </div>
                <div className="text-text-secondary">{selectedMeta.description || selectedMeta.name}</div>
              </div>
            )}

            <div>
              <label className="block text-xs font-mono text-text-secondary mb-1.5">Signal Title</label>
              <input
                type="text"
                value={signalTitle}
                onChange={(e) => setSignalTitle(e.target.value)}
                required
                className="w-full bg-bg-elevated border border-border-strong rounded px-3 py-2 text-sm text-text-primary focus:outline-none focus:border-accent"
              />
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-mono text-text-secondary mb-1.5">Signal Source</label>
                <input
                  type="text"
                  value={signalSource}
                  onChange={(e) => setSignalSource(e.target.value)}
                  className="w-full bg-bg-elevated border border-border-strong rounded px-3 py-2 text-xs font-mono text-text-primary focus:outline-none focus:border-accent"
                />
              </div>
              <div className="flex items-end pb-2">
                <label className="inline-flex items-center gap-2 text-xs font-mono text-text-secondary cursor-pointer">
                  <input
                    type="checkbox"
                    checked={replayMode}
                    onChange={(e) => setReplayMode(e.target.checked)}
                    className="rounded border-border-strong bg-bg-elevated accent-[#B7E36B]"
                  />
                  Use Replay Mode (recorded trace)
                </label>
              </div>
            </div>

            <div className="pt-2">
              <button
                type="submit"
                disabled={busy || !selectedBundle}
                className="inline-flex items-center gap-2 px-4 py-2.5 text-xs font-mono font-semibold uppercase tracking-wider rounded bg-accent hover:bg-accent-hover disabled:opacity-50 text-accent-ink transition-colors"
              >
                <Play className="w-3.5 h-3.5" />
                {busy ? "Starting Flow..." : "Start Investigation"}
              </button>
            </div>
          </form>
        </Panel>

        {/* Right Column: Generate or Upload */}
        <div className="space-y-4">
          <Panel className="p-5">
            <form onSubmit={handleGenerate} className="space-y-3">
              <div className="flex items-center gap-1.5 pb-2 border-b border-border-subtle">
                <Sparkles className="w-3.5 h-3.5 text-accent" />
                <SectionLabel>02 · Generate Scenario</SectionLabel>
              </div>
              <div>
                <label className="block text-[11px] font-mono text-text-secondary mb-1">Failure Domain</label>
                <select
                  value={genFault}
                  onChange={(e) => setGenFault(e.target.value)}
                  className="w-full bg-bg-elevated border border-border-strong rounded px-3 py-1.5 text-xs font-mono text-text-primary focus:outline-none focus:border-accent"
                >
                  {faultTypes.map((ft) => (
                    <option key={ft} value={ft}>
                      {ft}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-[11px] font-mono text-text-secondary mb-1">Deterministic Seed</label>
                <input
                  type="number"
                  value={genSeed}
                  onChange={(e) => setGenSeed(Number(e.target.value))}
                  className="w-full bg-bg-elevated border border-border-strong rounded px-3 py-1.5 text-xs font-mono text-text-primary focus:outline-none focus:border-accent"
                />
              </div>
              <button
                type="submit"
                disabled={busy}
                className="w-full inline-flex items-center justify-center gap-2 px-3 py-2 text-xs font-mono font-medium rounded bg-bg-elevated hover:bg-bg-hover border border-border-strong text-text-primary transition-colors"
              >
                <PlusCircle className="w-3.5 h-3.5 text-accent" /> Generate Bundle
              </button>
            </form>
          </Panel>

          <Panel className="p-5 space-y-3">
            <div className="flex items-center gap-1.5 pb-2 border-b border-border-subtle">
              <Upload className="w-3.5 h-3.5 text-accent" />
              <SectionLabel>03 · Upload Bundle (.zip)</SectionLabel>
            </div>
            <p className="text-[11px] font-mono text-text-muted">Max 10 MB · Schema & path-traversal validated.</p>
            <input
              type="file"
              accept=".zip"
              onChange={handleUpload}
              className="block w-full text-xs font-mono text-text-secondary file:mr-3 file:py-1.5 file:px-3 file:rounded file:border file:border-border-strong file:bg-bg-elevated file:text-text-primary hover:file:bg-bg-hover"
            />
          </Panel>
        </div>
      </div>
    </div>
  );
}
