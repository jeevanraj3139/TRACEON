export type InvestigationState =
  | "INTAKE"
  | "TRIAGE"
  | "HYPOTHESIZE"
  | "PLAN"
  | "ACT"
  | "EVALUATE"
  | "CHALLENGE"
  | "VERIFY"
  | "REPORT"
  | "AWAITING_HUMAN_REVIEW"
  | "FAILED";

export type TriageClassification = "REAL_INCIDENT" | "FALSE_ALARM" | "UNCERTAIN";
export type Severity = "SEV1" | "SEV2" | "SEV3" | "SEV4" | "NONE";
export type Verdict = "CONFIRMED" | "PROBABLE" | "UNCONFIRMED" | "FALSE_ALARM";
export type HypothesisStatus =
  | "PROPOSED"
  | "TESTING"
  | "SUPPORTED"
  | "REJECTED"
  | "REOPENED"
  | "CONFIRMED"
  | "UNRESOLVED";
export type HumanReviewDecision = "ACCEPT" | "REJECT" | "REQUEST_MORE_INVESTIGATION";

export interface BudgetConfig {
  max_tool_calls: number;
  max_llm_calls: number;
  max_tokens: number;
  max_seconds: number;
}

export interface BudgetUsage {
  tool_calls: number;
  llm_calls: number;
  tokens: number;
  elapsed_seconds: number;
  exhausted: boolean;
  exhausted_reason?: string | null;
}

export interface ScenarioInfo {
  bundle_id: string;
  name: string;
  description: string;
  fault_type: string;
  seed: number;
  simulated: boolean;
  held_out: boolean;
  bundle_hash: string;
  created_at?: string | null;
}

export interface Incident {
  id: string;
  signal_title: string;
  signal_source: string;
  signal_payload: Record<string, unknown>;
  bundle_id: string;
  bundle_hash: string;
  status: string;
  created_at: string;
}

export interface Investigation {
  id: string;
  incident_id: string;
  bundle_id: string;
  bundle_hash: string;
  state: InvestigationState;
  classification?: TriageClassification | null;
  severity?: Severity | null;
  failure_domain?: string | null;
  first_affected_component?: string | null;
  verdict?: Verdict | null;
  budget_config: BudgetConfig;
  budget_usage: BudgetUsage;
  model_name: string;
  prompt_version: string;
  config_hash: string;
  replay_mode: boolean;
  recording_id?: string | null;
  error_message?: string | null;
  created_at: string;
  updated_at: string;
}

export interface TrustFlag {
  flag_type: string;
  severity: string;
  detail: string;
}

export interface Evidence {
  id: string;
  investigation_id: string;
  source_type: string;
  source_reference: string;
  event_timestamp?: string | null;
  retrieved_at: string;
  tool_call_id: string;
  redacted_content: string;
  content_hash: string;
  simulated: boolean;
  trust_flags: TrustFlag[];
  metadata: Record<string, unknown>;
}

export interface Hypothesis {
  id: string;
  investigation_id: string;
  statement: string;
  failure_class: string;
  component: string;
  confirming_predictions: string[];
  refuting_predictions: string[];
  supporting_evidence_ids: string[];
  contradicting_evidence_ids: string[];
  neutral_evidence_ids: string[];
  evidence_links: Array<{ evidence_id: string; stance: string; rationale: string }>;
  status: HypothesisStatus;
  score: number;
  status_history: Array<{ from_status?: string | null; to_status: string; reason: string; timestamp: string }>;
  challenge_run: boolean;
  challenge_survived?: boolean | null;
}

export interface ToolCall {
  id: string;
  investigation_id: string;
  sequence: number;
  tool_name: string;
  arguments: Record<string, unknown>;
  reason: string;
  hypothesis_id?: string | null;
  result_summary: string;
  evidence_ids: string[];
  duration_ms: number;
  status: string;
  created_at: string;
}

export interface TraceEvent {
  id: string;
  investigation_id: string;
  sequence: number;
  event_type: string;
  state: InvestigationState;
  message: string;
  payload: Record<string, unknown>;
  timestamp: string;
}

