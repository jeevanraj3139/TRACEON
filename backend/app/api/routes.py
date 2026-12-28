from __future__ import annotations

import asyncio
import io
import json
import shutil
import stat
import threading
import uuid
import zipfile
from pathlib import Path
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends, File, Header, HTTPException, Query, UploadFile
from fastapi.responses import PlainTextResponse, StreamingResponse
from pydantic import BaseModel, Field

from app.agent.orchestrator import InvestigationOrchestrator
from app.agent.report import build_investigation_graph, render_report_markdown
from app.api.deps import AppContainer, get_container
from app.config import resolve_bundle_dir
from app.llm import LLMConfigurationError
from app.models import (
    AgentExecution,
    ApprovalDecision,
    ApprovalDecisionCreate,
    ApprovalDecisionRecord,
    ApprovalPackage,
    BudgetConfig,
    DiagnosticReport,
    EvaluationReport,
    Evidence,
    HumanReview,
    HumanReviewCreate,
    Hypothesis,
    Incident,
    IncidentCreate,
    Investigation,
    InvestigationGraph,
    InvestigationState,
    RemediationRecommendation,
    ScenarioGenerateRequest,
    ScenarioInfo,
    ToolCall,
    TraceEvent,
)
from simulator.fault_injectors import FAULT_INJECTORS
from simulator.generator import generate_scenario
from simulator.platform import compute_bundle_hash

router = APIRouter(prefix="/api")

MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB
_eval_lock = threading.Lock()


class InvestigationStartRequest(BaseModel):
    incident_id: str
    budget_config: BudgetConfig | None = None
    replay_mode: bool | None = None


class EvaluationRunRequest(BaseModel):
    repeats: int = Field(default=3, ge=1, le=5)
    replay_mode: bool = True


@router.get("/health")
def health(c: AppContainer = Depends(get_container)) -> dict[str, Any]:
    return {
        "status": "ok",
        "model": c.settings.llm_model,
        "llm_configured": c.settings.is_llm_configured,
        "replay_mode_default": c.settings.traceon_replay_mode,
        "bundles_dir": str(c.settings.bundles_root),
    }


@router.get("/health/llm")
def verify_llm_connectivity(c: AppContainer = Depends(get_container)) -> dict[str, Any]:
    """Perform a small, real authenticated check against NVIDIA NIM without leaking credentials."""
    if not c.settings.is_llm_configured:
        return {
            "status": "KEY_MISSING",
            "model": c.settings.llm_model,
            "key_configured": False,
            "auth_ok": False,
            "request_ok": False,
            "replay_mode_default": c.settings.traceon_replay_mode,
            "detail": "NVIDIA NIM API key is missing. Add LLM_API_KEY to the project-root .env file and restart the backend.",
        }

    import httpx

    url = f"{c.settings.llm_base_url.rstrip('/')}/chat/completions"
    headers = {"Authorization": f"Bearer {c.settings.llm_api_key}", "Content-Type": "application/json"}
    payload = {
        "model": c.settings.llm_model,
        "messages": [{"role": "user", "content": "Reply with OK."}],
        "max_tokens": 8,
        "temperature": 0,
    }
    try:
        resp = httpx.post(url, headers=headers, json=payload, timeout=20.0)
        if resp.status_code in (401, 403):
            return {
                "status": "AUTH_FAILED",
                "model": c.settings.llm_model,
                "key_configured": True,
                "auth_ok": False,
                "request_ok": False,
                "replay_mode_default": c.settings.traceon_replay_mode,
                "detail": f"NVIDIA NIM authentication failed (HTTP {resp.status_code}). Check your LLM_API_KEY.",
            }
        resp.raise_for_status()
        return {
            "status": "VERIFIED",
            "model": c.settings.llm_model,
            "key_configured": True,
            "auth_ok": True,
            "request_ok": True,
            "replay_mode_default": c.settings.traceon_replay_mode,
            "detail": "NVIDIA NIM authentication and chat completion succeeded.",
        }
    except Exception as exc:
        return {
            "status": "ERROR",
            "model": c.settings.llm_model,
            "key_configured": True,
            "auth_ok": False,
            "request_ok": False,
            "replay_mode_default": c.settings.traceon_replay_mode,
            "detail": f"NVIDIA NIM request failed: {type(exc).__name__}",
        }


