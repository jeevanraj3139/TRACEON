from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from app.models.common import ToolCallStatus
from app.tools.base import ToolContext, ToolExecutionOutput, ToolSpec
from app.tools.code_and_config import CODE_AND_CONFIG_TOOLS
from app.tools.observability import OBSERVABILITY_TOOLS
from app.tools.platform_and_deps import PLATFORM_AND_DEPS_TOOLS


ALL_TOOLS: list[ToolSpec] = OBSERVABILITY_TOOLS + CODE_AND_CONFIG_TOOLS + PLATFORM_AND_DEPS_TOOLS
TOOL_ALLOWLIST: dict[str, ToolSpec] = {spec.name: spec for spec in ALL_TOOLS}


def list_tool_specs() -> list[dict[str, Any]]:
    return [
        {
            "name": spec.name,
            "description": spec.description,
            "cost": spec.cost,
            "parameters": spec.input_model.model_json_schema(),
        }
        for spec in ALL_TOOLS
    ]


def dispatch_tool(
    tool_name: str,
    arguments: dict[str, Any] | None,
    investigation_id: str,
    bundle_dir: Path,
    tool_call_id: str,
    evidence_counter_start: int = 0,
    simulated: bool = True,
) -> tuple[ToolExecutionOutput, int]:
    """Validate tool_name against allowlist, validate args with Pydantic, and execute read-only."""
    t0 = time.monotonic()
    if tool_name not in TOOL_ALLOWLIST:
        ctx = ToolContext(
            investigation_id=investigation_id,
            bundle_dir=bundle_dir,
            tool_call_id=tool_call_id,
            simulated=simulated,
            evidence_counter=evidence_counter_start,
        )
        ev = ctx.record_evidence(
            source_type="tool_guard",
            source_reference="allowlist",
            raw_content=f"Blocked unauthorized or unknown tool call: {tool_name!r}",
        )
        return (
            ToolExecutionOutput(
                status=ToolCallStatus.BLOCKED,
                summary=f"Tool '{tool_name}' is not in the read-only allowlist.",
                evidence=[ev],
            ),
            int((time.monotonic() - t0) * 1000),
        )

    spec = TOOL_ALLOWLIST[tool_name]
    ctx = ToolContext(
        investigation_id=investigation_id,
        bundle_dir=bundle_dir,
        tool_call_id=tool_call_id,
        simulated=simulated,
        evidence_counter=evidence_counter_start,
    )

    try:
        validated_input = spec.input_model.model_validate(arguments or {})
    except ValidationError as exc:
        ev = ctx.record_evidence(
            source_type="tool_validation",
            source_reference=tool_name,
            raw_content=f"Invalid arguments for {tool_name}: {exc}",
        )
        return (
            ToolExecutionOutput(
                status=ToolCallStatus.ERROR,
                summary=f"Invalid arguments for '{tool_name}'.",
                data={"validation_error": str(exc)},
                evidence=[ev],
            ),
            int((time.monotonic() - t0) * 1000),
        )

    output = spec.handler(ctx, validated_input)
    duration_ms = int((time.monotonic() - t0) * 1000)
    return output, duration_ms
