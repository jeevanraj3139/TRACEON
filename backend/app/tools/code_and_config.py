from __future__ import annotations

import json
import re
from typing import Any

import yaml
from pydantic import BaseModel, Field

from app.models.common import ToolCallStatus
from app.tools.base import ToolContext, ToolExecutionOutput, ToolSpec, read_json_ro, read_text_ro


class GitHistoryInput(BaseModel):
    limit: int = Field(default=10, ge=1, le=25)


class GitDiffInput(BaseModel):
    commit_hash: str = Field(..., min_length=4, max_length=40, pattern=r"^[a-zA-Z0-9_-]+$")


class ConfigSnapshotInput(BaseModel):
    version: str = Field(default="current", pattern=r"^(current|previous)$")


class EmptyInput(BaseModel):
    pass


class SchemaVersionsInput(BaseModel):
    table_name: str | None = Field(default=None, max_length=120)


class DiffSchemaInput(BaseModel):
    table_name: str = Field(default="raw.shipments_events", max_length=120)


def get_git_history(ctx: ToolContext, inp: GitHistoryInput) -> ToolExecutionOutput:
    try:
        commits = read_json_ro(ctx.bundle_dir, "git_history.json")
    except Exception as exc:
        ev = ctx.record_evidence("git_history", "git_history.json", f"Error reading git history: {exc}")
        return ToolExecutionOutput(status=ToolCallStatus.ERROR, summary=f"Error reading git history: {exc}", evidence=[ev])

    bounded = commits[-inp.limit :]
    ev = ctx.record_evidence(
        source_type="git_history",
        source_reference=f"git_history.json:0-{len(bounded)}",
        raw_content=json.dumps(bounded, indent=2),
        event_timestamp=bounded[-1].get("timestamp") if bounded else None,
        metadata={"commit_count": len(bounded)},
    )
    return ToolExecutionOutput(
        status=ToolCallStatus.SUCCESS if bounded else ToolCallStatus.NO_DATA,
        summary=f"Retrieved {len(bounded)} recent commit(s).",
        data=bounded,
        evidence=[ev],
    )


def get_git_diff(ctx: ToolContext, inp: GitDiffInput) -> ToolExecutionOutput:
    rel_path = f"git_diffs/{inp.commit_hash}.diff"
    try:
        diff_text = read_text_ro(ctx.bundle_dir, rel_path)
    except Exception as exc:
        ev = ctx.record_evidence("git_diff", rel_path, f"Diff not found for commit {inp.commit_hash}: {exc}")
        return ToolExecutionOutput(status=ToolCallStatus.NO_DATA, summary=f"No diff for {inp.commit_hash}.", evidence=[ev])

    ev = ctx.record_evidence(
        source_type="git_diff",
        source_reference=f"{rel_path}:L1-L{len(diff_text.splitlines())}",
        raw_content=diff_text,
        metadata={"commit_hash": inp.commit_hash},
    )
    return ToolExecutionOutput(
        status=ToolCallStatus.SUCCESS,
        summary=f"Retrieved git diff for commit {inp.commit_hash}.",
        data={"commit_hash": inp.commit_hash, "diff": ev.redacted_content},
        evidence=[ev],
    )


def get_config_snapshot(ctx: ToolContext, inp: ConfigSnapshotInput) -> ToolExecutionOutput:
    rel_path = f"configs/{inp.version}.yaml"
    try:
        raw = read_text_ro(ctx.bundle_dir, rel_path)
    except Exception as exc:
        ev = ctx.record_evidence("config_snapshot", rel_path, f"Error reading config {rel_path}: {exc}")
        return ToolExecutionOutput(status=ToolCallStatus.ERROR, summary=f"Error reading {rel_path}: {exc}", evidence=[ev])

    ev = ctx.record_evidence(
        source_type="config_snapshot",
        source_reference=f"{rel_path}:L1-L{len(raw.splitlines())}",
        raw_content=raw,
    )
    return ToolExecutionOutput(
        status=ToolCallStatus.SUCCESS,
        summary=f"Read config snapshot ({inp.version}).",
        data=yaml.safe_load(ev.redacted_content),
        evidence=[ev],
    )