@router.get("/overview")
def get_overview(c: AppContainer = Depends(get_container)) -> dict[str, Any]:
    incidents = c.repo.list_incidents(limit=200)
    investigations = c.repo.list_investigations(limit=200)
    by_severity: dict[str, int] = {}
    by_verdict: dict[str, int] = {}
    total_tokens = 0
    durations: list[float] = []

    for inv in investigations:
        if inv.severity:
            by_severity[inv.severity.value] = by_severity.get(inv.severity.value, 0) + 1
        if inv.verdict:
            by_verdict[inv.verdict.value] = by_verdict.get(inv.verdict.value, 0) + 1
        total_tokens += inv.budget_usage.tokens
        if inv.budget_usage.elapsed_seconds > 0:
            durations.append(inv.budget_usage.elapsed_seconds)

    all_pkgs = c.repo.list_all_approval_packages(limit=200)
    pending_approvals = sum(1 for p in all_pkgs if p.status == "AWAITING_HUMAN_APPROVAL")
    approved_pkgs = sum(1 for p in all_pkgs if p.status == "APPROVED_NO_EXECUTION")
    rejected_pkgs = sum(1 for p in all_pkgs if p.status == "REJECTED")

    return {
        "incident_count": len(incidents),
        "investigation_count": len(investigations),
        "by_severity": by_severity,
        "by_verdict": by_verdict,
        "total_tokens": total_tokens,
        "avg_duration_seconds": round(sum(durations) / len(durations), 2) if durations else 0.0,
        "recommendations_count": len(all_pkgs),
        "pending_approvals_count": pending_approvals,
        "approved_packages_count": approved_pkgs,
        "rejected_packages_count": rejected_pkgs,
        "recent_investigations": [inv.model_dump(mode="json") for inv in investigations[:10]],
    }


# ---- Scenarios ----
@router.get("/scenarios", response_model=list[ScenarioInfo])
def list_scenarios(c: AppContainer = Depends(get_container)) -> list[ScenarioInfo]:
    seen: set[str] = set()
    out: list[ScenarioInfo] = []
    for root in (c.settings.bundles_root, c.settings.uploads_root):
        if not root.exists():
            continue
        for p in sorted(root.iterdir()):
            if p.name.startswith("."):
                continue
            manifest_file = p / "manifest.json"
            if p.is_dir() and manifest_file.exists():
                m = json.loads(manifest_file.read_text(encoding="utf-8"))
                info = ScenarioInfo(**m)
                if info.bundle_id not in seen:
                    seen.add(info.bundle_id)
                    out.append(info)
    return out


@router.get("/scenarios/fault-types")
def list_fault_types() -> list[str]:
    return sorted(FAULT_INJECTORS.keys())


@router.post("/scenarios/generate")
def generate_new_scenario(req: ScenarioGenerateRequest, c: AppContainer = Depends(get_container)) -> dict[str, Any]:
    if req.fault_type not in FAULT_INJECTORS:
        raise HTTPException(status_code=400, detail=f"Unknown fault_type '{req.fault_type}'")
    gt_dir = Path("evaluation/ground_truth")
    try:
        return generate_scenario(
            fault_type=req.fault_type,
            seed=req.seed,
            bundles_dir=c.settings.bundles_root,
            ground_truth_dir=gt_dir,
            bundle_id=req.bundle_id,
        )
    except OSError:
        c.settings.uploads_root.mkdir(parents=True, exist_ok=True)
        return generate_scenario(
            fault_type=req.fault_type,
            seed=req.seed,
            bundles_dir=c.settings.uploads_root,
            ground_truth_dir=gt_dir,
            bundle_id=req.bundle_id,
        )