export interface AgentExecution {
  id: string;
  investigation_id: string;
  agent_name: "OBSERVE & DETECT" | "INVESTIGATE" | "DIAGNOSE";
  cycle: number;
  status: "IDLE" | "RUNNING" | "COMPLETED" | "FAILED" | "WAITING_FOR_INPUT";
  current_task: string;
  tools_called: string[];
  evidence_discovered: string[];
  output_summary: string;
  output_json: Record<string, unknown>;
  error_message?: string | null;
  started_at?: string | null;
  completed_at?: string | null;
}

export interface GraphNode {
  id: string;
  label: string;
  layer: number;
  component_type: string;
  status: "ROOT_CAUSE" | "FIRST_AFFECTED" | "AFFECTED" | "HEALTHY";
  evidence_ids: string[];
}

export interface GraphEdge {
  id: string;
  source: string;
  target: string;
  relationship: string;
  is_causal_path: boolean;
  evidence_ids: string[];
  mechanism: string;
}

export interface InvestigationGraph {
  investigation_id: string;
  nodes: GraphNode[];
  edges: GraphEdge[];
}

export interface Claim {
  id: string;
  statement: string;
  evidence_ids: string[];
  verified: boolean;
  verification_status: string;
  verification_notes: string[];
}

export interface CausalLink {
  source_component: string;
  target_component: string;
  mechanism: string;
  source_timestamp?: string | null;
  target_timestamp?: string | null;
  dependency_path: string[];
  evidence_ids: string[];
  verified: boolean;
  verification_note: string;
}

export interface DiagnosticReport {
  investigation_id: string;
  incident_id: string;
  classification: TriageClassification;
  severity: Severity;
  severity_rules_fired: Array<{ rule_id: string; description: string; matched: boolean; detail: string }>;
  first_affected_component: string;
  verdict: Verdict;
  root_causes: Claim[];
  symptom_vs_actual_cause: string;
  causal_chain: CausalLink[];
  timeline: Array<{ timestamp: string; component: string; event: string; evidence_id: string }>;
  blast_radius: string[];
  supporting_evidence: string[];
  contradicting_evidence: string[];
  rejected_hypotheses: Array<{
    hypothesis_id: string;
    statement: string;
    failure_class: string;
    reason: string;
    contradicting_evidence_ids: string[];
  }>;
  unresolved_hypotheses: string[];
  missing_evidence: Array<{ description: string; how_to_obtain: string }>;
  confidence: {
    note: string;
    level: string;
    score: number;
    independent_sources_count: number;
    direct_mechanism_found: boolean;
    contradictions_count: number;
    alternatives_ruled_out: number;
    refutation_checks_survived: number;
    missing_data_penalties: number;
    factors: string[];
  };
  suggested_next_checks: string[];
  simulated: boolean;
  generated_at: string;
}

export interface HumanReview {
  id: string;
  investigation_id: string;
  decision: HumanReviewDecision;
  reviewer: string;
  note: string;
  created_at: string;
}

export interface OverviewData {
  incident_count: number;
  investigation_count: number;
  by_severity: Record<string, number>;
  by_verdict: Record<string, number>;
  total_tokens: number;
  avg_duration_seconds: number;
  recent_investigations: Investigation[];
}

export interface EvaluationRunSummary {
  runner_type: string;
  total_runs: number;
  root_cause_accuracy: number;
  held_out_accuracy: number;
  false_positive_rate: number;
  evidence_coverage_ratio: number;
  valid_citation_ratio: number;
  abstention_accuracy: number;
  avg_latency_seconds: number;
  avg_tool_calls: number;
  avg_tokens: number;
  consistency_rate: number;
}

export interface ScenarioEvalResult {
  bundle_id: string;
  fault_type: string;
  held_out: boolean;
  runner_type: string;
  run_index: number;
  predicted_verdict: string;
  expected_verdict: string;
  predicted_root_cause: string;
  expected_root_cause: string;
  root_cause_correct: boolean;
  false_positive: boolean;
  required_evidence_found_ratio: number;
  valid_citation_ratio: number;
  abstained_correctly?: boolean | null;
  tool_calls: number;
  tokens: number;
  latency_seconds: number;
}

export interface EvaluationReport {
  id: string;
  created_at: string;
  repeats: number;
  summaries: EvaluationRunSummary[];
  results: ScenarioEvalResult[];
  notes: string;
}
