from __future__ import annotations

import hashlib
import importlib.metadata
import json
import sys
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse

from app.api.deps import AppContainer, get_container

submission_router = APIRouter(prefix="/api")

# Strict allowlist of public submission artifacts — prevents arbitrary file access & path traversal.
_SUBMISSION_DOCS: dict[str, tuple[str, str, str]] = {
    "readme": ("README.md", "README.md", "text/markdown"),
    "design-doc-md": ("DESIGN_DOC.md", "DESIGN_DOC.md", "text/markdown"),
    "design-doc-pdf": ("docs/TRACEON_DESIGN_DOCUMENT.pdf", "TRACEON_DESIGN_DOCUMENT.pdf", "application/pdf"),
    "usage-declaration": ("USAGE_DECLARATION.md", "USAGE_DECLARATION.md", "text/markdown"),
    "live-demo-guide": ("LIVE_DEMO_GUIDE.md", "LIVE_DEMO_GUIDE.md", "text/markdown"),
    "evaluation-report": ("LEVEL2_EVALUATION_REPORT.md", "LEVEL2_EVALUATION_REPORT.md", "text/markdown"),
    "safety-report": ("SAFETY_VERIFICATION_REPORT.md", "SAFETY_VERIFICATION_REPORT.md", "text/markdown"),
    "example-package-json": ("EXAMPLE_APPROVAL_PACKAGE.json", "EXAMPLE_APPROVAL_PACKAGE.json", "application/json"),
    "example-package-md": ("EXAMPLE_APPROVAL_PACKAGE.md", "EXAMPLE_APPROVAL_PACKAGE.md", "text/markdown"),
    "third-party-notices": ("THIRD_PARTY_NOTICES.md", "THIRD_PARTY_NOTICES.md", "text/markdown"),
    "compliance-report": ("HACKATHON_COMPLIANCE_REPORT.md", "HACKATHON_COMPLIANCE_REPORT.md", "text/markdown"),
    "checklist": ("FINAL_SUBMISSION_CHECKLIST.md", "FINAL_SUBMISSION_CHECKLIST.md", "text/markdown"),
}


def _repo_root() -> Path:
    # Works both inside Docker (/app) and locally (repo root)
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / "README.md").exists():
            return parent
    return Path.cwd()


def _safe_pkg_version(name: str) -> str:
    try:
        return importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        return "not-installed"


def _prompt_hashes() -> dict[str, str]:
    tasks_dir = Path(__file__).resolve().parent.parent / "tasks"
    hashes: dict[str, str] = {}
    if tasks_dir.exists():
        for p in sorted(tasks_dir.glob("*_task.py")):
            hashes[p.name] = hashlib.sha256(p.read_bytes()).hexdigest()[:16]
    return hashes


@submission_router.get("/submission/docs")
def list_submission_docs() -> list[dict[str, Any]]:
    root = _repo_root()
    out: list[dict[str, Any]] = []
    for doc_id, (rel_path, filename, media_type) in _SUBMISSION_DOCS.items():
        full = (root / rel_path).resolve()
        # Ensure resolved path remains inside repo root
        try:
            full.relative_to(root.resolve())
        except ValueError:
            continue
        exists = full.is_file()
        out.append(
            {
                "id": doc_id,
                "filename": filename,
                "path": rel_path,
                "media_type": media_type,
                "available": exists,
                "size_bytes": full.stat().st_size if exists else 0,
            }
        )
    return out


@submission_router.get("/submission/docs/{doc_id}")
def get_submission_doc(doc_id: str):
    if doc_id not in _SUBMISSION_DOCS:
        raise HTTPException(status_code=404, detail="Submission artifact not found in allowlist.")
    rel_path, filename, media_type = _SUBMISSION_DOCS[doc_id]
    root = _repo_root().resolve()
    full = (root / rel_path).resolve()
    try:
        full.relative_to(root)
    except ValueError as exc:
        raise HTTPException(status_code=403, detail="Invalid artifact path.") from exc
    if not full.is_file():
        raise HTTPException(status_code=404, detail=f"Artifact '{filename}' is not yet available.")
    return FileResponse(path=str(full), filename=filename, media_type=media_type)