@router.post("/scenarios/upload")
async def upload_bundle(file: UploadFile = File(...), c: AppContainer = Depends(get_container)) -> dict[str, Any]:
    raw = await file.read()
    if len(raw) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Uploaded bundle exceeds 10 MB limit.")

    try:
        zf = zipfile.ZipFile(io.BytesIO(raw))
    except zipfile.BadZipFile as exc:
        raise HTTPException(status_code=400, detail="Uploaded file must be a valid .zip archive.") from exc

    max_uncompressed = 50 * 1024 * 1024
    total_uncompressed = 0
    for member in zf.infolist():
        name = member.filename
        if name.startswith("/") or name.startswith("\\") or ".." in Path(name).parts or ":" in name:
            raise HTTPException(status_code=400, detail=f"Path traversal detected in archive member: {name}")
        if stat.S_ISLNK(member.external_attr >> 16):
            raise HTTPException(status_code=400, detail=f"Symlink entries are not allowed in archive: {name}")
        total_uncompressed += member.file_size
        if total_uncompressed > max_uncompressed:
            raise HTTPException(status_code=413, detail="Uncompressed archive exceeds 50 MB safety limit.")

    if "manifest.json" not in zf.namelist():
        raise HTTPException(status_code=400, detail="Bundle archive must contain manifest.json at root.")

    try:
        manifest_data = json.loads(zf.read("manifest.json").decode("utf-8"))
        info = ScenarioInfo(**manifest_data)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid manifest.json: {exc}") from exc

    safe_bid = Path(info.bundle_id).name
    if safe_bid != info.bundle_id or ".." in safe_bid or not safe_bid or safe_bid.startswith("."):
        raise HTTPException(status_code=400, detail="Invalid bundle_id in manifest.json")

    ro_existing = (c.settings.bundles_root / safe_bid).resolve()
    if ro_existing.exists():
        raise HTTPException(
            status_code=409,
            detail=f"Bundle '{safe_bid}' already exists in read-only evidence store. Use a new bundle_id.",
        )

    uploads_root = c.settings.uploads_root
    staging_dir = (uploads_root / ".staging" / uuid.uuid4().hex).resolve()
    target_dir = (uploads_root / safe_bid).resolve()
    staging_dir.mkdir(parents=True, exist_ok=True)
    try:
        for member in zf.infolist():
            if member.is_dir():
                continue
            rel = Path(*Path(member.filename.replace("\\", "/")).parts)
            dest = (staging_dir / rel).resolve()
            dest.relative_to(staging_dir)
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(zf.read(member.filename))

        bundle_hash = compute_bundle_hash(staging_dir)
        if target_dir.exists():
            shutil.rmtree(target_dir)
        shutil.move(str(staging_dir), str(target_dir))
    finally:
        if staging_dir.exists():
            shutil.rmtree(staging_dir, ignore_errors=True)

    return {"bundle_id": safe_bid, "bundle_hash": bundle_hash, "simulated": info.simulated}


# ---- Incidents ----
@router.get("/incidents", response_model=list[Incident])
def list_incidents(c: AppContainer = Depends(get_container)) -> list[Incident]:
    return c.repo.list_incidents()


@router.post("/incidents", response_model=Incident)
def create_incident(req: IncidentCreate, c: AppContainer = Depends(get_container)) -> Incident:
    bundle_dir = resolve_bundle_dir(c.settings.bundles_root, req.bundle_id, c.settings.uploads_root)
    if not bundle_dir.exists() or not (bundle_dir / "manifest.json").exists():
        raise HTTPException(status_code=404, detail=f"Bundle '{req.bundle_id}' not found.")
    inc = Incident(
        id=f"INC-{uuid.uuid4().hex[:8].upper()}",
        signal_title=req.signal_title,
        signal_source=req.signal_source,
        signal_payload=req.signal_payload,
        bundle_id=req.bundle_id,
        bundle_hash=compute_bundle_hash(bundle_dir),
    )
    return c.repo.create_incident(inc)


# ---- Investigations ----
@router.get("/investigations", response_model=list[Investigation])
def list_investigations(c: AppContainer = Depends(get_container)) -> list[Investigation]:
    return c.repo.list_investigations()


