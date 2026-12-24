from __future__ import annotations

import json
from typing import Any

import networkx as nx
from pydantic import BaseModel, Field

from app.models.common import ToolCallStatus
from app.tools.base import ToolContext, ToolExecutionOutput, ToolSpec, read_json_ro


class EmptyInput(BaseModel):
    pass


class DependenciesInput(BaseModel):
    component: str | None = Field(default=None, max_length=100)


class PastIncidentsInput(BaseModel):
    query: str | None = Field(default=None, max_length=120)


class SourceProfileInput(BaseModel):
    limit: int = Field(default=20, ge=1, le=50)


def profile_source_data(ctx: ToolContext, inp: SourceProfileInput) -> ToolExecutionOutput:
    try:
        rows = read_json_ro(ctx.bundle_dir, "source_samples/shipments_sample.json")
    except Exception as exc:
        ev = ctx.record_evidence("source_data", "source_samples/shipments_sample.json", f"Error reading source data: {exc}")
        return ToolExecutionOutput(status=ToolCallStatus.ERROR, summary=f"Error reading source data: {exc}", evidence=[ev])

    bounded = rows[: inp.limit]
    if not bounded:
        ev = ctx.record_evidence("source_data", "source_samples/shipments_sample.json", "No source sample rows found.")
        return ToolExecutionOutput(status=ToolCallStatus.NO_DATA, summary="No source rows.", data={}, evidence=[ev])

    # Compute lightweight profiling stats
    null_counts: dict[str, int] = {}
    zero_values: dict[str, int] = {}
    for row in bounded:
        for k, v in row.items():
            if v is None or v == "":
                null_counts[k] = null_counts.get(k, 0) + 1
            if isinstance(v, (int, float)) and v == 0:
                zero_values[k] = zero_values.get(k, 0) + 1

    profile = {
        "row_count": len(bounded),
        "null_counts": null_counts,
        "zero_numeric_counts": zero_values,
        "sample_rows": bounded[:10],
    }
    ev = ctx.record_evidence(
        source_type="source_data",
        source_reference=f"source_samples/shipments_sample.json:0-{len(bounded)}",
        raw_content=json.dumps(profile, indent=2),
        metadata={"row_count": len(bounded)},
    )
    return ToolExecutionOutput(
        status=ToolCallStatus.SUCCESS,
        summary=f"Profiled {len(bounded)} source sample row(s).",
        data=profile,
        evidence=[ev],
    )


def get_dependencies(ctx: ToolContext, inp: DependenciesInput) -> ToolExecutionOutput:
    try:
        deps = read_json_ro(ctx.bundle_dir, "dependencies.json")
    except Exception as exc:
        ev = ctx.record_evidence("dependencies", "dependencies.json", f"Error reading dependencies: {exc}")
        return ToolExecutionOutput(status=ToolCallStatus.ERROR, summary=f"Error reading dependencies: {exc}", evidence=[ev])

    g = nx.DiGraph()
    for node in deps.get("nodes", []):
        g.add_node(node["id"], **node)
    for edge in deps.get("edges", []):
        g.add_edge(edge["source"], edge["target"], relationship=edge.get("relationship", "feeds"))

    result: dict[str, Any] = {"nodes": deps.get("nodes", []), "edges": deps.get("edges", [])}
    if inp.component:
        if inp.component in g:
            result["selected_component"] = inp.component
            result["upstream"] = sorted(nx.ancestors(g, inp.component))
            result["downstream"] = sorted(nx.descendants(g, inp.component))
        else:
            result["selected_component_missing"] = inp.component

    ev = ctx.record_evidence(
        source_type="dependencies",
        source_reference=f"dependencies.json:{inp.component or 'all'}",
        raw_content=json.dumps(result, indent=2),
    )
    return ToolExecutionOutput(
        status=ToolCallStatus.SUCCESS,
        summary=f"Loaded dependency graph ({len(g.nodes)} nodes, {len(g.edges)} edges).",
        data=result,
        evidence=[ev],
    )


def get_platform_status(ctx: ToolContext, _inp: EmptyInput) -> ToolExecutionOutput:
    try:
        status = read_json_ro(ctx.bundle_dir, "platform_status.json")
    except Exception as exc:
        ev = ctx.record_evidence("platform_status", "platform_status.json", f"Error reading platform status: {exc}")
        return ToolExecutionOutput(status=ToolCallStatus.ERROR, summary=f"Error reading platform status: {exc}", evidence=[ev])

    ev = ctx.record_evidence(
        source_type="platform_status",
        source_reference="platform_status.json",
        raw_content=json.dumps(status, indent=2),
    )
    return ToolExecutionOutput(
        status=ToolCallStatus.SUCCESS,
        summary="Retrieved simulated GCP platform status.",
        data=status,
        evidence=[ev],
    )