@submission_router.get("/submission/usage-summary")
def get_usage_summary(c: AppContainer = Depends(get_container)) -> dict[str, Any]:
    invs = c.repo.list_investigations(limit=500)
    total_tokens = 0
    total_tool_calls = 0
    total_llm_calls = 0
    total_elapsed = 0.0
    total_retries = 0
    live_count = 0
    replay_count = 0
    stage_totals: dict[str, int] = {}
    models_used: set[str] = set()

    for inv in invs:
        u = inv.budget_usage
        total_tokens += u.tokens
        total_tool_calls += u.tool_calls
        total_llm_calls += u.llm_calls
        total_elapsed += u.elapsed_seconds
        for k, v in (u.stage_tokens or {}).items():
            stage_totals[k] = stage_totals.get(k, 0) + v
        if inv.replay_mode:
            replay_count += 1
        else:
            live_count += 1
        if inv.model_name:
            models_used.add(inv.model_name)
        events = c.repo.list_trace_events(inv.id)
        total_retries += sum(1 for e in events if e.event_type == "LLM_RETRY")

    return {
        "provider": "NVIDIA NIM (OpenAI-compatible API)",
        "configured_model": c.settings.llm_model,
        "models_used": sorted(models_used),
        "replay_mode_default": c.settings.traceon_replay_mode,
        "llm_configured": c.settings.is_llm_configured,
        "temperature": c.settings.llm_temperature,
        "context_window": c.settings.llm_context_window,
        "max_output_tokens": c.settings.llm_max_output_tokens,
        "budgets": {
            "max_tool_calls": c.settings.budget_max_tool_calls,
            "max_llm_calls": c.settings.budget_max_llm_calls,
            "max_tokens": c.settings.budget_max_tokens,
            "diagnose_reserve_tokens": c.settings.budget_diagnose_reserve_tokens,
            "recommend_reserve_tokens": c.settings.budget_recommend_reserve_tokens,
            "max_seconds": c.settings.budget_max_seconds,
        },
        "runtime_versions": {
            "python": sys.version.split()[0],
            "crewai": _safe_pkg_version("crewai"),
            "fastapi": _safe_pkg_version("fastapi"),
            "pydantic": _safe_pkg_version("pydantic"),
            "networkx": _safe_pkg_version("networkx"),
            "httpx": _safe_pkg_version("httpx"),
            "uvicorn": _safe_pkg_version("uvicorn"),
        },
        "prompt_hashes_sha256_16": _prompt_hashes(),
        "aggregate_usage": {
            "total_investigations": len(invs),
            "live_investigations": live_count,
            "replay_investigations": replay_count,
            "total_tokens": total_tokens,
            "stage_tokens": stage_totals,
            "total_llm_calls": total_llm_calls,
            "total_tool_calls": total_tool_calls,
            "total_retries": total_retries,
            "total_elapsed_seconds": round(total_elapsed, 2),
        },
        "token_breakdown_note": (
            "Cumulative total tokens are reported from CrewAI usage metrics per stage. "
            "Separate prompt vs completion token splits are not exposed by CrewAI's cumulative summary."
        ),
        "external_services": ["NVIDIA NIM (https://integrate.api.nvidia.com/v1)"],
        "secrets_included": False,
    }


