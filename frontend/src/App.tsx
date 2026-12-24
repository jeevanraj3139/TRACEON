import React, { useEffect, useState } from "react";
import {
  Activity,
  BarChart3,
  Bot,
  FileText,
  GitBranch,
  Layers,
  PlusSquare,
  Radio,
  Search,
  Terminal,
  Shield,
} from "lucide-react";
import { api } from "./api/client";
import type { Investigation } from "./types/api";
import { OverviewPage } from "./pages/OverviewPage";
import { WorkspacePage } from "./pages/WorkspacePage";
import { AgentWorkflowPage } from "./pages/AgentWorkflowPage";
import { LiveInvestigationPage } from "./pages/LiveInvestigationPage";
import { HypothesesPage } from "./pages/HypothesesPage";
import { EvidencePage } from "./pages/EvidencePage";
import { CausalGraphPage } from "./pages/CausalGraphPage";
import { ReportPage } from "./pages/ReportPage";
import { TracePage } from "./pages/TracePage";
import { EvaluationPage } from "./pages/EvaluationPage";
import { SimulatedBadge } from "./components/Badges";

type Screen =
  | "overview"
  | "workspace"
  | "agents"
  | "live"
  | "hypotheses"
  | "evidence"
  | "graph"
  | "report"
  | "trace"
  | "evaluation";

