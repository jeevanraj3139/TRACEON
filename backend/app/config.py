from __future__ import annotations

import os
from pathlib import Path
from pydantic import Field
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

    traceon_env: str = Field(default="development", alias="TRACEON_ENV")
    traceon_db_path: str = Field(default="data/traceon.db", alias="TRACEON_DB_PATH")
    traceon_bundles_dir: str = Field(default="data/bundles", alias="TRACEON_BUNDLES_DIR")
    traceon_recordings_dir: str = Field(default="data/recordings", alias="TRACEON_RECORDINGS_DIR")
    traceon_replay_mode: bool = Field(default=False, alias="TRACEON_REPLAY_MODE")

    budget_max_tool_calls: int = Field(default=15, alias="BUDGET_MAX_TOOL_CALLS")
    budget_max_llm_calls: int = Field(default=25, alias="BUDGET_MAX_LLM_CALLS")
    budget_max_tokens: int = Field(default=60000, alias="BUDGET_MAX_TOKENS")
    budget_max_seconds: int = Field(default=180, alias="BUDGET_MAX_SECONDS")

    @property
    def bundles_root(self) -> Path:
        return Path(self.traceon_bundles_dir).resolve()

    @property
    def recordings_root(self) -> Path:
        return Path(self.traceon_recordings_dir).resolve()

    @property
    def db_path(self) -> Path:
        return Path(self.traceon_db_path).resolve()


def get_settings() -> Settings:
    return Settings()
