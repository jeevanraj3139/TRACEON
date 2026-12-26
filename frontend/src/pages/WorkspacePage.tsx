import React, { useEffect, useState } from "react";
import { Play, PlusCircle, Upload, CheckCircle2 } from "lucide-react";
import { api } from "../api/client";
import type { ScenarioInfo } from "../types/api";
import { SimulatedBadge } from "../components/Badges";
import { ErrorBanner, PageHeader, Panel, PrimaryButton, SecondaryButton, SectionLabel } from "../components/ui";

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
        title="Incident Workspace"
        subtitle="Select a diagnostic bundle, launch a three-agent read-only investigation, or generate a new simulated scenario."
        actions={<SimulatedBadge />}
      />

      {error && <ErrorBanner message={error} />}
      {!replayMode && llmConfigured === false && (
        <ErrorBanner message="NVIDIA NIM API key is missing. Add LLM_API_KEY to the project-root .env file and restart the backend." />
      )}
      {notice && (
        <div className="px-4 py-3 bg-status-confirmed/10 border border-status-confirmed/25 rounded-lg text-xs text-status-confirmed flex items-center gap-2.5">
          <CheckCircle2 className="w-4 h-4 shrink-0" strokeWidth={1.5} />
          <span className="font-mono">{notice}</span>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        {/* Launch Investigation */}
        <Panel className="lg:col-span-2 p-6">
          <form onSubmit={handleStartInvestigation} className="space-y-5">
            <div className="flex items-center justify-between pb-3 border-b border-border-subtle">
              <SectionLabel>Launch investigation</SectionLabel>
              <span className="text-xs font-mono text-text-muted">Read-only sandbox</span>
            </div>

            <div>
              <label className="block text-xs text-text-secondary mb-2">Target incident bundle</label>
              <select
                value={selectedBundle}
                onChange={(e) => {
                  setSelectedBundle(e.target.value);
                  setError(null);
                }}
                className="w-full h-10 bg-bg-elevated border border-border-strong rounded-lg px-3 text-xs font-mono text-text-primary focus:outline-none focus:border-accent transition-colors"
              >
                {scenarios.map((s) => (
                  <option key={s.bundle_id} value={s.bundle_id}>
                    {s.bundle_id} — {s.name} {s.held_out ? "[held-out]" : ""}
                  </option>
                ))}
              </select>
            </div>

            {selectedMeta && (
              <div className="p-4 rounded-lg bg-bg-surface border border-border-subtle text-xs space-y-1.5">
                <div className="flex flex-wrap items-center justify-between gap-2 font-mono">
                  <span className="text-text-primary">{selectedMeta.bundle_id}</span>
                  <span className="text-[11px] text-text-muted">
                    {selectedMeta.held_out ? "Held-out test scenario" : "Benchmark scenario"}
                  </span>
                </div>
                <div className="text-text-secondary leading-relaxed">
                  {selectedMeta.description || selectedMeta.name}
                </div>
              </div>
            )}

            <div>
              <label className="block text-xs text-text-secondary mb-2">Signal title</label>
              <input
                type="text"
                value={signalTitle}
                onChange={(e) => setSignalTitle(e.target.value)}
                required
                className="w-full h-10 bg-bg-elevated border border-border-strong rounded-lg px-3 text-sm text-text-primary focus:outline-none focus:border-accent transition-colors"
              />
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs text-text-secondary mb-2">Signal source</label>
                <input
                  type="text"
                  value={signalSource}
                  onChange={(e) => setSignalSource(e.target.value)}
                  className="w-full h-10 bg-bg-elevated border border-border-strong rounded-lg px-3 text-xs font-mono text-text-primary focus:outline-none focus:border-accent transition-colors"
                />
              </div>
              <div className="flex items-end pb-2.5">
                <label className="inline-flex items-center gap-2 text-xs text-text-secondary cursor-pointer">
                  <input
                    type="checkbox"
                    checked={replayMode}
                    onChange={(e) => setReplayMode(e.target.checked)}
                    className="rounded border-border-strong bg-bg-elevated accent-[#2dd4bf]"
                  />
                  Use replay mode (recorded trace)
                </label>
              </div>
            </div>

            <div className="pt-2">
              <PrimaryButton type="submit" disabled={busy || !selectedBundle}>
                <Play className="w-3.5 h-3.5" strokeWidth={1.5} />
                {busy ? "Starting investigation..." : "Start investigation"}
              </PrimaryButton>
            </div>
          </form>
        </Panel>

        {/* Generate or Upload */}
        <div className="space-y-4">
          <Panel className="p-5">
            <form onSubmit={handleGenerate} className="space-y-4">
              <div className="flex items-center gap-2 pb-2.5 border-b border-border-subtle">
                <PlusCircle className="w-4 h-4 text-text-muted" strokeWidth={1.5} />
                <SectionLabel>Generate scenario</SectionLabel>
              </div>
              <div>
                <label className="block text-xs text-text-secondary mb-1.5">Failure domain</label>
                <select
                  value={genFault}
                  onChange={(e) => setGenFault(e.target.value)}
                  className="w-full h-9 bg-bg-elevated border border-border-strong rounded-lg px-3 text-xs font-mono text-text-primary focus:outline-none focus:border-accent transition-colors"
                >
                  {faultTypes.map((ft) => (
                    <option key={ft} value={ft}>
                      {ft}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-xs text-text-secondary mb-1.5">Deterministic seed</label>
                <input
                  type="number"
                  value={genSeed}
                  onChange={(e) => setGenSeed(Number(e.target.value))}
                  className="w-full h-9 bg-bg-elevated border border-border-strong rounded-lg px-3 text-xs font-mono text-text-primary focus:outline-none focus:border-accent transition-colors"
                />
              </div>
              <SecondaryButton type="submit" disabled={busy} className="w-full">
                Generate bundle
              </SecondaryButton>
            </form>
          </Panel>

          <Panel className="p-5 space-y-3">
            <div className="flex items-center gap-2 pb-2.5 border-b border-border-subtle">
              <Upload className="w-4 h-4 text-text-muted" strokeWidth={1.5} />
              <SectionLabel>Upload bundle (.zip)</SectionLabel>
            </div>
            <p className="text-xs text-text-muted leading-relaxed">
              Max 10 MB. Schema, symlink, and path-traversal validated before extraction.
            </p>
            <input
              type="file"
              accept=".zip"
              onChange={handleUpload}
              className="block w-full text-xs font-mono text-text-secondary file:mr-3 file:py-1.5 file:px-3 file:rounded-lg file:border file:border-border-strong file:bg-bg-elevated file:text-text-primary hover:file:bg-bg-hover"
            />
          </Panel>
        </div>
      </div>
    </div>
  );
}
