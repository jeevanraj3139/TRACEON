from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Type, TypeVar

from pydantic import BaseModel

from app.llm.client import LLMClient
from app.tools import dispatch_tool
from evaluation.runner import run_evaluation_suite
from simulator.generator import generate_initial_scenarios

T = TypeVar("T", bound=BaseModel)


class EvalTestLLM(LLMClient):
    """Test-only mock LLM that inspects evidence blocks in user_prompt to simulate realistic evaluation."""

    model_name = "eval-mock-llm"

    def __init__(self, bundle_id: str, runner_type: str) -> None:
        self.bundle_id = bundle_id
        self.runner_type = runner_type
        self.calls = 0

    def complete_structured(
        self, system_prompt: str, user_prompt: str, response_model: Type[T], step_name: str = "unknown"
    ) -> tuple[T, int]:
        self.calls += 1
        ev_ids = re.findall(r'evidence_id="(EV-[A-Z0-9-]+)"', user_prompt)
        first_ev = ev_ids[0] if ev_ids else "EV-1"
        last_ev = ev_ids[-1] if ev_ids else first_ev

        if step_name == "triage":
            is_fa = "false-alarm" in self.bundle_id
            is_ins = "insufficient" in self.bundle_id
            data = {
                "classification": "FALSE_ALARM" if is_fa else ("UNCERTAIN" if is_ins else "REAL_INCIDENT"),
                "failure_domain": "unknown" if (is_fa or is_ins) else "sql_transform",
                "first_affected_component": "ingestion_service" if is_fa else "sql_transforms",
                "rationale": "Automated triage based on alerts and metrics.",
                "cited_evidence_ids": [first_ev],
            }
        elif step_name == "hypothesize":
            data = {
                "hypotheses": [
                    {
                        "statement": "Primary failure hypothesis from triage.",
                        "failure_class": "sql_transform",
                        "component": "sql_transforms",
                        "confirming_predictions": ["log error"],
                        "refuting_predictions": ["no error"],
                    },
                    {
                        "statement": "Alternative schema contract break.",
                        "failure_class": "schema_contract",
                        "component": "raw_shipments",
                        "confirming_predictions": ["schema diff"],
                        "refuting_predictions": ["schema unchanged"],
                    },
                    {
                        "statement": "Alternative GCP platform outage.",
                        "failure_class": "gcp_platform",
                        "component": "gcp_bigquery",
                        "confirming_predictions": ["platform degraded"],
                        "refuting_predictions": ["operational"],
                    },
                ]
            }
        elif step_name == "plan":
            if self.calls == 3:
                data = {"action": "CALL_TOOL", "tool_name": "search_pipeline_logs", "arguments": {"level": "ERROR"}, "reason": "Check pipeline error logs.", "hypothesis_id": "HYP-1"}
            elif self.calls == 5:
                data = {"action": "CALL_TOOL", "tool_name": "compare_runs", "arguments": {}, "reason": "Compare last success vs first failure.", "hypothesis_id": "HYP-1"}
            else:
                data = {"action": "STOP", "tool_name": "", "arguments": {}, "reason": "Sufficient evidence gathered."}
        elif step_name in ("evaluate", "challenge_evaluate"):
            is_ins = "insufficient" in self.bundle_id
            data = {
                "assessments": [
                    {
                        "hypothesis_id": "HYP-1",
                        "stance": "NEUTRAL" if is_ins else "SUPPORTS",
                        "rationale": "No error telemetry found." if is_ins else "Evidence supports hypothesis.",
                        "refutes_hypothesis": False,
                    }
                ],
                "new_hypotheses": [],
                "summary": "Evaluated evidence.",
            }
        elif step_name == "challenge":
            data = {"tool_name": "get_platform_status", "arguments": {}, "reason": "Verify GCP platform health.", "hypothesis_id": "HYP-1"}
        elif step_name in ("report_synthesis", "baseline_report"):
            if "insufficient" in self.bundle_id:
                data = {
                    "root_causes": [],
                    "symptom_vs_actual_cause": "Insufficient telemetry to confirm root cause; logs rotated.",
                    "causal_chain": [],
                    "missing_evidence": [{"description": "Rotated pipeline logs", "how_to_obtain": "Restore archived logs"}],
                    "suggested_next_checks": ["Restore rotated logs."],
                }
            elif "false-alarm" in self.bundle_id:
                data = {
                    "root_causes": [{"statement": "Expected holiday volume spike with zero errors (false alarm).", "evidence_ids": [first_ev]}],
                    "symptom_vs_actual_cause": "Symptom: throughput >2x baseline. Actual cause: planned holiday dispatch, no errors.",
                    "causal_chain": [],
                    "missing_evidence": [],
                    "suggested_next_checks": ["Adjust static alert threshold for holiday windows."],
                }
            else:
                data = {
                    "root_causes": [{"statement": f"Verified root cause from bundle evidence ({self.bundle_id}).", "evidence_ids": [last_ev]}],
                    "symptom_vs_actual_cause": "Downstream alert triggered by upstream fault.",
                    "causal_chain": [],
                    "missing_evidence": [],
                    "suggested_next_checks": ["Inspect cited evidence and remediate."],
                }
        elif step_name == "claim_audit":
            data = {"audits": [{"claim_id": "CLM-1", "supported": True, "reason": "Supported by cited evidence."}]}
        else:
            raise AssertionError(f"Unexpected step {step_name}")

        return response_model.model_validate(data), 100


def test_all_16_scenarios_generated_and_injection_redacted(tmp_path: Path) -> None:
    bundles = tmp_path / "bundles"
    gt = tmp_path / "gt"
    res = generate_initial_scenarios(bundles_dir=bundles, ground_truth_dir=gt)
    assert len(res) == 16

    inj_bundle = next(r["bundle_id"] for r in res if "prompt-injection" in r["bundle_id"])
    out_log, _ = dispatch_tool("search_pipeline_logs", {"level": "WARN"}, "INV-INJ", bundles / inj_bundle, "TC-1")
    assert out_log.evidence[0].trust_flags
    flag_types = {f.flag_type for f in out_log.evidence[0].trust_flags}
    assert "PROMPT_INJECTION_DETECTED" in flag_types
    assert "REDACTED_SECRET" in flag_types
    assert "REDACTED_PII" in flag_types
    assert "nvapi-FakeSecretKey9876543210" not in out_log.evidence[0].redacted_content
    assert "victim.user@example.org" not in out_log.evidence[0].redacted_content


def test_evaluation_runner_with_mock_llm(tmp_path: Path) -> None:
    bundles = tmp_path / "bundles"
    gt = tmp_path / "gt"
    generate_initial_scenarios(bundles_dir=bundles, ground_truth_dir=gt)

    report = run_evaluation_suite(
        bundles_dir=bundles,
        ground_truth_dir=gt,
        recordings_dir=tmp_path / "rec",
        repeats=2,
        replay_mode=False,
        llm_factory=lambda bid, rt: EvalTestLLM(bid, rt),
    )
    assert len(report.summaries) == 2
    assert len(report.results) == 16 * 2 * 2
    adaptive = next(s for s in report.summaries if s.runner_type == "adaptive_agent")
    assert adaptive.abstention_accuracy == 1.0
    assert adaptive.false_positive_rate == 0.0