@router.post("/investigations", response_model=dict[str, str])
def start_investigation(req: InvestigationStartRequest, c: AppContainer = Depends(get_container)) -> dict[str, str]:
    inc = c.repo.get_incident(req.incident_id)
    if not inc:
        raise HTTPException(status_code=404, detail=f"Incident '{req.incident_id}' not found.")

    use_replay = c.settings.traceon_replay_mode if req.replay_mode is None else req.replay_mode
    inv_id = f"INV-{uuid.uuid4().hex[:8].upper()}"

    if use_replay:
        try:
            llm, is_replay = c.build_llm(inc.bundle_id, True)
        except LLMConfigurationError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        # Pre-create investigation synchronously so immediate GET/SSE polling never hits 404
        bcfg = req.budget_config or BudgetConfig()
        inv_record = Investigation(
            id=inv_id,
            incident_id=inc.id,
            bundle_id=inc.bundle_id,
            bundle_hash=inc.bundle_hash,
            state=InvestigationState.INTAKE,
            budget_config=bcfg,
            model_name=getattr(llm, "model_name", c.settings.llm_model),
            prompt_version="v1.0",
            replay_mode=is_replay,
            recording_id=inc.bundle_id,
        )
        c.repo.create_investigation(inv_record)

        def _run_replay() -> None:
            def _on_event(ev: TraceEvent) -> None:
                c.event_bus.publish(inv_id, ev)

            orch = InvestigationOrchestrator(
                repo=c.repo,
                llm=llm,
                bundles_root=c.settings.bundles_root,
                event_callback=_on_event,
            )
            try:
                orch.run_investigation(
                    incident=inc,
                    budget_config=bcfg,
                    replay_mode=is_replay,
                    recording_id=inc.bundle_id,
                    investigation_id=inv_id,
                    existing_investigation=inv_record,
                )
            except Exception as exc:
                inv = c.repo.get_investigation(inv_id)
                if inv:
                    inv.state = InvestigationState.FAILED
                    inv.error_message = str(exc)
                    c.repo.update_investigation(inv)
            finally:
                c.event_bus.publish(inv_id, None)

        threading.Thread(target=_run_replay, daemon=True).start()
        return {"investigation_id": inv_id, "status": "STARTED"}

    # Live CrewAI Flow execution (no silent ReplayLLM fallback)
    if not c.settings.is_llm_configured:
        raise HTTPException(
            status_code=400,
            detail="NVIDIA NIM API key is missing. Add LLM_API_KEY to the project-root .env file and restart the backend.",
        )

    def _on_event(ev: TraceEvent) -> None:
        c.event_bus.publish(inv_id, ev)

    from app.services import AgentExecutionService

    svc = AgentExecutionService(repo=c.repo, settings=c.settings, event_callback=_on_event)
    inv_record = svc.create_investigation_record(incident=inc, budget_config=req.budget_config, investigation_id=inv_id)

    def _run_crewai() -> None:
        try:
            rep = svc.run_flow(incident=inc, existing_investigation=inv_record)
            # Automatically advance to Level 02 RECOMMEND -> Approval Package -> AWAITING_HUMAN_APPROVAL
            if rep is not None and c.settings.is_llm_configured:
                from app.agents import build_crewai_nim_llm
                from app.services.level2_service import Level2RemediationService

                l2 = Level2RemediationService(
                    repo=c.repo,
                    llm=build_crewai_nim_llm(c.settings),
                    event_callback=_on_event,
                )
                l2.generate_package(inv_id)
        except Exception as exc:
            inv = c.repo.get_investigation(inv_id)
            if inv:
                inv.state = InvestigationState.FAILED
                inv.error_message = str(exc)
                c.repo.update_investigation(inv)
        finally:
            c.event_bus.publish(inv_id, None)

    threading.Thread(target=_run_crewai, daemon=True).start()
    return {"investigation_id": inv_id, "status": "STARTED"}


@router.get("/investigations/{investigation_id}", response_model=Investigation)
def get_investigation(investigation_id: str, c: AppContainer = Depends(get_container)) -> Investigation:
    inv = c.repo.get_investigation(investigation_id)
    if not inv:
        raise HTTPException(status_code=404, detail="Investigation not found.")
    return inv


@router.get("/investigations/{investigation_id}/evidence", response_model=list[Evidence])
def get_investigation_evidence(investigation_id: str, c: AppContainer = Depends(get_container)) -> list[Evidence]:
    return c.repo.list_evidence(investigation_id)


@router.get("/investigations/{investigation_id}/hypotheses", response_model=list[Hypothesis])
def get_investigation_hypotheses(investigation_id: str, c: AppContainer = Depends(get_container)) -> list[Hypothesis]:
    return c.repo.list_hypotheses(investigation_id)