export function App() {
  const [screen, setScreen] = useState<Screen>("overview");
  const [investigations, setInvestigations] = useState<Investigation[]>([]);
  const [activeInvId, setActiveInvId] = useState<string>("");
  const [highlightedEvidenceId, setHighlightedEvidenceId] = useState<string | null>(null);
  const [health, setHealth] = useState<{ model: string; llm_configured: boolean; replay_mode_default: boolean } | null>(
    null
  );

  const refreshList = async () => {
    try {
      const [invs, h] = await Promise.all([api.listInvestigations(), api.health()]);
      setInvestigations(invs);
      setHealth(h);
      if (invs.length > 0 && !activeInvId) {
        setActiveInvId(invs[0].id);
      }
    } catch {
      // backend may be starting
    }
  };

  useEffect(() => {
    refreshList();
  }, []);

  const jumpToEvidence = (evidenceId: string) => {
    setHighlightedEvidenceId(evidenceId);
    setScreen("evidence");
  };

  const navItems: Array<{ id: Screen; label: string; icon: React.ReactNode; needsInv?: boolean }> = [
    { id: "overview", label: "Overview", icon: <Activity className="w-4 h-4" /> },
    { id: "workspace", label: "Incident Workspace", icon: <PlusSquare className="w-4 h-4" /> },
    { id: "agents", label: "Agent Workflow", icon: <Bot className="w-4 h-4" />, needsInv: true },
    { id: "live", label: "Live Investigation", icon: <Radio className="w-4 h-4" />, needsInv: true },
    { id: "hypotheses", label: "Hypothesis Board", icon: <Layers className="w-4 h-4" />, needsInv: true },
    { id: "evidence", label: "Evidence Explorer", icon: <Search className="w-4 h-4" />, needsInv: true },
    { id: "graph", label: "Causal Graph", icon: <GitBranch className="w-4 h-4" />, needsInv: true },
    { id: "report", label: "RCA Report", icon: <FileText className="w-4 h-4" />, needsInv: true },
    { id: "trace", label: "Reasoning Trace", icon: <Terminal className="w-4 h-4" />, needsInv: true },
    { id: "evaluation", label: "Evaluation", icon: <BarChart3 className="w-4 h-4" /> },
  ];

  return (
    <div className="min-h-screen flex flex-col md:flex-row bg-bg-canvas text-text-primary">
      {/* Sidebar */}
      <aside className="w-full md:w-64 bg-bg-surface border-b md:border-b-0 md:border-r border-border-subtle flex flex-col shrink-0">
        <div className="p-4 border-b border-border-subtle flex items-center justify-between">
          <div className="flex items-center gap-2">
            <div className="w-7 h-7 rounded bg-accent/20 border border-accent/40 flex items-center justify-center text-accent">
              <Shield className="w-4 h-4" />
            </div>
            <div>
              <div className="text-sm font-semibold tracking-tight">TRACEON</div>
              <div className="text-[10px] font-mono text-text-muted uppercase">Level 01 Intelligence</div>
            </div>
          </div>
          <SimulatedBadge />
        </div>

        {/* Active Investigation Selector */}
        <div className="p-3 border-b border-border-subtle">
          <label className="block text-[10px] font-mono uppercase text-text-muted mb-1">Active Investigation</label>
          <select
            aria-label="Active Investigation"
            value={activeInvId}
            onChange={(e) => setActiveInvId(e.target.value)}
            className="w-full bg-bg-elevated border border-border-strong rounded px-2.5 py-1.5 text-xs font-mono"
          >
            {investigations.length === 0 && <option value="">None yet</option>}
            {investigations.map((inv) => (
              <option key={inv.id} value={inv.id}>
                {inv.id} ({inv.verdict || inv.state})
              </option>
            ))}
          </select>
        </div>

        <nav className="flex-1 p-2 space-y-0.5 overflow-y-auto" aria-label="Primary Navigation">
          {navItems.map((item) => {
            const disabled = Boolean(item.needsInv && !activeInvId);
            const active = screen === item.id;
            return (
              <button
                key={item.id}
                disabled={disabled}
                onClick={() => setScreen(item.id)}
                className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-md text-xs font-medium transition-colors text-left ${
                  active
                    ? "bg-accent/15 text-accent border border-accent/30"
                    : disabled
                      ? "text-text-muted opacity-40 cursor-not-allowed"
                      : "text-text-secondary hover:bg-bg-hover hover:text-text-primary"
                }`}
              >
                {item.icon}
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>

        <div className="p-3 border-t border-border-subtle text-[11px] font-mono text-text-muted space-y-1">
          <div>Model: {health?.model || "connecting..."}</div>
          <div>
            LLM:{" "}
            {health?.llm_configured ? (
              <span className="text-emerald-400">API KEY SET</span>
            ) : (
              <span className="text-amber-400">NO KEY (REPLAY ONLY)</span>
            )}
          </div>
        </div>
      </aside>

      {/* Main Content */}
      <main className="flex-1 p-5 md:p-7 overflow-y-auto">
        <div className="max-w-7xl mx-auto">
          {screen === "overview" && (
            <OverviewPage
              onSelectInvestigation={(id) => {
                setActiveInvId(id);
                setScreen("report");
              }}
              onNavigateWorkspace={() => setScreen("workspace")}
            />
          )}
          {screen === "workspace" && (
            <WorkspacePage
              onInvestigationStarted={(id) => {
                setActiveInvId(id);
                refreshList();
                setScreen("agents");
              }}
            />
          )}
          {screen === "agents" && activeInvId && (
            <AgentWorkflowPage investigationId={activeInvId} onJumpEvidence={jumpToEvidence} />
          )}
          {screen === "live" && activeInvId && <LiveInvestigationPage investigationId={activeInvId} />}
          {screen === "hypotheses" && activeInvId && (
            <HypothesesPage investigationId={activeInvId} onJumpEvidence={jumpToEvidence} />
          )}
          {screen === "evidence" && activeInvId && (
            <EvidencePage investigationId={activeInvId} highlightedEvidenceId={highlightedEvidenceId} />
          )}
          {screen === "graph" && activeInvId && (
            <CausalGraphPage investigationId={activeInvId} onJumpEvidence={jumpToEvidence} />
          )}
          {screen === "report" && activeInvId && (
            <ReportPage investigationId={activeInvId} onJumpEvidence={jumpToEvidence} />
          )}
          {screen === "trace" && activeInvId && (
            <TracePage investigationId={activeInvId} onJumpEvidence={jumpToEvidence} />
          )}
          {screen === "evaluation" && <EvaluationPage />}
        </div>
      </main>
    </div>
  );
}

export default App;
