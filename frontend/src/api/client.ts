import type {
  AgentExecution,
  ApprovalDecision,
  ApprovalDecisionRecord,
  ApprovalPackage,
  BudgetConfig,
  DiagnosticReport,
  EvaluationReport,
  Evidence,
  HumanReview,
  HumanReviewDecision,
  Hypothesis,
  Incident,
  Investigation,
  InvestigationGraph,
  OverviewData,
  RemediationRecommendation,
  ScenarioInfo,
  ToolCall,
  TraceEvent,
} from "../types/api";

const BASE = "/api";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...(init?.headers || {}) },
    ...init,
  });
  if (!res.ok) {
    let msg = `HTTP ${res.status}`;
    try {
      const err = await res.json();
      msg = err.detail || msg;
    } catch {
      // ignore
    }
    throw new Error(msg);
  }
  return res.json() as Promise<T>;
}

export const api = {
  health: () => request<{ status: string; model: string; llm_configured: boolean; replay_mode_default: boolean }>("/health"),
  healthLlm: () =>
    request<{
      status: "VERIFIED" | "KEY_MISSING" | "AUTH_FAILED" | "ERROR";
      model: string;
      key_configured: boolean;
      auth_ok: boolean;
      request_ok: boolean;
      replay_mode_default: boolean;
      detail: string;
    }>("/health/llm"),
  overview: () => request<OverviewData>("/overview"),
  listScenarios: () => request<ScenarioInfo[]>("/scenarios"),
  listFaultTypes: () => request<string[]>("/scenarios/fault-types"),
  generateScenario: (fault_type: string, seed: number) =>
    request<{ bundle_id: string; bundle_hash: string }>("/scenarios/generate", {
      method: "POST",
      body: JSON.stringify({ fault_type, seed }),
    }),
  uploadBundle: async (file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    const res = await fetch(`${BASE}/scenarios/upload`, { method: "POST", body: fd });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || `Upload failed (${res.status})`);
    }
    return res.json() as Promise<{ bundle_id: string; bundle_hash: string }>;
  },
  listIncidents: () => request<Incident[]>("/incidents"),
  createIncident: (payload: { signal_title: string; signal_source: string; bundle_id: string; signal_payload?: Record<string, unknown> }) =>
    request<Incident>("/incidents", { method: "POST", body: JSON.stringify(payload) }),
  listInvestigations: () => request<Investigation[]>("/investigations"),
  startInvestigation: (payload: { incident_id: string; budget_config?: BudgetConfig; replay_mode?: boolean }) =>
    request<{ investigation_id: string; status: string }>("/investigations", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  getInvestigation: (id: string) => request<Investigation>(`/investigations/${id}`),
  getEvidence: (id: string) => request<Evidence[]>(`/investigations/${id}/evidence`),
  getHypotheses: (id: string) => request<Hypothesis[]>(`/investigations/${id}/hypotheses`),
  getTrace: (id: string) => request<{ tool_calls: ToolCall[]; events: TraceEvent[] }>(`/investigations/${id}/trace`),
  getAgents: (id: string) => request<AgentExecution[]>(`/investigations/${id}/agents`),
  getGraph: (id: string) => request<InvestigationGraph>(`/investigations/${id}/graph`),
  getReport: (id: string) => request<DiagnosticReport>(`/investigations/${id}/report`),
  getReportMarkdown: async (id: string) => {
    const res = await fetch(`${BASE}/investigations/${id}/report/markdown`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    return res.text();
  },
  submitReview: (id: string, payload: { decision: HumanReviewDecision; reviewer: string; note: string }) =>
    request<HumanReview>(`/investigations/${id}/review`, { method: "POST", body: JSON.stringify(payload) }),
  listReviews: (id: string) => request<HumanReview[]>(`/investigations/${id}/reviews`),
  generateLevel2: (id: string, reviewer_feedback = "") =>
    request<ApprovalPackage>(`/investigations/${id}/level2/generate`, {
      method: "POST",
      body: JSON.stringify({ reviewer_feedback }),
    }),
  getRecommendations: (id: string) => request<RemediationRecommendation[]>(`/investigations/${id}/recommendations`),
  getApprovalPackage: (id: string) => request<ApprovalPackage>(`/investigations/${id}/approval-package`),
  listApprovalPackages: (id: string) => request<ApprovalPackage[]>(`/investigations/${id}/approval-packages`),
  getApprovalPackageMarkdown: async (id: string) => {
    const res = await fetch(`${BASE}/investigations/${id}/approval-package/markdown`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    return res.text();
  },
  submitApprovalDecision: (
    id: string,
    payload: { decision: ApprovalDecision; reviewer: string; comment: string }
  ) =>
    request<ApprovalDecisionRecord>(`/investigations/${id}/approval`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  listEvaluationResults: () => request<EvaluationReport[]>("/evaluation/results"),
  listSubmissionDocs: () =>
    request<Array<{ id: string; filename: string; path: string; media_type: string; available: boolean; size_bytes: number }>>(
      "/submission/docs"
    ),
  getUsageSummary: () =>
    request<{
      provider: string;
      configured_model: string;
      models_used: string[];
      replay_mode_default: boolean;
      llm_configured: boolean;
      temperature: number;
      context_window: number;
      max_output_tokens: number;
      budgets: Record<string, number>;
      runtime_versions: Record<string, string>;
      prompt_hashes_sha256_16: Record<string, string>;
      aggregate_usage: {
        total_investigations: number;
        live_investigations: number;
        replay_investigations: number;
        total_tokens: number;
        stage_tokens: Record<string, number>;
        total_llm_calls: number;
        total_tool_calls: number;
        total_retries: number;
        total_elapsed_seconds: number;
      };
      token_breakdown_note: string;
      external_services: string[];
      secrets_included: boolean;
    }>("/submission/usage-summary"),
  runEvaluation: (repeats: number, replay_mode: boolean) =>
    request<EvaluationReport>("/evaluation/run", {
      method: "POST",
      body: JSON.stringify({ repeats, replay_mode }),
    }),
};