@submission_router.get("/investigations/{investigation_id}/trace/export")
def export_investigation_trace(
    investigation_id: str,
    fmt: str = Query(default="json", alias="format", pattern="^(json|markdown)$"),
    c: AppContainer = Depends(get_container),
):
    inv = c.repo.get_investigation(investigation_id)
    if not inv:
        raise HTTPException(status_code=404, detail="Investigation not found.")

    agents = c.repo.list_agent_executions(investigation_id)
    hyps = c.repo.list_hypotheses(investigation_id)
    tool_calls = c.repo.list_tool_calls(investigation_id)
    events = c.repo.list_trace_events(investigation_id)
    evidence = c.repo.list_evidence(investigation_id)
    report = c.repo.get_report(investigation_id)
    pkg = c.repo.get_latest_approval_package(investigation_id)
    reviews = c.repo.list_human_reviews(investigation_id)

    payload: dict[str, Any] = {
        "investigation_id": inv.id,
        "incident_id": inv.incident_id,
        "bundle_id": inv.bundle_id,
        "bundle_hash": inv.bundle_hash,
        "state": inv.state.value,
        "verdict": inv.verdict.value if inv.verdict else None,
        "severity": inv.severity.value if inv.severity else None,
        "model_name": inv.model_name,
        "prompt_version": inv.prompt_version,
        "replay_mode": inv.replay_mode,
        "budget_usage": inv.budget_usage.model_dump(mode="json"),
        "retries": [e.model_dump(mode="json") for e in events if e.event_type == "LLM_RETRY"],
        "agents": [
            {
                "agent_name": a.agent_name,
                "cycle": a.cycle,
                "status": a.status,
                "task": a.current_task,
                "tools_called": a.tools_called,
                "evidence_discovered": a.evidence_discovered,
                "output_summary": a.output_summary,
                "started_at": a.started_at.isoformat() if a.started_at else None,
                "completed_at": a.completed_at.isoformat() if a.completed_at else None,
                "error_message": a.error_message,
            }
            for a in agents
        ],
        "hypotheses": [
            {
                "id": h.id,
                "statement": h.statement,
                "failure_class": h.failure_class.value,
                "status": h.status.value,
                "score": h.score,
                "supporting_evidence_ids": h.supporting_evidence_ids,
                "contradicting_evidence_ids": h.contradicting_evidence_ids,
            }
            for h in hyps
        ],
        "tool_calls": [tc.model_dump(mode="json") for tc in tool_calls],
        "evidence_index": [
            {
                "id": e.id,
                "source_type": e.source_type,
                "source_reference": e.source_reference,
                "event_timestamp": e.event_timestamp,
                "content_hash": e.content_hash,
                "trust_flags": [f.flag_type for f in e.trust_flags],
            }
            for e in evidence
        ],
        "events": [e.model_dump(mode="json") for e in events],
        "verification": {
            "root_causes": [rc.model_dump(mode="json") for rc in report.root_causes] if report else [],
            "missing_evidence": [m.model_dump(mode="json") for m in report.missing_evidence] if report else [],
            "remediation_verification": (
                pkg.recommendation.verification.model_dump(mode="json") if pkg else None
            ),
        },
        "human_reviews": [r.model_dump(mode="json") for r in reviews],
        "approval_decisions": [d.model_dump(mode="json") for d in pkg.human_decisions] if pkg else [],
        "privacy_note": "No hidden model chain-of-thought or unredacted credentials are included.",
        "execution_allowed": False,
        "changes_applied": False,
    }

    if fmt == "json":
        return JSONResponse(
            content=payload,
            headers={"Content-Disposition": f'attachment; filename="{investigation_id}-trace.json"'},
        )

    lines = [
        f"# TRACEON Auditable Reasoning Trace — {investigation_id}",
        "",
        f"- **Incident:** `{inv.incident_id}` | **Bundle:** `{inv.bundle_id}`",
        f"- **State:** `{inv.state.value}` | **Verdict:** `{inv.verdict.value if inv.verdict else 'PENDING'}` | **Severity:** `{inv.severity.value if inv.severity else 'NONE'}`",
        f"- **Model:** `{inv.model_name}` | **Tokens:** `{inv.budget_usage.tokens}` | **Tool Calls:** `{inv.budget_usage.tool_calls}` | **Replay:** `{inv.replay_mode}`",
        f"- **Privacy:** {payload['privacy_note']}",
        "",
        "## Agent Execution Timeline",
    ]
    for a in payload["agents"]:
        lines.append(
            f"- **{a['agent_name']} (cycle {a['cycle']})** — `{a['status']}` | tools: `{', '.join(a['tools_called']) or 'none'}` | summary: {a['output_summary']}"
        )
    lines.append("\n## Hypotheses")
    for h in payload["hypotheses"]:
        lines.append(f"- **{h['id']}** (`{h['status']}`, score `{h['score']:.2f}`): {h['statement']}")
    lines.append("\n## Tool Dispatches")
    for tc in payload["tool_calls"]:
        lines.append(f"- **#{tc['sequence']} `{tc['tool_name']}`** ({tc['duration_ms']}ms, `{tc['status']}`): {tc['result_summary']}")
    lines.append("\n## Evidence Index")
    for e in payload["evidence_index"]:
        lines.append(f"- **`{e['id']}`** ({e['source_type']} @ `{e['source_reference']}`, sha256:`{e['content_hash'][:12]}`)")
    if payload["approval_decisions"]:
        lines.append("\n## Human Approval Decisions")
        for d in payload["approval_decisions"]:
            lines.append(f"- **`{d['decision']}`** → `{d['resulting_state']}` by `{d['reviewer']}` (changes_applied=`false`)")
    return PlainTextResponse(
        "\n".join(lines) + "\n",
        media_type="text/markdown",
        headers={"Content-Disposition": f'attachment; filename="{investigation_id}-trace.md"'},
    )
