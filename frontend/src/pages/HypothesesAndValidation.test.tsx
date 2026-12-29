import { describe, expect, it, vi, beforeEach } from "vitest";
import { render, screen, waitFor, fireEvent } from "@testing-library/react";
import React from "react";
import { HypothesesPage } from "./HypothesesPage";
import { ValidationRollbackPage } from "./ValidationRollbackPage";
import { api } from "../api/client";

vi.mock("../api/client", () => ({
  api: {
    getHypotheses: vi.fn(),
    getRecommendations: vi.fn(),
  },
}));

describe("HypothesesPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders competing hypotheses, extracts EV IDs, and handles click-to-jump", async () => {
    const onJump = vi.fn();
    vi.mocked(api.getHypotheses).mockResolvedValue([
      {
        id: "HYP-1",
        investigation_id: "INV-TEST-1",
        statement: "SAFE_DIVIDE removed in commit c7d8e9f",
        failure_class: "sql_transform",
        component: "sql_transform",
        confirming_predictions: [],
        refuting_predictions: [],
        supporting_evidence_ids: ["EV-INV-TEST-1-7: git diff shows removal"],
        contradicting_evidence_ids: [],
        neutral_evidence_ids: [],
        evidence_links: [],
        status: "SUPPORTED",
        score: 0.92,
        status_history: [{ from_status: null, to_status: "SUPPORTED", reason: "Direct diff match", timestamp: "" }],
        challenge_run: true,
        challenge_survived: true,
      },
      {
        id: "HYP-2",
        investigation_id: "INV-TEST-1",
        statement: "API timeout caused failure",
        failure_class: "api_dependency",
        component: "tracking_api",
        confirming_predictions: [],
        refuting_predictions: [],
        supporting_evidence_ids: [],
        contradicting_evidence_ids: ["EV-INV-TEST-1-8"],
        neutral_evidence_ids: [],
        evidence_links: [],
        status: "REJECTED",
        score: Number.NaN as unknown as number,
        status_history: [],
        challenge_run: false,
      },
    ]);

    render(<HypothesesPage investigationId="INV-TEST-1" onJumpEvidence={onJump} />);
    await waitFor(() => expect(screen.getByText("SAFE_DIVIDE removed in commit c7d8e9f")).toBeInTheDocument());
    expect(screen.getByText("92%")).toBeInTheDocument();
    expect(screen.getByText("—")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "EV-INV-TEST-1-7" }));
    expect(onJump).toHaveBeenCalledWith("EV-INV-TEST-1-7");
  });

  it("shows empty state when no hypotheses exist", async () => {
    vi.mocked(api.getHypotheses).mockResolvedValue([]);
    render(<HypothesesPage investigationId="INV-EMPTY" onJumpEvidence={() => {}} />);
    await waitFor(() => expect(screen.getByText("No hypotheses generated yet")).toBeInTheDocument());
  });

  it("shows error banner and retries on API failure", async () => {
    vi.mocked(api.getHypotheses)
      .mockRejectedValueOnce(new Error("Network down"))
      .mockResolvedValueOnce([]);
    render(<HypothesesPage investigationId="INV-ERR" onJumpEvidence={() => {}} />);
    await waitFor(() => expect(screen.getByText("Network down")).toBeInTheDocument());
    fireEvent.click(screen.getByRole("button", { name: /Retry/i }));
    await waitFor(() => expect(screen.getByText("No hypotheses generated yet")).toBeInTheDocument());
  });
});