def get_iam_and_connectivity_events(ctx: ToolContext, _inp: EmptyInput) -> ToolExecutionOutput:
    try:
        events = read_json_ro(ctx.bundle_dir, "iam_events.json")
    except Exception as exc:
        ev = ctx.record_evidence("iam_events", "iam_events.json", f"Error reading IAM events: {exc}")
        return ToolExecutionOutput(status=ToolCallStatus.ERROR, summary=f"Error reading IAM events: {exc}", evidence=[ev])

    ev = ctx.record_evidence(
        source_type="iam_events",
        source_reference=f"iam_events.json:0-{len(events)}",
        raw_content=json.dumps(events, indent=2),
        event_timestamp=events[-1].get("timestamp") if events else None,
    )
    return ToolExecutionOutput(
        status=ToolCallStatus.SUCCESS if events else ToolCallStatus.NO_DATA,
        summary=f"Retrieved {len(events)} IAM/connectivity event(s).",
        data=events,
        evidence=[ev],
    )


def get_api_dependency_stats(ctx: ToolContext, _inp: EmptyInput) -> ToolExecutionOutput:
    try:
        stats = read_json_ro(ctx.bundle_dir, "api_dependency_stats.json")
    except Exception as exc:
        ev = ctx.record_evidence("api_stats", "api_dependency_stats.json", f"Error reading API stats: {exc}")
        return ToolExecutionOutput(status=ToolCallStatus.ERROR, summary=f"Error reading API stats: {exc}", evidence=[ev])

    ev = ctx.record_evidence(
        source_type="api_stats",
        source_reference="api_dependency_stats.json",
        raw_content=json.dumps(stats, indent=2),
    )
    return ToolExecutionOutput(
        status=ToolCallStatus.SUCCESS,
        summary=f"Retrieved API dependency stats for {len(stats)} endpoint(s).",
        data=stats,
        evidence=[ev],
    )


def search_past_incidents(ctx: ToolContext, inp: PastIncidentsInput) -> ToolExecutionOutput:
    try:
        incidents = read_json_ro(ctx.bundle_dir, "past_incidents.json")
    except Exception as exc:
        ev = ctx.record_evidence("past_incidents", "past_incidents.json", f"Error reading past incidents: {exc}")
        return ToolExecutionOutput(status=ToolCallStatus.ERROR, summary=f"Error reading past incidents: {exc}", evidence=[ev])

    if inp.query:
        q = inp.query.lower()
        filtered = [i for i in incidents if q in json.dumps(i).lower()]
    else:
        filtered = incidents

    if not filtered:
        ev = ctx.record_evidence("past_incidents", "past_incidents.json", f"No past incidents matched query={inp.query!r}.")
        return ToolExecutionOutput(status=ToolCallStatus.NO_DATA, summary="No matching past incidents.", data=[], evidence=[ev])

    ev = ctx.record_evidence(
        source_type="past_incidents",
        source_reference=f"past_incidents.json:0-{len(filtered)}",
        raw_content=json.dumps(filtered, indent=2),
        metadata={"advisory_only": True},
    )
    return ToolExecutionOutput(
        status=ToolCallStatus.SUCCESS,
        summary=f"Found {len(filtered)} past incident(s) (advisory only; cannot prove current root cause).",
        data=filtered,
        evidence=[ev],
    )


PLATFORM_AND_DEPS_TOOLS: list[ToolSpec] = [
    ToolSpec("profile_source_data", "Profile source data sample rows for nulls, zeros, and anomalies.", 1.2, SourceProfileInput, profile_source_data),
    ToolSpec("get_dependencies", "Inspect platform dependency DAG and upstream/downstream blast radius.", 1.0, DependenciesInput, get_dependencies),
    ToolSpec("get_platform_status", "Check simulated GCP service health status.", 1.0, EmptyInput, get_platform_status),
    ToolSpec("get_iam_and_connectivity_events", "Inspect IAM audit and connectivity events.", 1.1, EmptyInput, get_iam_and_connectivity_events),
    ToolSpec("get_api_dependency_stats", "Inspect latency, 5xx error rates, and 429 rate limits for API dependencies.", 1.1, EmptyInput, get_api_dependency_stats),
    ToolSpec("search_past_incidents", "Search historical incidents for advisory hypotheses (never proof).", 1.0, PastIncidentsInput, search_past_incidents),
]
