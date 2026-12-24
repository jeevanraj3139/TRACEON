from __future__ import annotations

import json
import statistics
from typing import Any

from pydantic import BaseModel, Field

from app.models.common import ToolCallStatus
from app.tools.base import ToolContext, ToolExecutionOutput, ToolSpec, read_json_ro, search_log_file


class EmptyInput(BaseModel):
    pass


class LogSearchInput(BaseModel):
    query: str | None = Field(default=None, max_length=120)
    level: str | None = Field(default=None, max_length=20)
    limit: int = Field(default=30, ge=1, le=50)


class QueryMetricsInput(BaseModel):
    metric_name: str | None = Field(default=None, max_length=100)


class RunHistoryInput(BaseModel):
    limit: int = Field(default=10, ge=1, le=30)


def read_alerts(ctx: ToolContext, _inp: EmptyInput) -> ToolExecutionOutput:
    try:
        alerts = read_json_ro(ctx.bundle_dir, "alerts.json")
    except Exception as exc:
        ev = ctx.record_evidence("alerts", "alerts.json", f"Error reading alerts.json: {exc}")
        return ToolExecutionOutput(status=ToolCallStatus.ERROR, summary=f"Error reading alerts: {exc}", evidence=[ev])

    if not alerts:
        ev = ctx.record_evidence("alerts", "alerts.json", "No alerts recorded in bundle.")
        return ToolExecutionOutput(status=ToolCallStatus.NO_DATA, summary="No alerts found.", data=[], evidence=[ev])

    ev = ctx.record_evidence(
        source_type="alerts",
        source_reference=f"alerts.json:0-{len(alerts)}",
        raw_content=json.dumps(alerts, indent=2),
        event_timestamp=alerts[0].get("timestamp"),
        metadata={"alert_count": len(alerts)},
    )
    return ToolExecutionOutput(
        status=ToolCallStatus.SUCCESS,
        summary=f"Retrieved {len(alerts)} alert(s).",
        data=alerts,
        evidence=[ev],
    )


def search_pipeline_logs(ctx: ToolContext, inp: LogSearchInput) -> ToolExecutionOutput:
    return search_log_file(ctx, "logs/pipeline.log", "pipeline_log", inp.query, inp.level, inp.limit)


def search_application_logs(ctx: ToolContext, inp: LogSearchInput) -> ToolExecutionOutput:
    return search_log_file(ctx, "logs/application.log", "application_log", inp.query, inp.level, inp.limit)


def query_metrics(ctx: ToolContext, inp: QueryMetricsInput) -> ToolExecutionOutput:
    try:
        metrics: dict[str, Any] = read_json_ro(ctx.bundle_dir, "metrics.json")
    except Exception as exc:
        ev = ctx.record_evidence("metrics", "metrics.json", f"Error reading metrics.json: {exc}")
        return ToolExecutionOutput(status=ToolCallStatus.ERROR, summary=f"Error reading metrics: {exc}", evidence=[ev])

    selected = {inp.metric_name: metrics[inp.metric_name]} if inp.metric_name and inp.metric_name in metrics else metrics
    if inp.metric_name and inp.metric_name not in metrics:
        ev = ctx.record_evidence("metrics", "metrics.json", f"Metric '{inp.metric_name}' not found. Available: {list(metrics.keys())}")
        return ToolExecutionOutput(
            status=ToolCallStatus.NO_DATA,
            summary=f"Metric '{inp.metric_name}' not found.",
            data={"available": list(metrics.keys())},
            evidence=[ev],
        )

    anomalies: dict[str, Any] = {}
    for name, series in selected.items():
        pts = series.get("points", [])
        vals = [p["value"] for p in pts]
        mean = series.get("baseline_mean", statistics.mean(vals) if vals else 0.0)
        std = series.get("baseline_std", 0.0)
        latest = vals[-1] if vals else None
        z = ((latest - mean) / std) if (latest is not None and std > 0) else (latest - mean if latest is not None else 0.0)
        anomalies[name] = {
            "baseline_mean": mean,
            "baseline_std": std,
            "latest": latest,
            "latest_ts": pts[-1]["ts"] if pts else None,
            "deviation_z": round(z, 2),
            "points": pts[-10:],
        }

    ev = ctx.record_evidence(
        source_type="metrics",
        source_reference=f"metrics.json:{','.join(anomalies.keys())}",
        raw_content=json.dumps(anomalies, indent=2),
        event_timestamp=next((v["latest_ts"] for v in anomalies.values() if v["latest_ts"]), None),
    )
    return ToolExecutionOutput(
        status=ToolCallStatus.SUCCESS,
        summary=f"Queried {len(anomalies)} metric series with baseline comparison.",
        data=anomalies,
        evidence=[ev],
    )


