import React, { Suspense, lazy, useEffect, useState } from "react";
import {
  Activity,
  BarChart3,
  Bot,
  CheckSquare,
  FileCheck2,
  FileText,
  GitBranch,
  Layers,
  PlusSquare,
  Radio,
  Search,
  ShieldAlert,
  ShieldCheck,
  Terminal,
  Wrench,
} from "lucide-react";
import { api } from "./api/client";
import type { Investigation } from "./types/api";
import { OverviewPage } from "./pages/OverviewPage";
import { WorkspacePage } from "./pages/WorkspacePage";
import { ErrorBanner, LoadingSkeleton } from "./components/ui";

const AgentWorkflowPage = lazy(() =>
  import("./pages/AgentWorkflowPage").then((m) => ({ default: m.AgentWorkflowPage }))
);
const LiveInvestigationPage = lazy(() =>
  import("./pages/LiveInvestigationPage").then((m) => ({ default: m.LiveInvestigationPage }))
);
const HypothesesPage = lazy(() =>
  import("./pages/HypothesesPage").then((m) => ({ default: m.HypothesesPage }))
);
const EvidencePage = lazy(() =>
  import("./pages/EvidencePage").then((m) => ({ default: m.EvidencePage }))
);
const CausalGraphPage = lazy(() =>
  import("./pages/CausalGraphPage").then((m) => ({ default: m.CausalGraphPage }))
);
const ReportPage = lazy(() =>
  import("./pages/ReportPage").then((m) => ({ default: m.ReportPage }))
);
const TracePage = lazy(() =>
  import("./pages/TracePage").then((m) => ({ default: m.TracePage }))
);
const EvaluationPage = lazy(() =>
  import("./pages/EvaluationPage").then((m) => ({ default: m.EvaluationPage }))
);
const RemediationStudioPage = lazy(() =>
  import("./pages/RemediationStudioPage").then((m) => ({ default: m.RemediationStudioPage }))
);
const ImpactRiskPage = lazy(() =>
  import("./pages/ImpactRiskPage").then((m) => ({ default: m.ImpactRiskPage }))
);
const ValidationRollbackPage = lazy(() =>
  import("./pages/ValidationRollbackPage").then((m) => ({ default: m.ValidationRollbackPage }))
);
const ApprovalPackagePage = lazy(() =>
  import("./pages/ApprovalPackagePage").then((m) => ({ default: m.ApprovalPackagePage }))
);
const SubmissionCompliancePage = lazy(() =>
  import("./pages/SubmissionCompliancePage").then((m) => ({ default: m.SubmissionCompliancePage }))
);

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
  | "remediation"
  | "impact"
  | "validation"
  | "approval"
  | "evaluation"
  | "submission";

interface NavItem {
  id: Screen;
  label: string;
  icon: React.ReactNode;
  needsInv?: boolean;
}

const iconProps = { className: "w-4 h-4 shrink-0", strokeWidth: 1.5 };

const NAV_SECTIONS: Array<{ title: string; items: NavItem[] }> = [
  {
    title: "Command",
    items: [
      { id: "overview", label: "Overview", icon: <Activity {...iconProps} /> },
      { id: "workspace", label: "Incident Workspace", icon: <PlusSquare {...iconProps} /> },
      { id: "live", label: "Live Investigation", icon: <Radio {...iconProps} />, needsInv: true },
    ],
  },
  {
    title: "Investigation",
    items: [
      { id: "agents", label: "Agent Workflow", icon: <Bot {...iconProps} />, needsInv: true },
      { id: "hypotheses", label: "Hypothesis Board", icon: <Layers {...iconProps} />, needsInv: true },
      { id: "evidence", label: "Evidence Explorer", icon: <Search {...iconProps} />, needsInv: true },
      { id: "graph", label: "Causal Graph", icon: <GitBranch {...iconProps} />, needsInv: true },
    ],
  },
  {
    title: "Level 02 · Remediation",
    items: [
      { id: "remediation", label: "Remediation Studio", icon: <Wrench {...iconProps} />, needsInv: true },
      { id: "impact", label: "Impact & Risk", icon: <ShieldAlert {...iconProps} />, needsInv: true },
      { id: "validation", label: "Validation & Rollback", icon: <CheckSquare {...iconProps} />, needsInv: true },
      { id: "approval", label: "Approval Package", icon: <FileCheck2 {...iconProps} />, needsInv: true },
    ],
  },
  {
    title: "Reporting",
    items: [
      { id: "report", label: "RCA Report", icon: <FileText {...iconProps} />, needsInv: true },
      { id: "trace", label: "Reasoning Trace", icon: <Terminal {...iconProps} />, needsInv: true },
      { id: "evaluation", label: "Evaluation", icon: <BarChart3 {...iconProps} /> },
      { id: "submission", label: "Submission & Compliance", icon: <ShieldCheck {...iconProps} /> },
    ],
  },
];