@router.get("/investigations/{investigation_id}/trace", response_model=dict[str, Any])
def get_investigation_trace(investigation_id: str, c: AppContainer = Depends(get_container)) -> dict[str, Any]:
    return {
        "tool_calls": [tc.model_dump(mode="json") for tc in c.repo.list_tool_calls(investigation_id)],
        "events": [ev.model_dump(mode="json") for ev in c.repo.list_trace_events(investigation_id)],
    }


@router.get("/investigations/{investigation_id}/agents", response_model=list[AgentExecution])
def get_investigation_agents(investigation_id: str, c: AppContainer = Depends(get_container)) -> list[AgentExecution]:
    return c.repo.list_agent_executions(investigation_id)


@router.get("/investigations/{investigation_id}/graph", response_model=InvestigationGraph)
def get_investigation_graph(investigation_id: str, c: AppContainer = Depends(get_container)) -> InvestigationGraph:
    inv = c.repo.get_investigation(investigation_id)
    if not inv:
        raise HTTPException(status_code=404, detail="Investigation not found.")
    report = c.repo.get_report(investigation_id)
    bundle_dir = resolve_bundle_dir(c.settings.bundles_root, inv.bundle_id, c.settings.uploads_root)
    return build_investigation_graph(investigation_id, bundle_dir, report, inv.first_affected_component)


@router.get("/investigations/{investigation_id}/report", response_model=DiagnosticReport)
def get_investigation_report(investigation_id: str, c: AppContainer = Depends(get_container)) -> DiagnosticReport:
    rep = c.repo.get_report(investigation_id)
    if not rep:
        raise HTTPException(status_code=404, detail="Report not yet generated.")
    return rep


@router.get("/investigations/{investigation_id}/report/markdown")
def get_investigation_report_markdown(investigation_id: str, c: AppContainer = Depends(get_container)) -> PlainTextResponse:
    rep = c.repo.get_report(investigation_id)
    if not rep:
        raise HTTPException(status_code=404, detail="Report not yet generated.")
    return PlainTextResponse(render_report_markdown(rep), media_type="text/markdown")


@router.post("/investigations/{investigation_id}/review", response_model=HumanReview)
def submit_human_review(
    investigation_id: str,
    req: HumanReviewCreate,
    c: AppContainer = Depends(get_container),
) -> HumanReview:
    inv = c.repo.get_investigation(investigation_id)
    if not inv:
        raise HTTPException(status_code=404, detail="Investigation not found.")
    review = HumanReview(
        id=f"REV-{uuid.uuid4().hex[:8].upper()}",
        investigation_id=investigation_id,
        decision=req.decision,
        reviewer=req.reviewer,
        note=req.note,
    )
    c.repo.add_human_review(review)
    # Level 01: recording a human review changes NOTHING in the simulated platform.
    return review


@router.get("/investigations/{investigation_id}/reviews", response_model=list[HumanReview])
def list_human_reviews(investigation_id: str, c: AppContainer = Depends(get_container)) -> list[HumanReview]:
    return c.repo.list_human_reviews(investigation_id)


# ---- Level 02: Remediation Recommendations & Approval Package ----
class Level2GenerateRequest(BaseModel):
    reviewer_feedback: str = Field(default="", max_length=2000)


@router.post("/investigations/{investigation_id}/level2/generate", response_model=ApprovalPackage)
def generate_level2_package(
    investigation_id: str,
    req: Level2GenerateRequest | None = None,
    c: AppContainer = Depends(get_container),
) -> ApprovalPackage:
    inv = c.repo.get_investigation(investigation_id)
    if not inv:
        raise HTTPException(status_code=404, detail="Investigation not found.")
    report = c.repo.get_report(investigation_id)
    if not report:
        raise HTTPException(status_code=400, detail="Level 01 diagnostic report is required before generating Level 02 package.")
    if not c.settings.is_llm_configured and report.verdict.value in ("CONFIRMED", "PROBABLE"):
        raise HTTPException(
            status_code=400,
            detail="NVIDIA NIM API key is missing. Add LLM_API_KEY to .env to run the RECOMMEND agent.",
        )

    from app.agents import build_crewai_nim_llm
    from app.services.level2_service import Level2RemediationService

    def _on_event(ev: TraceEvent) -> None:
        c.event_bus.publish(investigation_id, ev)

    llm = build_crewai_nim_llm(c.settings) if c.settings.is_llm_configured else None
    l2 = Level2RemediationService(repo=c.repo, llm=llm, event_callback=_on_event)
    try:
        return l2.generate_package(investigation_id, reviewer_feedback=(req.reviewer_feedback if req else ""))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Level 02 generation failed: {exc}") from exc