describe("ValidationRollbackPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders full validation and rollback fields including legacy string values", async () => {
    vi.mocked(api.getRecommendations).mockResolvedValue([
      {
        recommendation_id: "REC-INV-1-V1",
        incident_id: "INC-1",
        investigation_id: "INV-1",
        diagnosis_id: "RCA-1",
        version: 1,
        title: "Restore SAFE_DIVIDE",
        summary: "Guard against zero weight_kg",
        root_cause_addressed: "Division by zero",
        evidence_refs: ["EV-1"],
        recommendation_type: "sql_transform_correction",
        affected_components: ["sql_transform"],
        proposed_changes: [],
        prerequisites: [],
        recommended_steps: [],
        alternatives: [],
        selection_rationale: "",
        validation_plan: {
          status: "PROPOSED_NOT_EXECUTED",
          executed: false,
          pre_change_checks: ["Backup SQL file"],
          steps: [
            {
              step_id: "VAL-1",
              description: "Run dry-run query",
              purpose: "Verify zero-division safety",
              expected_outcome: "0 errors",
              component: "sql_transform",
              evidence_or_rationale: "EV-1",
            },
          ],
          metrics_to_monitor: ["warehouse_freshness_lag_minutes"],
          data_quality_checks: [],
          compatibility_checks: [],
          downstream_verification: [],
          success_criteria: ["SLA met"],
          failure_criteria: ["Zero division recurs"],
        },
        rollback_plan: {
          status: "PROPOSED_NOT_EXECUTED",
          executed: false,
          reversible: "YES",
          previous_known_good_state: "commit a1b2c3d",
          triggers: ["Error spike"],
          prerequisites: ["Git access"],
          steps: ["Revert sql/transforms.sql"],
          data_recovery_considerations: "No backfill required" as unknown as string[],
          dependency_considerations: "Notify BI owners" as unknown as string[],
          post_rollback_validation: ["Confirm run succeeds"],
          rollback_risks: ["Temporary SLA lag"],
          unsafe_conditions: [],
          missing_information: [],
        },
        assumptions: [],
        missing_information: [],
        confidence: 0.75,
        limitations: [],
        execution_allowed: false,
        verification_status: "VERIFIED_REFERENCES",
        verification_checks: [],
        semantic_notes: [],
        created_at: "",
      } as unknown as import("../types/api").RemediationRecommendation,
    ]);

    render(<ValidationRollbackPage investigationId="INV-1" />);
    await waitFor(() => expect(screen.getByText("VALIDATION PROPOSED — NOT EXECUTED")).toBeInTheDocument());
    expect(screen.getByText("ROLLBACK PLAN — NOT EXECUTED")).toBeInTheDocument();
    expect(screen.getByText("Purpose: Verify zero-division safety")).toBeInTheDocument();
    expect(screen.getByText("Git access")).toBeInTheDocument();
    expect(screen.getByText("No backfill required")).toBeInTheDocument();
    expect(screen.getByText("Notify BI owners")).toBeInTheDocument();
    expect(screen.getByText("Confirm run succeeds")).toBeInTheDocument();
  });

  it("renders non-actionable banner for false alarm and error+retry on failure", async () => {
    vi.mocked(api.getRecommendations)
      .mockRejectedValueOnce(new Error("API 500"))
      .mockResolvedValueOnce([
        {
          recommendation_id: "REC-FA",
          incident_id: "INC-FA",
          investigation_id: "INV-FA",
          diagnosis_id: "RCA-FA",
          version: 1,
          title: "No action required",
          summary: "Confirmed benign false alarm.",
          root_cause_addressed: "None",
          evidence_refs: [],
          recommendation_type: "no_action",
          affected_components: [],
          prerequisites: [],
          recommended_steps: [],
          alternatives: [],
          selection_rationale: "",
          validation_plan: {
            status: "PROPOSED_NOT_EXECUTED",
            executed: false,
            pre_change_checks: [],
            steps: [],
            metrics_to_monitor: [],
            data_quality_checks: [],
            compatibility_checks: [],
            downstream_verification: [],
            success_criteria: [],
            failure_criteria: [],
          },
          rollback_plan: {
            status: "PROPOSED_NOT_EXECUTED",
            executed: false,
            reversible: "yes",
            previous_known_good_state: "Current healthy state",
            triggers: [],
            prerequisites: [],
            steps: [],
            data_recovery_considerations: [],
            dependency_considerations: [],
            post_rollback_validation: [],
            rollback_risks: [],
            unsafe_conditions: [],
            missing_information: [],
          },
          assumptions: [],
          missing_information: [],
          confidence: 0.9,
          limitations: [],
          execution_allowed: false,
          verification_status: "VERIFIED_REFERENCES",
          verification_checks: [],
          semantic_notes: [],
          created_at: "",
        } as unknown as import("../types/api").RemediationRecommendation,
      ]);

    render(<ValidationRollbackPage investigationId="INV-FA" />);
    await waitFor(() => expect(screen.getByText("API 500")).toBeInTheDocument());
    fireEvent.click(screen.getByRole("button", { name: /Retry/i }));
    await waitFor(() =>
      expect(screen.getByText("No actionable remediation required (false alarm)")).toBeInTheDocument()
    );
  });
});
