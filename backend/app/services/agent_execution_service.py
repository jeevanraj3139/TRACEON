from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from app.agents import build_crewai_nim_llm
from app.config import Settings
from app.flows import IncidentInvestigationFlow
from app.models import (
    BudgetConfig,
    DiagnosticReport,
    Incident,
    Investigation,
    InvestigationState,
    TraceEvent,
)
from app.safety import BudgetTracker
from app.storage import Repository


class AgentExecutionService:
    """Executes the 3-agent CrewAI Flow (OBSERVE & DETECT -> INVESTIGATE <-> DIAGNOSE)."""

    def __init__(
        self,
        repo: Repository,
        settings: Settings,
        event_callback: Callable[[TraceEvent], None] | None = None,
        crew_executor: Callable[[Any, Any], Any] | None = None,
    ) -> None:
        self.repo = repo
        self.settings = settings
        self.event_callback = event_callback
        self._crew_executor = crew_executor

    def create_investigation_record(
        self,
        incident: Incident,
        budget_config: BudgetConfig | None = None,
        investigation_id: str | None = None,
    ) -> Investigation:
        bcfg = budget_config or BudgetConfig()
        inv_id = investigation_id or f"INV-{uuid.uuid4().hex[:8].upper()}"
        cfg_hash = hashlib.sha256(
            json.dumps(
                {"model": self.settings.llm_model, "orchestrator": "crewai_flow", "budget": bcfg.model_dump()},
                sort_keys=True,
            ).encode("utf-8")
        ).hexdigest()[:12]

        inv = Investigation(
            id=inv_id,
            incident_id=incident.id,
            bundle_id=incident.bundle_id,
            bundle_hash=incident.bundle_hash,
            state=InvestigationState.INTAKE,
            budget_config=bcfg,
            model_name=self.settings.llm_model,
            prompt_version="crewai-v1.0",
            config_hash=cfg_hash,
            replay_mode=False,
        )
        self.repo.create_investigation(inv)
        return inv

    def run_flow(
        self,
        incident: Incident,
        budget_config: BudgetConfig | None = None,
        investigation_id: str | None = None,
        existing_investigation: Investigation | None = None,
    ) -> DiagnosticReport | None:
        llm = build_crewai_nim_llm(self.settings)
        inv = existing_investigation or self.create_investigation_record(incident, budget_config, investigation_id)
        inv_id = inv.id
        bcfg = inv.budget_config

        tracker = BudgetTracker(bcfg)
        flow = IncidentInvestigationFlow(
            incident=incident,
            investigation=inv,
            llm=llm,
            repo=self.repo,
            bundles_root=self.settings.bundles_root,
            tracker=tracker,
            event_callback=self.event_callback,
            crew_executor=self._crew_executor,
        )
        try:
            flow.kickoff()
            return self.repo.get_report(inv_id)
        except Exception as exc:
            inv.state = InvestigationState.FAILED
            inv.error_message = str(exc)
            inv.updated_at = datetime.now(timezone.utc)
            self.repo.update_investigation(inv)
            raise