def get_run_history(ctx: ToolContext, inp: RunHistoryInput) -> ToolExecutionOutput:
    try:
        runs = read_json_ro(ctx.bundle_dir, "runs.json")
    except Exception as exc:
        ev = ctx.record_evidence("run_history", "runs.json", f"Error reading runs.json: {exc}")
        return ToolExecutionOutput(status=ToolCallStatus.ERROR, summary=f"Error reading runs: {exc}", evidence=[ev])

    bounded = runs[-inp.limit :]
    if not bounded:
        ev = ctx.record_evidence("run_history", "runs.json", "No pipeline runs recorded.")
        return ToolExecutionOutput(status=ToolCallStatus.NO_DATA, summary="No runs found.", data=[], evidence=[ev])

    ev = ctx.record_evidence(
        source_type="run_history",
        source_reference=f"runs.json:0-{len(bounded)}",
        raw_content=json.dumps(bounded, indent=2),
        event_timestamp=bounded[-1].get("started_at"),
        metadata={"run_count": len(bounded)},
    )
    return ToolExecutionOutput(
        status=ToolCallStatus.SUCCESS,
        summary=f"Retrieved {len(bounded)} pipeline run(s).",
        data=bounded,
        evidence=[ev],
    )


def compare_runs(ctx: ToolContext, _inp: EmptyInput) -> ToolExecutionOutput:
    try:
        runs = read_json_ro(ctx.bundle_dir, "runs.json")
    except Exception as exc:
        ev = ctx.record_evidence("run_compare", "runs.json", f"Error reading runs.json: {exc}")
        return ToolExecutionOutput(status=ToolCallStatus.ERROR, summary=f"Error reading runs: {exc}", evidence=[ev])

    last_success = next((r for r in reversed(runs) if r.get("status") == "SUCCESS"), None)
    first_failure = next((r for r in runs if r.get("status") != "SUCCESS"), None)

    if not first_failure:
        ev = ctx.record_evidence(
            source_type="run_compare",
            source_reference="runs.json",
            raw_content=json.dumps({"last_success": last_success, "first_failure": None, "note": "No failed runs found."}, indent=2),
        )
        return ToolExecutionOutput(
            status=ToolCallStatus.NO_DATA,
            summary="No failed runs found to compare against last success.",
            data={"last_success": last_success, "first_failure": None},
            evidence=[ev],
        )

    diffs: dict[str, Any] = {}
    if last_success:
        for key in ("commit_sha", "config_version", "schema_version", "rows_processed"):
            if last_success.get(key) != first_failure.get(key):
                diffs[key] = {"last_success": last_success.get(key), "first_failure": first_failure.get(key)}

    payload = {"last_success": last_success, "first_failure": first_failure, "differences": diffs}
    ev = ctx.record_evidence(
        source_type="run_compare",
        source_reference=f"runs.json:{last_success.get('run_id') if last_success else 'none'}..{first_failure.get('run_id')}",
        raw_content=json.dumps(payload, indent=2),
        event_timestamp=first_failure.get("started_at"),
    )
    return ToolExecutionOutput(
        status=ToolCallStatus.SUCCESS,
        summary=f"Compared last success vs first failure ({len(diffs)} changed field(s)).",
        data=payload,
        evidence=[ev],
    )


OBSERVABILITY_TOOLS: list[ToolSpec] = [
    ToolSpec("read_alerts", "Read active monitoring alerts in the incident bundle.", 1.0, EmptyInput, read_alerts),
    ToolSpec("search_pipeline_logs", "Search data pipeline logs by substring or log level.", 1.2, LogSearchInput, search_pipeline_logs),
    ToolSpec("search_application_logs", "Search downstream application/API logs by substring or level.", 1.2, LogSearchInput, search_application_logs),
    ToolSpec("query_metrics", "Query time-series metrics and compare latest values against historical baselines.", 1.1, QueryMetricsInput, query_metrics),
    ToolSpec("get_run_history", "Retrieve recent pipeline run executions and statuses.", 1.0, RunHistoryInput, get_run_history),
    ToolSpec("compare_runs", "Compare the last successful run against the first failed run.", 1.3, EmptyInput, compare_runs),
]
