from __future__ import annotations

import json
import threading
import uuid
from pathlib import Path
from typing import Any, Callable, Type

from crewai.tools import BaseTool
from pydantic import BaseModel

from app.models import Evidence, Investigation, ToolCall, TraceEvent
from app.safety import BudgetTracker, isolate_untrusted_data
from app.storage import Repository
from app.tools.registry import TOOL_ALLOWLIST, dispatch_tool


OBSERVE_DETECT_TOOL_NAMES = [
    "read_alerts",
    "search_pipeline_logs",
    "search_application_logs",
    "query_metrics",
    "get_run_history",
    "get_platform_status",
]

INVESTIGATE_TOOL_NAMES = [
    "compare_runs",
    "get_git_history",
    "get_git_diff",
    "get_config_snapshot",
    "diff_config",
    "get_schema_versions",
    "diff_schema",
    "read_sql_transform",
    "profile_source_data",
    "get_dependencies",
    "get_iam_and_connectivity_events",
    "get_api_dependency_stats",
    "search_past_incidents",
]

DIAGNOSE_CHALLENGE_TOOL_NAMES = [
    "get_dependencies",
    "get_platform_status",
    "profile_source_data",
    "search_pipeline_logs",
    "diff_config",
    "diff_schema",
]


class SharedToolRuntime:
    """Thread-safe shared tool execution runtime across OBSERVE & DETECT, INVESTIGATE, and DIAGNOSE."""

    def __init__(
        self,
        investigation: Investigation,
        bundle_dir: Path,
        repo: Repository,
        tracker: BudgetTracker,
        event_callback: Callable[[TraceEvent], None] | None = None,
    ) -> None:
        self.investigation = investigation
        self.bundle_dir = bundle_dir
        self.repo = repo
        self.tracker = tracker
        self.event_callback = event_callback
        self.trace_seq = 0
        self.tc_seq = 0
        self.ev_counter = 0
        self._lock = threading.Lock()
        self.all_evidence: dict[str, Evidence] = {}
        self.tools_called_by_agent: dict[str, list[str]] = {}
        self.evidence_by_agent: dict[str, list[str]] = {}
        self._executed_calls: dict[str, str] = {}
        self.reserve_for_diagnose: int = 3

    def emit(self, event_type: str, message: str, payload: dict[str, Any] | None = None) -> TraceEvent:
        with self._lock:
            self.trace_seq += 1
            seq = self.trace_seq
        ev = TraceEvent(
            id=f"TR-{self.investigation.id}-{seq}-{uuid.uuid4().hex[:6]}",
            investigation_id=self.investigation.id,
            sequence=seq,
            event_type=event_type,
            state=self.investigation.state,
            message=message,
            payload=payload or {},
        )
        self.repo.add_trace_event(ev)
        if self.event_callback:
            self.event_callback(ev)
        return ev

    def execute_for_agent(self, agent_name: str, tool_name: str, arguments: dict[str, Any]) -> str:
        call_key = f"{tool_name}:{json.dumps(arguments or {}, sort_keys=True)}"
        with self._lock:
            if call_key in self._executed_calls:
                return (
                    f"DUPLICATE_CALL_SKIPPED: {tool_name}({arguments}) was already executed. "
                    "Do NOT repeat identical calls; use the existing evidence or select a different tool.\n"
                    + self._executed_calls[call_key]
                )
            max_allowed = self.tracker.config.max_tool_calls
            if agent_name != "DIAGNOSE" and max_allowed > self.reserve_for_diagnose:
                effective_cap = max_allowed - self.reserve_for_diagnose
            else:
                effective_cap = max_allowed
            if not self.tracker.can_run_tool() or self.tracker.usage.tool_calls >= effective_cap:
                return (
                    "BUDGET_LIMIT_REACHED: Tool call budget for this stage reached "
                    f"({self.tracker.usage.tool_calls}/{max_allowed}, reserving {self.reserve_for_diagnose} for DIAGNOSE). "
                    "Do NOT call any more tools. Immediately output your final JSON answer using the evidence already collected."
                )
            self.tracker.record_tool_call()
            self.tc_seq += 1
            tc_id = f"TC-{self.investigation.id}-{self.tc_seq}"
            seq_num = self.tc_seq
            ev_start = self.ev_counter

        out, duration_ms = dispatch_tool(
            tool_name=tool_name,
            arguments=arguments,
            investigation_id=self.investigation.id,
            bundle_dir=self.bundle_dir,
            tool_call_id=tc_id,
            evidence_counter_start=ev_start,
            simulated=True,
        )
        with self._lock:
            self.ev_counter += len(out.evidence)

        ev_ids: list[str] = []
        blocks: list[str] = []
        for ev in out.evidence:
            self.all_evidence[ev.id] = ev
            self.repo.add_evidence(ev)
            ev_ids.append(ev.id)
            self.evidence_by_agent.setdefault(agent_name, []).append(ev.id)
            self.emit(
                "EVIDENCE_ADDED",
                f"[{agent_name}] Recorded {ev.id} ({ev.source_type})",
                {
                    "agent_name": agent_name,
                    "evidence_id": ev.id,
                    "source_type": ev.source_type,
                    "trust_flags": [f.flag_type for f in ev.trust_flags],
                },
            )
            blocks.append(
                isolate_untrusted_data(
                    ev.source_type,
                    f"source_reference={ev.source_reference} event_timestamp={ev.event_timestamp}\n{ev.redacted_content[:1100]}",
                    ev.id,
                )
            )

        self.tools_called_by_agent.setdefault(agent_name, []).append(tool_name)
        tc = ToolCall(
            id=tc_id,
            investigation_id=self.investigation.id,
            sequence=seq_num,
            tool_name=tool_name,
            arguments=arguments,
            reason=f"Selected by CrewAI agent '{agent_name}'",
            result_summary=out.summary,
            evidence_ids=ev_ids,
            duration_ms=duration_ms,
            status=out.status,
        )
        self.repo.add_tool_call(tc)
        self.investigation.budget_usage = self.tracker.usage.model_copy()
        self.repo.update_investigation(self.investigation)
        self.emit(
            "TOOL_CALL",
            f"[{agent_name}] #{tc.sequence} {tool_name}: {out.summary}",
            {
                "agent_name": agent_name,
                "tool_call_id": tc.id,
                "tool_name": tool_name,
                "status": out.status.value,
                "evidence_ids": ev_ids,
            },
        )
        result_text = f"Status: {out.status.value} | Summary: {out.summary}\n" + "\n".join(blocks)
        with self._lock:
            self._executed_calls[call_key] = result_text
        return result_text


_RUNTIMES: dict[str, "SharedToolRuntime"] = {}


def build_crewai_tools(
    tool_names: list[str],
    runtime: SharedToolRuntime,
    agent_name: str,
) -> list[BaseTool]:
    """Wrap allowlisted read-only Python tools as CrewAI BaseTool instances."""
    rid = f"{runtime.investigation.id}:{id(runtime)}"
    _RUNTIMES[rid] = runtime

    tools: list[BaseTool] = []
    for name in tool_names:
        spec = TOOL_ALLOWLIST[name]

        class _WrappedTool(BaseTool):
            name: str = spec.name
            description: str = spec.description
            args_schema: Type[BaseModel] = spec.input_model
            runtime_id: str = rid
            agent_label: str = agent_name
            tool_label: str = spec.name

            def _run(self, **kwargs: Any) -> str:
                rt = _RUNTIMES[self.runtime_id]
                return rt.execute_for_agent(self.agent_label, self.tool_label, kwargs)

        _WrappedTool.__name__ = f"CrewTool_{name}"
        tools.append(_WrappedTool())
    return tools