@router.get("/investigations/{investigation_id}/recommendations", response_model=list[RemediationRecommendation])
def list_investigation_recommendations(
    investigation_id: str,
    c: AppContainer = Depends(get_container),
) -> list[RemediationRecommendation]:
    return c.repo.list_recommendations(investigation_id)


@router.get("/investigations/{investigation_id}/approval-package", response_model=ApprovalPackage)
def get_latest_approval_package_endpoint(
    investigation_id: str,
    c: AppContainer = Depends(get_container),
) -> ApprovalPackage:
    pkg = c.repo.get_latest_approval_package(investigation_id)
    if not pkg:
        raise HTTPException(status_code=404, detail="Approval package not yet generated for this investigation.")
    return pkg


@router.get("/investigations/{investigation_id}/approval-packages", response_model=list[ApprovalPackage])
def list_investigation_approval_packages(
    investigation_id: str,
    c: AppContainer = Depends(get_container),
) -> list[ApprovalPackage]:
    return c.repo.list_approval_packages(investigation_id)


@router.get("/investigations/{investigation_id}/approval-package/markdown")
def get_approval_package_markdown(
    investigation_id: str,
    c: AppContainer = Depends(get_container),
) -> PlainTextResponse:
    from app.services.approval_package_builder import render_approval_package_markdown

    pkg = c.repo.get_latest_approval_package(investigation_id)
    if not pkg:
        raise HTTPException(status_code=404, detail="Approval package not yet generated for this investigation.")
    return PlainTextResponse(render_approval_package_markdown(pkg), media_type="text/markdown")


@router.post("/investigations/{investigation_id}/approval", response_model=ApprovalDecisionRecord)
def submit_approval_decision(
    investigation_id: str,
    req: ApprovalDecisionCreate,
    c: AppContainer = Depends(get_container),
) -> ApprovalDecisionRecord:
    inv = c.repo.get_investigation(investigation_id)
    if not inv:
        raise HTTPException(status_code=404, detail="Investigation not found.")
    pkg = c.repo.get_latest_approval_package(investigation_id)
    if not pkg:
        raise HTTPException(status_code=404, detail="Approval package not yet generated for this investigation.")

    state_map = {
        ApprovalDecision.APPROVE: "APPROVED_NO_EXECUTION",
        ApprovalDecision.REJECT: "REJECTED",
        ApprovalDecision.SEND_BACK: "SEND_BACK",
    }
    resulting_state = state_map[req.decision]

    dec = ApprovalDecisionRecord(
        id=f"DEC-{uuid.uuid4().hex[:8].upper()}",
        package_id=pkg.package_id,
        investigation_id=investigation_id,
        decision=req.decision,
        resulting_state=resulting_state,
        reviewer=req.reviewer,
        comment=req.comment,
        changes_applied=False,
    )
    c.repo.add_approval_decision(dec)

    # Mandatory Level 02 safety boundary: NO decision ever executes remediation!
    inv.state = InvestigationState(resulting_state)
    c.repo.update_investigation(inv)

    ev = TraceEvent(
        id=f"TR-{investigation_id}-DEC-{uuid.uuid4().hex[:6]}",
        investigation_id=investigation_id,
        sequence=(c.repo.list_trace_events(investigation_id)[-1].sequence + 1)
        if c.repo.list_trace_events(investigation_id)
        else 1,
        event_type="HUMAN_DECISION_RECORDED",
        state=inv.state,
        message=f"Human decision recorded: {req.decision.value} -> {resulting_state} by {req.reviewer}. No changes applied.",
        payload={"decision": req.decision.value, "package_id": pkg.package_id, "changes_applied": False},
    )
    c.repo.add_trace_event(ev)
    c.event_bus.publish(investigation_id, ev)
    return dec


