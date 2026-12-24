from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Type, TypeVar

from pydantic import BaseModel

from app.llm.client import LLMClient, LLMConfigurationError

T = TypeVar("T", bound=BaseModel)


class ReplayRecorder:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.entries: list[dict[str, Any]] = []

    def record(self, step_name: str, response_data: dict[str, Any], tokens: int) -> None:
        self.entries.append({"step": step_name, "response": response_data, "tokens": tokens})

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.entries, indent=2), encoding="utf-8")


class ReplayLLMClient(LLMClient):
    """Replays recorded LLM responses deterministically without calling external APIs."""

    def __init__(self, recording_path: Path, model_name: str = "replay-recorded") -> None:
        if not recording_path.exists():
            raise LLMConfigurationError(
                f"Replay mode requested, but recording file not found: {recording_path}"
            )
        self.recording_path = recording_path
        self.model_name = model_name
        self.entries: list[dict[str, Any]] = json.loads(recording_path.read_text(encoding="utf-8"))
        self.cursor = 0

    def complete_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        response_model: Type[T],
        step_name: str = "unknown",
    ) -> tuple[T, int]:
        if self.cursor >= len(self.entries):
            raise LLMConfigurationError(
                f"Replay recording exhausted at step '{step_name}' (cursor={self.cursor}, total={len(self.entries)})."
            )
        entry = self.entries[self.cursor]
        self.cursor += 1
        parsed = response_model.model_validate(entry["response"])
        return parsed, int(entry.get("tokens", 0))
