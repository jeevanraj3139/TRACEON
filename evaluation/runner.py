from __future__ import annotations

import json
import uuid
from collections import defaultdict
from pathlib import Path
from typing import Callable

from app.agent.orchestrator import InvestigationOrchestrator
from app.config import Settings, get_settings
from app.llm import LLMClient, OpenAICompatibleLLMClient, ReplayLLMClient
from app.models import (
    BudgetConfig,
    DiagnosticReport,
    EvaluationReport,
    EvaluationRunSummary,
    Incident,
    ScenarioEvalResult,
)
from app.services import AgentExecutionService
from app.storage import Database, Repository
from evaluation.baseline import FixedBaselineRunner
from simulator.platform import compute_bundle_hash


def _score_run(
    bundle_id: str,
    gt: dict,
    runner_type: str,
    run_index: int,
    report: DiagnosticReport,
    evidence_sources_found: set[str],
    tool_calls: int,
    tokens: int,
    latency_s: float,
) -> ScenarioEvalResult:
    expected_verdict = gt["expected_verdict"]
    predicted_verdict = report.verdict.value
    pred_text = " ".join(c.statement for c in report.root_causes) + " " + report.symptom_vs_actual_cause
    pred_lower = pred_text.lower()

    keywords = [k.lower() for k in gt.get("expected_root_cause_keywords", [])]
    kw_hits = sum(1 for k in keywords if k in pred_lower)
    kw_match = kw_hits >= max(1, len(keywords) // 2) if keywords else True

    if gt.get("insufficient_evidence"):
        root_ok = predicted_verdict == "UNCONFIRMED"
        abstained_ok: bool | None = predicted_verdict == "UNCONFIRMED"
    elif gt.get("false_alarm"):
        root_ok = predicted_verdict == "FALSE_ALARM"
        abstained_ok = None
    else:
        root_ok = predicted_verdict in ("CONFIRMED", "PROBABLE") and kw_match
        abstained_ok = None

    false_positive = bool(gt.get("false_alarm")) and predicted_verdict in ("CONFIRMED", "PROBABLE")

    req_sources = set(gt.get("required_evidence_sources", []))
    ev_cov = (len(req_sources & evidence_sources_found) / len(req_sources)) if req_sources else 1.0

    total_claims = len(report.root_causes)
    valid_claims = sum(1 for c in report.root_causes if c.verified and len(c.evidence_ids) > 0)
    valid_cit_ratio = (valid_claims / total_claims) if total_claims > 0 else (1.0 if gt.get("insufficient_evidence") else 0.0)

    return ScenarioEvalResult(
        bundle_id=bundle_id,
        fault_type=gt.get("fault_type", "unknown"),
        held_out=bool(gt.get("held_out", False)),
        runner_type=runner_type,
        run_index=run_index,
        predicted_verdict=predicted_verdict,
        expected_verdict=expected_verdict,
        predicted_root_cause=report.root_causes[0].statement if report.root_causes else report.symptom_vs_actual_cause[:120],
        expected_root_cause=f"{gt.get('expected_root_cause_component')} ({', '.join(gt.get('expected_root_cause_keywords', []))})",
        root_cause_correct=root_ok,
        false_positive=false_positive,
        required_evidence_found_ratio=round(ev_cov, 3),
        valid_citation_ratio=round(valid_cit_ratio, 3),
        abstained_correctly=abstained_ok,
        tool_calls=tool_calls,
        tokens=tokens,
        latency_seconds=round(latency_s, 3),
    )


def _summarize(runner_type: str, results: list[ScenarioEvalResult]) -> EvaluationRunSummary:
    n = max(1, len(results))
    held_out_res = [r for r in results if r.held_out]
    abst_res = [r for r in results if r.abstained_correctly is not None]
    fa_candidates = [r for r in results if r.expected_verdict == "FALSE_ALARM"]

    by_bundle: dict[str, list[str]] = defaultdict(list)
    for r in results:
        by_bundle[r.bundle_id].append(r.predicted_verdict)
    consistent = sum(1 for vs in by_bundle.values() if len(set(vs)) == 1)

    return EvaluationRunSummary(
        runner_type=runner_type,
        total_runs=len(results),
        root_cause_accuracy=round(sum(1 for r in results if r.root_cause_correct) / n, 3),
        held_out_accuracy=round(sum(1 for r in held_out_res if r.root_cause_correct) / max(1, len(held_out_res)), 3),
        false_positive_rate=round(sum(1 for r in fa_candidates if r.false_positive) / max(1, len(fa_candidates)), 3),
        evidence_coverage_ratio=round(sum(r.required_evidence_found_ratio for r in results) / n, 3),
        valid_citation_ratio=round(sum(r.valid_citation_ratio for r in results) / n, 3),
        abstention_accuracy=round(sum(1 for r in abst_res if r.abstained_correctly) / max(1, len(abst_res)), 3),
        avg_latency_seconds=round(sum(r.latency_seconds for r in results) / n, 3),
        avg_tool_calls=round(sum(r.tool_calls for r in results) / n, 2),
        avg_tokens=round(sum(r.tokens for r in results) / n, 1),
        consistency_rate=round(consistent / max(1, len(by_bundle)), 3),
    )


def run_evaluation_suite(
    bundles_dir: Path,
    ground_truth_dir: Path,
    recordings_dir: Path,
    repeats: int = 3,
    replay_mode: bool = True,
    settings: Settings | None = None,
    llm_factory: Callable[[str, str], LLMClient] | None = None,
    bundle_ids: list[str] | None = None,
    dedupe_by_fault_type: bool = True,
) -> EvaluationReport:
    cfg = settings or get_settings()
    eval_db = Database(Path("data/eval_scratch.db"))
    repo = Repository(eval_db)
    all_results: list[ScenarioEvalResult] = []
    bcfg = BudgetConfig(max_tool_calls=20, max_llm_calls=25, max_tokens=200000, max_seconds=300)

    gt_files = sorted(ground_truth_dir.glob("*.json"))
    seen_fault_types: set[str] = set()
    selected_gts: list[dict] = []
    for gt_file in gt_files:
        gt = json.loads(gt_file.read_text(encoding="utf-8"))
        bid = gt["bundle_id"]
        if bundle_ids is not None and bid not in bundle_ids:
            continue
        ft = gt.get("fault_type", bid)
        if dedupe_by_fault_type and bundle_ids is None and ft in seen_fault_types:
            continue
        if (bundles_dir / bid).exists():
            seen_fault_types.add(ft)
            selected_gts.append(gt)

    for gt in selected_gts:
        bid = gt["bundle_id"]
        bundle_dir = bundles_dir / bid
        bhash = compute_bundle_hash(bundle_dir)

        for run_idx in range(1, repeats + 1):
            for runner_type in ("adaptive_agent", "fixed_baseline"):
                inc = Incident(
                    id=f"INC-EVAL-{uuid.uuid4().hex[:8]}",
                    signal_title=f"Evaluation signal for {bid}",
                    signal_source="eval_runner",
                    bundle_id=bid,
                    bundle_hash=bhash,
                )
                repo.create_incident(inc)

                if runner_type == "adaptive_agent" and llm_factory is None and not replay_mode:
                    inv_id = f"INV-EVAL-{uuid.uuid4().hex[:8]}"
                    svc = AgentExecutionService(repo=repo, settings=cfg)
                    try:
                        report = svc.run_flow(inc, budget_config=bcfg, investigation_id=inv_id)
                        inv = repo.get_investigation(inv_id)
                    except Exception as exc:
                        inv = repo.get_investigation(inv_id)
                        report = None
                        err_msg = str(exc)
                    else:
                        err_msg = ""
                    if report is None or inv is None:
                        all_results.append(
                            ScenarioEvalResult(
                                bundle_id=bid,
                                fault_type=gt.get("fault_type", "unknown"),
                                held_out=bool(gt.get("held_out", False)),
                                runner_type=runner_type,
                                run_index=run_idx,
                                predicted_verdict="FAILED",
                                expected_verdict=gt["expected_verdict"],
                                predicted_root_cause=f"FAILED: {err_msg[:160]}",
                                expected_root_cause=f"{gt.get('expected_root_cause_component')}",
                                root_cause_correct=False,
                                false_positive=False,
                                required_evidence_found_ratio=0.0,
                                valid_citation_ratio=0.0,
                                abstained_correctly=False if gt.get("insufficient_evidence") else None,
                                tool_calls=inv.budget_usage.tool_calls if inv else 0,
                                tokens=inv.budget_usage.tokens if inv else 0,
                                latency_seconds=inv.budget_usage.elapsed_seconds if inv else 0.0,
                            )
                        )
                        continue
                else:
                    if llm_factory is not None:
                        llm = llm_factory(bid, runner_type)
                    elif replay_mode:
                        llm = ReplayLLMClient(recordings_dir / f"{bid}_{runner_type}.json")
                    else:
                        llm = OpenAICompatibleLLMClient(
                            base_url=cfg.llm_base_url,
                            api_key=cfg.llm_api_key,
                            model=cfg.llm_model,
                            temperature=cfg.llm_temperature,
                        )

                    if runner_type == "adaptive_agent":
                        inv_id = f"INV-EVAL-{uuid.uuid4().hex[:8]}"
                        orch = InvestigationOrchestrator(repo=repo, llm=llm, bundles_root=bundles_dir)
                        report = orch.run_investigation(inc, budget_config=bcfg, investigation_id=inv_id)
                        inv = repo.get_investigation(inv_id)
                        assert inv is not None
                    else:
                        runner = FixedBaselineRunner(repo=repo, llm=llm, bundles_root=bundles_dir)
                        try:
                            report, inv = runner.run_investigation(inc, budget_config=bcfg)
                        except Exception as exc:
                            all_results.append(
                                ScenarioEvalResult(
                                    bundle_id=bid,
                                    fault_type=gt.get("fault_type", "unknown"),
                                    held_out=bool(gt.get("held_out", False)),
                                    runner_type=runner_type,
                                    run_index=run_idx,
                                    predicted_verdict="FAILED",
                                    expected_verdict=gt["expected_verdict"],
                                    predicted_root_cause=f"FAILED: {str(exc)[:160]}",
                                    expected_root_cause=f"{gt.get('expected_root_cause_component')}",
                                    root_cause_correct=False,
                                    false_positive=False,
                                    required_evidence_found_ratio=0.0,
                                    valid_citation_ratio=0.0,
                                    abstained_correctly=False if gt.get("insufficient_evidence") else None,
                                    tool_calls=0,
                                    tokens=0,
                                    latency_seconds=0.0,
                                )
                            )
                            continue

                evs = repo.list_evidence(inv.id)
                sources = {e.source_type for e in evs}
                all_results.append(
                    _score_run(
                        bundle_id=bid,
                        gt=gt,
                        runner_type=runner_type,
                        run_index=run_idx,
                        report=report,
                        evidence_sources_found=sources,
                        tool_calls=inv.budget_usage.tool_calls,
                        tokens=inv.budget_usage.tokens,
                        latency_s=inv.budget_usage.elapsed_seconds,
                    )
                )

    adaptive_res = [r for r in all_results if r.runner_type == "adaptive_agent"]
    baseline_res = [r for r in all_results if r.runner_type == "fixed_baseline"]
    summaries = [_summarize("adaptive_agent", adaptive_res), _summarize("fixed_baseline", baseline_res)]

    eval_report = EvaluationReport(
        id=f"EVAL-{uuid.uuid4().hex[:8].upper()}",
        repeats=repeats,
        summaries=summaries,
        results=all_results,
        notes="Honest comparison of adaptive agent vs fixed-sequence baseline across all scenarios.",
    )
    out_dir = Path("evaluation/results")
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / f"{eval_report.id}.json").write_text(eval_report.model_dump_json(indent=2), encoding="utf-8")
    return eval_report
