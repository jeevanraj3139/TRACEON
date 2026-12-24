from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Type

from pydantic import BaseModel

from app.models.common import ToolCallStatus
from app.models.evidence import Evidence
from app.safety import detect_prompt_injection, redact_text, resolve_safe_bundle_path


@dataclass
class ToolContext:
    investigation_id: str
    bundle_dir: Path
    tool_call_id: str
    simulated: bool = True
    evidence_counter: int = 0
    _created_evidence: list[Evidence] = field(default_factory=list)

    def next_evidence_id(self) -> str:
        self.evidence_counter += 1
        return f"EV-{self.investigation_id}-{self.evidence_counter}"

    def record_evidence(
        self,
        source_type: str,
        source_reference: str,
        raw_content: str,
        event_timestamp: str | None = None,
        metadata: dict[str, str | int | float | bool] | None = None,
    ) -> Evidence:
        redacted, redact_flags = redact_text(raw_content)
        inj_flags = detect_prompt_injection(redacted)
        all_flags = redact_flags + inj_flags
        content_hash = hashlib.sha256(redacted.encode("utf-8")).hexdigest()[:16]

        ev = Evidence(
            id=self.next_evidence_id(),
            investigation_id=self.investigation_id,
            source_type=source_type,
            source_reference=source_reference,
            event_timestamp=event_timestamp,
            tool_call_id=self.tool_call_id,
            redacted_content=redacted,
            content_hash=content_hash,
            simulated=self.simulated,
            trust_flags=all_flags,
            metadata=metadata or {},
        )
        self._created_evidence.append(ev)
        return ev


class ToolExecutionOutput(BaseModel):
    status: ToolCallStatus
    summary: str
    data: Any = None
    evidence: list[Evidence] = []


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    cost: float
    input_model: Type[BaseModel]
    handler: Callable[[ToolContext, BaseModel], ToolExecutionOutput]


def read_text_ro(bundle_dir: Path, rel_path: str) -> str:
    safe_path = resolve_safe_bundle_path(bundle_dir, rel_path)
    with safe_path.open("r", encoding="utf-8") as f:
        return f.read()


def read_json_ro(bundle_dir: Path, rel_path: str) -> Any:
    return json.loads(read_text_ro(bundle_dir, rel_path))


def search_log_file(
    ctx: ToolContext,
    rel_path: str,
    source_type: str,
    query: str | None = None,
    level: str | None = None,
    limit: int = 30,
) -> ToolExecutionOutput:
    try:
        text = read_text_ro(ctx.bundle_dir, rel_path)
    except Exception as exc:
        ev = ctx.record_evidence(
            source_type=source_type,
            source_reference=rel_path,
            raw_content=f"Tool error reading {rel_path}: {exc}",
        )
        return ToolExecutionOutput(
            status=ToolCallStatus.ERROR,
            summary=f"Error reading {rel_path}: {exc}",
            data={"error": str(exc)},
            evidence=[ev],
        )

    lines = text.splitlines()
    matched: list[tuple[int, str]] = []
    q_lower = query.lower() if query else None
    lvl_upper = level.upper() if level else None

    for idx, line in enumerate(lines, start=1):
        if lvl_upper and lvl_upper not in line.upper():
            continue
        if q_lower and q_lower not in line.lower():
            continue
        matched.append((idx, line))

    bounded = matched[: max(1, min(limit, 50))]
    if not bounded:
        ev = ctx.record_evidence(
            source_type=source_type,
            source_reference=f"{rel_path}:L1-L{len(lines)}",
            raw_content=f"No log lines matched query={query!r}, level={level!r} in {rel_path} ({len(lines)} total lines).",
        )
        return ToolExecutionOutput(
            status=ToolCallStatus.NO_DATA,
            summary=f"No matching lines in {rel_path}.",
            data={"matches": [], "total_lines": len(lines)},
            evidence=[ev],
        )

    first_ln, last_ln = bounded[0][0], bounded[-1][0]
    snippet = "\n".join(f"L{ln}: {content}" for ln, content in bounded)
    # Extract first timestamp if ISO-like
    first_ts = bounded[0][1].split(" ")[0] if "T" in bounded[0][1].split(" ")[0] else None
    ev = ctx.record_evidence(
        source_type=source_type,
        source_reference=f"{rel_path}:L{first_ln}-L{last_ln}",
        raw_content=snippet,
        event_timestamp=first_ts,
        metadata={"matched_count": len(matched), "returned_count": len(bounded)},
    )
    return ToolExecutionOutput(
        status=ToolCallStatus.SUCCESS,
        summary=f"Found {len(matched)} matching log line(s) in {rel_path} (returning {len(bounded)}).",
        data={"matches": [{"line": ln, "text": redact_text(txt)[0]} for ln, txt in bounded]},
        evidence=[ev],
    )
