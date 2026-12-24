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

interface NavItem {
  id: Screen;
  label: string;
  icon: React.ReactNode;
  needsInv?: boolean;
}

const NAV_SECTIONS: Array<{ title: string; items: NavItem[] }> = [
  {
    title: "COMMAND",
    items: [
      { id: "overview", label: "Overview", icon: <Activity className="w-3.5 h-3.5" /> },
      { id: "workspace", label: "Incident Workspace", icon: <PlusSquare className="w-3.5 h-3.5" /> },
      { id: "live", label: "Live Investigation", icon: <Radio className="w-3.5 h-3.5" />, needsInv: true },
    ],
  },
  {
    title: "INTELLIGENCE",
    items: [
      { id: "agents", label: "Agent Workflow", icon: <Bot className="w-3.5 h-3.5" />, needsInv: true },
      { id: "hypotheses", label: "Hypothesis Board", icon: <Layers className="w-3.5 h-3.5" />, needsInv: true },
      { id: "evidence", label: "Evidence Explorer", icon: <Search className="w-3.5 h-3.5" />, needsInv: true },
      { id: "graph", label: "Causal Graph", icon: <GitBranch className="w-3.5 h-3.5" />, needsInv: true },
    ],
  },
  {
    title: "REPORTING",
    items: [
      { id: "report", label: "RCA Report", icon: <FileText className="w-3.5 h-3.5" />, needsInv: true },
      { id: "trace", label: "Reasoning Trace", icon: <Terminal className="w-3.5 h-3.5" />, needsInv: true },
      { id: "evaluation", label: "Evaluation", icon: <BarChart3 className="w-3.5 h-3.5" /> },
    ],
  },
];

function TraceonMark() {
  return (
    <svg width="26" height="26" viewBox="0 0 28 28" fill="none" aria-hidden="true" className="shrink-0">
      <rect x="1.5" y="1.5" width="25" height="25" rx="3" stroke="#28302A" fill="#151A17" />
      <circle cx="14" cy="14" r="7" stroke="#B7E36B" strokeWidth="1.4" strokeOpacity="0.85" />
      <circle cx="14" cy="14" r="2.2" fill="#B7E36B" />
      <path d="M14 4V8M14 20V24M4 14H8M20 14H24" stroke="#929B93" strokeWidth="1.2" />
    </svg>
  );
}