def _flatten_dict(d: dict[str, Any], prefix: str = "") -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in d.items():
        key = f"{prefix}.{k}" if prefix else str(k)
        if isinstance(v, dict):
            out.update(_flatten_dict(v, key))
        else:
            out[key] = v
    return out


def diff_config(ctx: ToolContext, _inp: EmptyInput) -> ToolExecutionOutput:
    try:
        prev = yaml.safe_load(read_text_ro(ctx.bundle_dir, "configs/previous.yaml")) or {}
        curr = yaml.safe_load(read_text_ro(ctx.bundle_dir, "configs/current.yaml")) or {}
    except Exception as exc:
        ev = ctx.record_evidence("config_diff", "configs/", f"Error diffing configs: {exc}")
        return ToolExecutionOutput(status=ToolCallStatus.ERROR, summary=f"Error diffing configs: {exc}", evidence=[ev])

    flat_prev = _flatten_dict(prev)
    flat_curr = _flatten_dict(curr)
    all_keys = sorted(set(flat_prev) | set(flat_curr))
    changes = {
        k: {"previous": flat_prev.get(k), "current": flat_curr.get(k)}
        for k in all_keys
        if flat_prev.get(k) != flat_curr.get(k)
    }

    if not changes:
        ev = ctx.record_evidence("config_diff", "configs/previous.yaml..configs/current.yaml", "No config differences found.")
        return ToolExecutionOutput(status=ToolCallStatus.NO_DATA, summary="No config differences.", data={}, evidence=[ev])

    ev = ctx.record_evidence(
        source_type="config_diff",
        source_reference="configs/previous.yaml..configs/current.yaml",
        raw_content=json.dumps(changes, indent=2),
        metadata={"changed_keys": len(changes)},
    )
    return ToolExecutionOutput(
        status=ToolCallStatus.SUCCESS,
        summary=f"Found {len(changes)} config change(s) between previous and current.",
        data=changes,
        evidence=[ev],
    )


def get_schema_versions(ctx: ToolContext, inp: SchemaVersionsInput) -> ToolExecutionOutput:
    try:
        schemas = read_json_ro(ctx.bundle_dir, "schemas/versions.json")
    except Exception as exc:
        ev = ctx.record_evidence("schema_versions", "schemas/versions.json", f"Error reading schemas: {exc}")
        return ToolExecutionOutput(status=ToolCallStatus.ERROR, summary=f"Error reading schemas: {exc}", evidence=[ev])

    if inp.table_name:
        if inp.table_name not in schemas:
            ev = ctx.record_evidence("schema_versions", "schemas/versions.json", f"Table '{inp.table_name}' not found.")
            return ToolExecutionOutput(status=ToolCallStatus.NO_DATA, summary=f"Table '{inp.table_name}' not found.", evidence=[ev])
        selected = {inp.table_name: schemas[inp.table_name]}
    else:
        selected = schemas

    ev = ctx.record_evidence(
        source_type="schema_versions",
        source_reference=f"schemas/versions.json:{','.join(selected.keys())}",
        raw_content=json.dumps(selected, indent=2),
    )
    return ToolExecutionOutput(
        status=ToolCallStatus.SUCCESS,
        summary=f"Retrieved schema versions for {len(selected)} table(s).",
        data=selected,
        evidence=[ev],
    )


