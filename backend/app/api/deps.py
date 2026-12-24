from __future__ import annotations

import asyncio
from collections import defaultdict
from pathlib import Path
from typing import Any

from app.config import Settings, get_settings
from app.llm import LLMClient, OpenAICompatibleLLMClient, ReplayLLMClient
from app.models import TraceEvent
from app.storage import Database, Repository


class EventBus:
    """Thread-safe pub/sub bridge from synchronous orchestrator to async SSE generators."""

    def __init__(self) -> None:
        self._subscribers: dict[str, list[tuple[asyncio.AbstractEventLoop, asyncio.Queue[TraceEvent | None]]]] = defaultdict(list)

    def subscribe(self, investigation_id: str, loop: asyncio.AbstractEventLoop) -> asyncio.Queue[TraceEvent | None]:
        q: asyncio.Queue[TraceEvent | None] = asyncio.Queue()
        self._subscribers[investigation_id].append((loop, q))
        return q

    def unsubscribe(self, investigation_id: str, q: asyncio.Queue[TraceEvent | None]) -> None:
        self._subscribers[investigation_id] = [
            (lp, sq) for (lp, sq) in self._subscribers[investigation_id] if sq is not q
        ]

    def publish(self, investigation_id: str, event: TraceEvent | None) -> None:
        for lp, q in list(self._subscribers.get(investigation_id, [])):
            lp.call_soon_threadsafe(q.put_nowait, event)


class AppContainer:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.db = Database(self.settings.db_path)
        self.repo = Repository(self.db)
        self.event_bus = EventBus()

    def build_llm(self, bundle_id: str, use_replay: bool | None = None) -> tuple[LLMClient, bool]:
        replay = self.settings.traceon_replay_mode if use_replay is None else use_replay
        if replay:
            rec_path = self.settings.recordings_root / f"{bundle_id}.json"
            return ReplayLLMClient(rec_path), True
        return (
            OpenAICompatibleLLMClient(
                base_url=self.settings.llm_base_url,
                api_key=self.settings.llm_api_key,
                model=self.settings.llm_model,
                temperature=self.settings.llm_temperature,
            ),
            False,
        )


_container: AppContainer | None = None


def get_container() -> AppContainer:
    global _container
    if _container is None:
        _container = AppContainer()
    return _container


def set_container(container: AppContainer) -> None:
    global _container
    _container = container