export function App() {
  const [screen, setScreen] = useState<Screen>("overview");
  const [investigations, setInvestigations] = useState<Investigation[]>([]);
  const [activeInvId, setActiveInvId] = useState<string>("");
  const [highlightedEvidenceId, setHighlightedEvidenceId] = useState<string | null>(null);
  const [backendConnected, setBackendConnected] = useState<boolean | null>(null);
  const [health, setHealth] = useState<{ model: string; llm_configured: boolean; replay_mode_default: boolean } | null>(
    null
  );
  const [llmVerified, setLlmVerified] = useState<"VERIFIED" | "KEY_MISSING" | "AUTH_FAILED" | "ERROR" | "CHECKING" | null>(
    null
  );

  const refreshList = async () => {
    try {
      const [invs, h] = await Promise.all([api.listInvestigations(), api.health()]);
      setInvestigations(invs);
      setHealth(h);
      setBackendConnected(true);
      if (invs.length > 0 && !activeInvId) {
        setActiveInvId(invs[0].id);
      }
      if (h.llm_configured) {
        setLlmVerified((prev) => (prev === "VERIFIED" ? "VERIFIED" : "CHECKING"));
        api
          .healthLlm()
          .then((res) => setLlmVerified(res.status))
          .catch(() => setLlmVerified("ERROR"));
      } else {
        setLlmVerified("KEY_MISSING");
      }
    } catch {
      setBackendConnected(false);
    }
  };

  useEffect(() => {
    refreshList();
  }, [screen]);

  const jumpToEvidence = (evidenceId: string) => {
    setHighlightedEvidenceId(evidenceId);
    setScreen("evidence");
  };

  return (
    <div className="min-h-screen flex flex-col md:flex-row bg-bg-canvas text-text-primary">
      {/* Fixed Left Sidebar */}
      <aside className="w-full md:w-64 bg-bg-surface border-b md:border-b-0 md:border-r border-border-subtle flex flex-col shrink-0 md:sticky md:top-0 md:h-screen">
        {/* Brand Header */}
        <div className="px-4 py-3.5 border-b border-border-subtle flex items-center justify-between gap-2">
          <div className="flex items-center gap-2.5 min-w-0">
            <TraceonMark />
            <div className="min-w-0">
              <div className="text-sm font-semibold tracking-wider text-text-primary">TRACEON</div>
              <div className="text-[10px] font-mono text-text-muted truncate">Autonomous Incident Intelligence</div>
            </div>
          </div>
          <SimulatedBadge />
        </div>

        {/* Active Investigation Selector */}
        <div className="px-3 py-3 border-b border-border-subtle bg-bg-canvas/40">
          <label className="block text-[10px] font-mono uppercase tracking-[0.14em] text-text-muted mb-1.5">
            Active Investigation
          </label>
          <select
            aria-label="Active Investigation"
            value={activeInvId}
            onChange={(e) => setActiveInvId(e.target.value)}
            className="w-full bg-bg-elevated border border-border-strong rounded px-2.5 py-1.5 text-xs font-mono text-text-primary focus:outline-none focus:border-accent"
          >
            {investigations.length === 0 && <option value="">No investigations yet</option>}
            {investigations.map((inv) => (
              <option key={inv.id} value={inv.id}>
                {inv.id} · {inv.verdict || inv.state}
              </option>
            ))}
          </select>
        </div>

        {/* Grouped Navigation */}
        <nav className="flex-1 px-2.5 py-3 space-y-4 overflow-y-auto" aria-label="Primary Navigation">
          {NAV_SECTIONS.map((section) => (
            <div key={section.title} className="space-y-1">
              <div className="px-2.5 text-[10px] font-mono uppercase tracking-[0.16em] text-text-muted">
                {section.title}
              </div>
              <div className="space-y-0.5">
                {section.items.map((item) => {
                  const disabled = Boolean(item.needsInv && !activeInvId);
                  const active = screen === item.id;
                  return (
                    <button
                      key={item.id}
                      disabled={disabled}
                      onClick={() => setScreen(item.id)}
                      className={`w-full flex items-center gap-2.5 px-2.5 py-1.5 rounded text-xs font-medium transition-all duration-150 text-left border-l-2 ${
                        active
                          ? "bg-accent/10 text-accent border-accent"
                          : disabled
                            ? "text-text-muted opacity-35 cursor-not-allowed border-transparent"
                            : "text-text-secondary border-transparent hover:bg-bg-hover hover:text-text-primary"
                      }`}
                    >
                      <span className={active ? "text-accent" : "text-text-muted"}>{item.icon}</span>
                      <span className="truncate">{item.label}</span>
                    </button>
                  );
                })}
              </div>
            </div>
          ))}
        </nav>

        {/* System Status Footer */}
        <div className="px-3.5 py-3 border-t border-border-subtle bg-bg-canvas/50 text-[11px] font-mono space-y-1.5">
          <div className="flex items-center justify-between">
            <span className="text-text-muted">Backend</span>
            <span className="inline-flex items-center gap-1.5">
              <span
                className={`w-1.5 h-1.5 rounded-full ${
                  backendConnected === true
                    ? "bg-emerald-400"
                    : backendConnected === false
                      ? "bg-red-400"
                      : "bg-text-muted"
                }`}
              />
              <span className={backendConnected ? "text-emerald-400" : "text-text-secondary"}>
                {backendConnected === true ? "Connected" : backendConnected === false ? "Offline" : "Checking"}
              </span>
            </span>
          </div>
          <div className="flex items-center justify-between">
            <span className="text-text-muted">NVIDIA NIM</span>
            <span
              className={
                llmVerified === "VERIFIED"
                  ? "text-accent"
                  : health?.replay_mode_default
                    ? "text-amber-400"
                    : health?.llm_configured
                      ? "text-amber-400"
                      : "text-red-400"
              }
            >
              {llmVerified === "VERIFIED"
                ? "Verified"
                : health?.replay_mode_default
                  ? "Replay Mode"
                  : health?.llm_configured
                    ? llmVerified === "AUTH_FAILED"
                      ? "Auth Failed"
                      : "Configured"
                    : "Key Missing"}
            </span>
          </div>
          <div className="flex items-center justify-between text-[10px] text-text-muted pt-1 border-t border-border-subtle/60">
            <span className="truncate max-w-[140px]" title={health?.model || ""}>
              {health?.model ? health.model.split("/").pop() : "—"}
            </span>
            <span>v0.1.0</span>
          </div>
        </div>
      </aside>

      {/* Main Content */}
      <main className="flex-1 bg-bg-canvas bg-tech-grid p-5 md:p-8 overflow-y-auto">
        <div key={screen} className="max-w-7xl mx-auto animate-page-enter space-y-4">
          {health && !health.llm_configured && !health.replay_mode_default && (
            <div className="p-3 bg-red-500/10 border border-red-500/35 rounded text-xs font-mono text-red-300">
              NVIDIA NIM API key is missing. Add LLM_API_KEY to the project-root .env file and restart the backend.
            </div>
          )}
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
              llmConfigured={health?.llm_configured ?? null}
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