def diff_schema(ctx: ToolContext, inp: DiffSchemaInput) -> ToolExecutionOutput:
    try:
        schemas = read_json_ro(ctx.bundle_dir, "schemas/versions.json")
    except Exception as exc:
        ev = ctx.record_evidence("schema_diff", "schemas/versions.json", f"Error reading schemas: {exc}")
        return ToolExecutionOutput(status=ToolCallStatus.ERROR, summary=f"Error reading schemas: {exc}", evidence=[ev])

    versions = schemas.get(inp.table_name, [])
    if len(versions) < 2:
        ev = ctx.record_evidence("schema_diff", f"schemas/versions.json:{inp.table_name}", f"Fewer than 2 schema versions for {inp.table_name}.")
        return ToolExecutionOutput(status=ToolCallStatus.NO_DATA, summary=f"No schema changes for {inp.table_name}.", data={}, evidence=[ev])

    prev_v, curr_v = versions[-2], versions[-1]
    prev_cols = {c["name"]: c["type"] for c in prev_v["columns"]}
    curr_cols = {c["name"]: c["type"] for c in curr_v["columns"]}
    removed = {k: prev_cols[k] for k in prev_cols if k not in curr_cols}
    added = {k: curr_cols[k] for k in curr_cols if k not in prev_cols}
    type_changed = {
        k: {"from": prev_cols[k], "to": curr_cols[k]}
        for k in prev_cols
        if k in curr_cols and prev_cols[k] != curr_cols[k]
    }
    diff_obj = {
        "table": inp.table_name,
        "from_version": prev_v["version"],
        "to_version": curr_v["version"],
        "effective_at": curr_v.get("effective_at"),
        "removed_columns": removed,
        "added_columns": added,
        "type_changed": type_changed,
    }
    ev = ctx.record_evidence(
        source_type="schema_diff",
        source_reference=f"schemas/versions.json:{inp.table_name}:{prev_v['version']}..{curr_v['version']}",
        raw_content=json.dumps(diff_obj, indent=2),
        event_timestamp=curr_v.get("effective_at"),
    )
    return ToolExecutionOutput(
        status=ToolCallStatus.SUCCESS,
        summary=f"Schema diff for {inp.table_name}: {prev_v['version']} -> {curr_v['version']}.",
        data=diff_obj,
        evidence=[ev],
    )


def read_sql_transform(ctx: ToolContext, _inp: EmptyInput) -> ToolExecutionOutput:
    rel_path = "sql/transforms.sql"
    try:
        sql_text = read_text_ro(ctx.bundle_dir, rel_path)
    except Exception as exc:
        ev = ctx.record_evidence("sql_transform", rel_path, f"Error reading SQL transform: {exc}")
        return ToolExecutionOutput(status=ToolCallStatus.ERROR, summary=f"Error reading SQL: {exc}", evidence=[ev])

    lines = sql_text.splitlines()
    numbered = "\n".join(f"L{i}: {ln}" for i, ln in enumerate(lines, start=1))
    ev = ctx.record_evidence(
        source_type="sql_transform",
        source_reference=f"{rel_path}:L1-L{len(lines)}",
        raw_content=numbered,
    )
    return ToolExecutionOutput(
        status=ToolCallStatus.SUCCESS,
        summary=f"Read SQL transform ({len(lines)} lines).",
        data={"sql": ev.redacted_content},
        evidence=[ev],
    )


CODE_AND_CONFIG_TOOLS: list[ToolSpec] = [
    ToolSpec("get_git_history", "List recent git commits in the platform repository.", 1.0, GitHistoryInput, get_git_history),
    ToolSpec("get_git_diff", "Inspect the exact code diff for a specific commit hash.", 1.3, GitDiffInput, get_git_diff),
    ToolSpec("get_config_snapshot", "Read current or previous YAML configuration snapshot.", 1.0, ConfigSnapshotInput, get_config_snapshot),
    ToolSpec("diff_config", "Compare previous and current YAML configurations.", 1.2, EmptyInput, diff_config),
    ToolSpec("get_schema_versions", "List recorded table schema versions.", 1.0, SchemaVersionsInput, get_schema_versions),
    ToolSpec("diff_schema", "Compare the two latest schema versions for a table.", 1.2, DiffSchemaInput, diff_schema),
    ToolSpec("read_sql_transform", "Read the SQL transformation definition with line numbers.", 1.1, EmptyInput, read_sql_transform),
]