function TraceonMark() {
  return (
    <svg width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true" className="shrink-0">
      <rect x="2" y="2" width="20" height="20" rx="5" stroke="rgba(237,237,237,0.18)" fill="#19191B" />
      <circle cx="12" cy="12" r="5" stroke="#2DD4BF" strokeWidth="1.5" />
      <circle cx="12" cy="12" r="1.75" fill="#2DD4BF" />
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
      {/* Left Navigation Sidebar */}
      <aside className="w-full md:w-64 bg-bg-surface border-b md:border-b-0 md:border-r border-border-subtle flex flex-col shrink-0 md:sticky md:top-0 md:h-screen">
        {/* Brand */}
        <div className="px-4 h-16 border-b border-border-subtle flex items-center gap-3">
          <TraceonMark />
          <div className="min-w-0">
            <div className="text-[16px] leading-none font-medium tracking-[-0.01em] text-text-primary">
              TRACEON
            </div>
            <div className="text-xs text-text-muted mt-1 truncate">Incident intelligence</div>
          </div>
        </div>

        {/* Active Investigation Picker */}
        <div className="px-4 py-4 border-b border-border-subtle">
          <label className="block text-xs text-text-muted font-medium mb-2">
            Active investigation
          </label>
          <select
            aria-label="Active Investigation"
            value={activeInvId}
            onChange={(e) => setActiveInvId(e.target.value)}
            className="w-full h-9 bg-bg-elevated border border-border-subtle rounded-lg px-2.5 text-xs font-mono text-text-primary focus:outline-none focus:border-border-strong transition-colors"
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
        <nav className="flex-1 px-3 py-4 overflow-y-auto" aria-label="Primary Navigation">
          {NAV_SECTIONS.map((section, sIdx) => (
            <div key={section.title} className={sIdx > 0 ? "mt-6" : ""}>
              <div className="px-2.5 mb-2 text-xs font-medium text-text-muted">
                {section.title}
              </div>
              <div className="space-y-1">
                {section.items.map((item) => {
                  const disabled = Boolean(item.needsInv && !activeInvId);
                  const active = screen === item.id;
                  return (
                    <button
                      key={item.id}
                      disabled={disabled}
                      onClick={() => setScreen(item.id)}
                      className={`w-full h-9 flex items-center gap-2.5 px-2.5 rounded-lg text-[13px] transition-colors duration-150 text-left ${
                        active
                          ? "bg-bg-elevated text-text-primary font-medium shadow-[inset_0_1px_0_rgba(255,255,255,0.06)]"
                          : disabled
                            ? "text-text-muted/45 cursor-not-allowed"
                            : "text-text-secondary hover:bg-bg-panel hover:text-text-primary"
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
        <div className="px-4 py-4 border-t border-border-subtle text-xs space-y-2">
          <div className="flex items-center justify-between">
            <span className="text-text-muted">Backend</span>
            <span className="inline-flex items-center gap-1.5 font-mono text-text-secondary">
              <span
                className={`w-1.5 h-1.5 rounded-full ${
                  backendConnected === true
                    ? "bg-status-confirmed"
                    : backendConnected === false
                      ? "bg-status-critical"
                      : "bg-text-muted"
                }`}
              />
              {backendConnected === true ? "Connected" : backendConnected === false ? "Offline" : "Checking"}
            </span>
          </div>
          <div className="flex items-center justify-between">
            <span className="text-text-muted">NVIDIA NIM</span>
            <span
              className={`font-mono ${
                llmVerified === "VERIFIED"
                  ? "text-status-confirmed"
                  : llmVerified === "AUTH_FAILED" || llmVerified === "KEY_MISSING"
                    ? "text-status-critical"
                    : "text-text-secondary"
              }`}
            >
              {llmVerified === "VERIFIED"
                ? "Verified"
                : health?.replay_mode_default
                  ? "Replay"
                  : health?.llm_configured
                    ? llmVerified === "AUTH_FAILED"
                      ? "Auth failed"
                      : "Configured"
                    : "Key missing"}
            </span>
          </div>
          <div className="flex items-center justify-between pt-2 border-t border-border-subtle text-[11px] font-mono text-text-muted">
            <span className="truncate pr-2" title={health?.model || ""}>
              {health?.model ? health.model.split("/").pop() : "—"}
            </span>
            <span>L01</span>
          </div>
        </div>
      </aside>

      {/* Main Content */}
      <main className="flex-1 bg-bg-canvas p-6 md:p-8 overflow-y-auto">
        <div key={screen} className="max-w-[1440px] mx-auto animate-page-enter space-y-6">
          {health && !health.llm_configured && !health.replay_mode_default && (
            <ErrorBanner message="NVIDIA NIM API key is missing. Add LLM_API_KEY to the project-root .env file and restart the backend." />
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
          <Suspense fallback={<LoadingSkeleton rows={4} />}>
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
              <ReportPage
                investigationId={activeInvId}
                onJumpEvidence={jumpToEvidence}
                onOpenRemediation={() => setScreen("remediation")}
              />
            )}
            {screen === "trace" && activeInvId && (
              <TracePage investigationId={activeInvId} onJumpEvidence={jumpToEvidence} />
            )}
            {screen === "remediation" && activeInvId && (
              <RemediationStudioPage
                investigationId={activeInvId}
                onJumpEvidence={jumpToEvidence}
                onOpenApproval={() => setScreen("approval")}
              />
            )}
            {screen === "impact" && activeInvId && (
              <ImpactRiskPage investigationId={activeInvId} onJumpEvidence={jumpToEvidence} />
            )}
            {screen === "validation" && activeInvId && (
              <ValidationRollbackPage investigationId={activeInvId} />
            )}
            {screen === "approval" && activeInvId && (
              <ApprovalPackagePage investigationId={activeInvId} onJumpEvidence={jumpToEvidence} />
            )}
            {screen === "evaluation" && <EvaluationPage />}
            {screen === "submission" && (
              <SubmissionCompliancePage investigations={investigations} activeInvestigationId={activeInvId} />
            )}
          </Suspense>
        </div>
      </main>
    </div>
  );
}

export default App;
