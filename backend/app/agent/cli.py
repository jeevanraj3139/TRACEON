from __future__ import annotations

import argparse
import uuid
from pathlib import Path

from app.agent.orchestrator import InvestigationOrchestrator
from app.agent.report import render_report_markdown
from app.config import get_settings
from app.llm import OpenAICompatibleLLMClient, ReplayLLMClient
from app.models import Incident
from app.storage import Database, Repository
from simulator.platform import compute_bundle_hash


def main() -> None:
    parser = argparse.ArgumentParser(description="Run a TRACEON Level-01 investigation from CLI.")
    parser.add_argument("--bundle-id", required=True, help="Bundle ID under data/bundles/")
    parser.add_argument("--signal-title", default="Automated alert from monitoring", help="Alert title")
    parser.add_argument("--replay", action="store_true", help="Use recorded replay JSON instead of live LLM API")
    args = parser.parse_args()

    settings = get_settings()
    db = Database(settings.db_path)
    repo = Repository(db)

    bundle_dir = settings.bundles_root / args.bundle_id
    if not bundle_dir.exists():
        raise SystemExit(f"Bundle not found: {bundle_dir}")

    if args.replay or settings.traceon_replay_mode:
        rec_path = settings.recordings_root / f"{args.bundle_id}.json"
        llm = ReplayLLMClient(rec_path)
    else:
        llm = OpenAICompatibleLLMClient(
            base_url=settings.llm_base_url,
            api_key=settings.llm_api_key,
            model=settings.llm_model,
            temperature=settings.llm_temperature,
        )

    inc = Incident(
        id=f"INC-{uuid.uuid4().hex[:8].upper()}",
        signal_title=args.signal_title,
        signal_source="cli_submission",
        bundle_id=args.bundle_id,
        bundle_hash=compute_bundle_hash(bundle_dir),
    )
    repo.create_incident(inc)

    orch = InvestigationOrchestrator(repo=repo, llm=llm, bundles_root=settings.bundles_root)
    report = orch.run_investigation(inc, replay_mode=(args.replay or settings.traceon_replay_mode))
    print(render_report_markdown(report))


if __name__ == "__main__":
    main()
