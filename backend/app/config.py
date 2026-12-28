from __future__ import annotations

import os
from pathlib import Path
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    llm_base_url: str = Field(default="https://integrate.api.nvidia.com/v1", alias="LLM_BASE_URL")
    llm_api_key: str = Field(default="", alias="LLM_API_KEY")
    llm_model: str = Field(default="nvidia/nemotron-3.5-lightning-30b-a3b", alias="LLM_MODEL")
    llm_temperature: float = Field(default=0.0, alias="LLM_TEMPERATURE")

    @field_validator("llm_api_key", "llm_model", "llm_base_url", mode="before")
    @classmethod
    def _strip_quotes_and_whitespace(cls, v: object) -> object:
        if isinstance(v, str):
            return v.strip().strip('"').strip("'").strip()
        return v

    @property
    def is_llm_configured(self) -> bool:
        k = (self.llm_api_key or "").strip()
        return bool(k and k != "your_nvidia_nim_api_key_here")

    traceon_env: str = Field(default="development", alias="TRACEON_ENV")
    traceon_db_path: str = Field(default="data/traceon.db", alias="TRACEON_DB_PATH")
    traceon_bundles_dir: str = Field(default="data/bundles", alias="TRACEON_BUNDLES_DIR")
    traceon_uploads_dir: str = Field(default="data/uploads", alias="TRACEON_UPLOADS_DIR")
    traceon_recordings_dir: str = Field(default="data/recordings", alias="TRACEON_RECORDINGS_DIR")
    traceon_replay_mode: bool = Field(default=False, alias="TRACEON_REPLAY_MODE")

    budget_max_tool_calls: int = Field(default=18, alias="BUDGET_MAX_TOOL_CALLS")
    budget_max_llm_calls: int = Field(default=28, alias="BUDGET_MAX_LLM_CALLS")
    budget_max_tokens: int = Field(default=300000, alias="BUDGET_MAX_TOKENS")
    budget_diagnose_reserve_tokens: int = Field(default=60000, alias="BUDGET_DIAGNOSE_RESERVE_TOKENS")
    budget_recommend_reserve_tokens: int = Field(default=40000, alias="BUDGET_RECOMMEND_RESERVE_TOKENS")
    budget_max_seconds: int = Field(default=300, alias="BUDGET_MAX_SECONDS")
    llm_context_window: int = Field(default=131072, alias="LLM_CONTEXT_WINDOW")
    llm_max_output_tokens: int = Field(default=8192, alias="LLM_MAX_OUTPUT_TOKENS")

    @property
    def bundles_root(self) -> Path:
        return Path(self.traceon_bundles_dir).resolve()

    @property
    def uploads_root(self) -> Path:
        return Path(self.traceon_uploads_dir).resolve()

    @property
    def recordings_root(self) -> Path:
        return Path(self.traceon_recordings_dir).resolve()

    @property
    def db_path(self) -> Path:
        return Path(self.traceon_db_path).resolve()


def resolve_bundle_dir(bundles_root: Path, bundle_id: str, uploads_root: Path | None = None) -> Path:
    """Resolve a bundle directory from read-only bundles_root first, then writable uploads_root."""
    safe_bid = Path(bundle_id).name
    if safe_bid != bundle_id or ".." in safe_bid or not safe_bid:
        return (bundles_root / "__invalid__").resolve()
    ro_candidate = (bundles_root / safe_bid).resolve()
    if ro_candidate.exists() and (ro_candidate / "manifest.json").exists():
        return ro_candidate
    up_root = (uploads_root or (bundles_root.parent / "uploads")).resolve()
    up_candidate = (up_root / safe_bid).resolve()
    if up_candidate.exists() and (up_candidate / "manifest.json").exists():
        return up_candidate
    return ro_candidate


def get_settings() -> Settings:
    return Settings()
