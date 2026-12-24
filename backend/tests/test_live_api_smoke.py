from __future__ import annotations

import os
import uuid
from pathlib import Path

import pytest

from app.agent.orchestrator import InvestigationOrchestrator
from app.config import get_settings
from app.llm import OpenAICompatibleLLMClient
from app.models import Incident
from app.storage import Database, Repository
from simulator.platform import compute_bundle_hash


def _has_live_key() -> bool:
    key = get_settings().llm_api_key
    return bool(key and key != "your_nvidia_nim_api_key_here")


@pytest.mark.skipif(
    not _has_live_key(),
    reason="Live LLM_API_KEY not set in environment or .env; skipping live NVIDIA NIM smoke test.",
)
def test_live_nim_api_smoke(tmp_path: Path) -> None:
    settings = get_settings()
    db = Database(tmp_path / "live.db")
    repo = Repository(db)
    bundle_dir = Path("data/bundles/bundle-sql-transform-101")
    inc = Incident(
        id=f"INC-LIVE-{uuid.uuid4().hex[:6]}",
        signal_title="Warehouse freshness SLA breach",
        signal_source="live_smoke_test",
        bundle_id="bundle-sql-transform-101",
        bundle_hash=compute_bundle_hash(bundle_dir),
    )
    repo.create_incident(inc)

    llm = OpenAICompatibleLLMClient(
        base_url=settings.llm_base_url,
        api_key=settings.llm_api_key,
        model=settings.llm_model,
        temperature=settings.llm_temperature,
    )
    orch = InvestigationOrchestrator(repo=repo, llm=llm, bundles_root=Path("data/bundles"))
    report = orch.run_investigation(inc)
    assert report.verdict is not None
