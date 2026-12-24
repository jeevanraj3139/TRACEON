from __future__ import annotations

import json
from typing import Any

from app.models.hypothesis import Hypothesis
from app.playbooks.loader import load_playbook
from app.tools.registry import TOOL_ALLOWLIST, list_tool_specs


def canonical_call_key(tool_name: str, arguments: dict[str, Any] | None) -> str:
    return f"{tool_name}:{json.dumps(arguments or {}, sort_keys=True)}"


def build_planner_context(
    hypotheses: list[Hypothesis],
    executed_keys: set[str],
    failure_domain: str,
) -> str:
    pb = load_playbook(failure_domain)
    generic_pb = load_playbook("generic")
    tools = list_tool_specs()
    live = [h for h in hypotheses if h.status.value not in ("REJECTED",)]
    lines = [
        "### Live Hypotheses",
        json.dumps(
            [
                {
                    "id": h.id,
                    "statement": h.statement,
                    "failure_class": h.failure_class.value,
                    "component": h.component,
                    "status": h.status.value,
                    "score": h.score,
                    "confirming_predictions": h.confirming_predictions,
                    "refuting_predictions": h.refuting_predictions,
                    "supporting_evidence_ids": h.supporting_evidence_ids,
                    "contradicting_evidence_ids": h.contradicting_evidence_ids,
                }
                for h in live
            ],
            indent=2,
        ),
        "\n### Playbook Guidance (non-binding)",
        f"Domain ({failure_domain}) candidate tools: {pb.get('candidate_tools', [])}",
        f"Generic fallback checks: {generic_pb.get('confirming_checks', [])}",
        "\n### Already Executed Tool Calls (DO NOT REPEAT)",
        json.dumps(sorted(executed_keys)),
        "\n### Available Read-Only Tools (with cost)",
        json.dumps(
            [{"name": t["name"], "cost": t["cost"], "description": t["description"], "parameters": t["parameters"]} for t in tools],
            indent=2,
        ),
    ]
    return "\n".join(lines)


def pick_fallback_non_duplicate_tool(executed_keys: set[str], failure_domain: str) -> tuple[str, dict[str, Any], str]:
    """Deterministic fallback if LLM proposes a duplicate or invalid tool call."""
    pb = load_playbook(failure_domain)
    candidates = pb.get("candidate_tools", []) + [
        "compare_runs",
        "search_pipeline_logs",
        "get_git_history",
        "diff_config",
        "diff_schema",
        "read_sql_transform",
        "profile_source_data",
        "get_platform_status",
        "get_iam_and_connectivity_events",
        "get_api_dependency_stats",
        "search_application_logs",
        "get_dependencies",
    ]
    for name in candidates:
        if name in TOOL_ALLOWLIST and canonical_call_key(name, {}) not in executed_keys:
            return name, {}, f"Fallback non-duplicate check using {name} from {failure_domain} playbook."
    return "STOP", {}, "No remaining unexecuted tools add new information."