@router.get("/investigations/{investigation_id}/events")
async def stream_investigation_events(
    investigation_id: str,
    after_sequence: int = Query(default=0, ge=0),
    last_event_id: str | None = Header(default=None, alias="Last-Event-ID"),
    c: AppContainer = Depends(get_container),
) -> StreamingResponse:
    resume_seq = after_sequence
    if last_event_id and last_event_id.isdigit():
        resume_seq = max(resume_seq, int(last_event_id))

    async def event_generator():
        loop = asyncio.get_running_loop()
        q = c.event_bus.subscribe(investigation_id, loop)
        try:
            # 1. Replay any missed events from SQLite
            missed = c.repo.list_trace_events(investigation_id, after_sequence=resume_seq)
            last_sent = resume_seq
            for ev in missed:
                last_sent = max(last_sent, ev.sequence)
                yield f"id: {ev.sequence}\nevent: {ev.event_type}\ndata: {ev.model_dump_json()}\n\n"

            inv = c.repo.get_investigation(investigation_id)
            if inv and inv.state in (
                InvestigationState.AWAITING_HUMAN_REVIEW,
                InvestigationState.AWAITING_HUMAN_APPROVAL,
                InvestigationState.APPROVED_NO_EXECUTION,
                InvestigationState.REJECTED,
                InvestigationState.SEND_BACK,
                InvestigationState.FAILED,
            ):
                return

            # 2. Stream live events
            while True:
                try:
                    ev = await asyncio.wait_for(q.get(), timeout=15.0)
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
                    inv = c.repo.get_investigation(investigation_id)
                    if inv and inv.state in (
                        InvestigationState.AWAITING_HUMAN_REVIEW,
                        InvestigationState.AWAITING_HUMAN_APPROVAL,
                        InvestigationState.APPROVED_NO_EXECUTION,
                        InvestigationState.REJECTED,
                        InvestigationState.SEND_BACK,
                        InvestigationState.FAILED,
                    ):
                        break
                    continue

                if ev is None:
                    break
                if ev.sequence <= last_sent:
                    continue
                last_sent = ev.sequence
                yield f"id: {ev.sequence}\nevent: {ev.event_type}\ndata: {ev.model_dump_json()}\n\n"
        finally:
            c.event_bus.unsubscribe(investigation_id, q)

    return StreamingResponse(event_generator(), media_type="text/event-stream")


# ---- Evaluation ----
@router.get("/evaluation/results", response_model=list[EvaluationReport])
def get_evaluation_results(c: AppContainer = Depends(get_container)) -> list[EvaluationReport]:
    by_id: dict[str, EvaluationReport] = {}
    for rep in c.repo.list_evaluation_reports():
        by_id[rep.id] = rep

    results_dir = Path("evaluation/results")
    if results_dir.exists():
        for p in sorted(results_dir.glob("EVAL-*.json")):
            try:
                rep = EvaluationReport.model_validate_json(p.read_text(encoding="utf-8"))
                by_id.setdefault(rep.id, rep)
            except Exception:
                continue

    return sorted(by_id.values(), key=lambda r: r.created_at, reverse=True)


@router.post("/evaluation/run", response_model=EvaluationReport)
def run_evaluation_endpoint(req: EvaluationRunRequest, c: AppContainer = Depends(get_container)) -> EvaluationReport:
    if not req.replay_mode and not c.settings.is_llm_configured:
        raise HTTPException(
            status_code=400,
            detail="NVIDIA NIM API key is missing. Add LLM_API_KEY to the project-root .env file and restart the backend.",
        )

    if not _eval_lock.acquire(blocking=False):
        raise HTTPException(status_code=409, detail="An evaluation run is already in progress.")

    try:
        from evaluation.runner import run_evaluation_suite

        report = run_evaluation_suite(
            bundles_dir=c.settings.bundles_root,
            ground_truth_dir=Path("evaluation/ground_truth"),
            recordings_dir=c.settings.recordings_root,
            repeats=req.repeats,
            replay_mode=req.replay_mode,
            settings=c.settings,
        )
        c.repo.save_evaluation_report(report)
        return report
    except (LLMConfigurationError, FileNotFoundError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        _eval_lock.release()
