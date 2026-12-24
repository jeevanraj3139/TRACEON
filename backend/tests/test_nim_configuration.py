from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from app.agents.llm_factory import build_crewai_nim_llm
from app.api.deps import AppContainer, set_container
from app.api.main import app
from app.config import Settings
from app.llm.client import LLMConfigurationError


def test_settings_key_states_and_quote_stripping(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    # 1. Missing / empty key
    s_empty = Settings(TRACEON_DB_PATH=str(tmp_path / "a.db"), LLM_API_KEY="")
    assert s_empty.is_llm_configured is False

    # 2. Whitespace-only key
    s_ws = Settings(TRACEON_DB_PATH=str(tmp_path / "b.db"), LLM_API_KEY="   ")
    assert s_ws.is_llm_configured is False

    # 3. Placeholder key
    s_ph = Settings(TRACEON_DB_PATH=str(tmp_path / "c.db"), LLM_API_KEY="your_nvidia_nim_api_key_here")
    assert s_ph.is_llm_configured is False

    # 4. Quoted & whitespace-padded valid key via env injection
    monkeypatch.setenv("LLM_API_KEY", '  "nvapi-TestValidKey9876543210"  ')
    s_env = Settings(TRACEON_DB_PATH=str(tmp_path / "d.db"))
    assert s_env.is_llm_configured is True
    assert s_env.llm_api_key == "nvapi-TestValidKey9876543210"


def test_health_and_llm_connectivity_endpoints_and_no_leakage(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    secret = "nvapi-SuperSecretTestValue123456"

    # Case A: placeholder key -> llm_configured=false, KEY_MISSING, no secret leaked
    s_ph = Settings(
        TRACEON_DB_PATH=str(tmp_path / "h1.db"),
        TRACEON_BUNDLES_DIR=str(tmp_path / "bundles"),
        LLM_API_KEY="your_nvidia_nim_api_key_here",
        TRACEON_REPLAY_MODE=False,
    )
    set_container(AppContainer(settings=s_ph))
    client = TestClient(app)
    r_h = client.get("/api/health")
    assert r_h.status_code == 200
    assert r_h.json()["llm_configured"] is False
    assert r_h.json()["replay_mode_default"] is False

    r_l = client.get("/api/health/llm")
    assert r_l.status_code == 200
    assert r_l.json()["status"] == "KEY_MISSING"
    assert r_l.json()["key_configured"] is False
    assert r_l.json()["request_ok"] is False

    # Case B: valid key + simulated 401 auth failure -> AUTH_FAILED, no secret in response
    s_ok = Settings(
        TRACEON_DB_PATH=str(tmp_path / "h2.db"),
        TRACEON_BUNDLES_DIR=str(tmp_path / "bundles"),
        LLM_API_KEY=secret,
        TRACEON_REPLAY_MODE=False,
    )
    set_container(AppContainer(settings=s_ok))

    r_h2 = client.get("/api/health")
    assert r_h2.status_code == 200
    assert r_h2.json()["llm_configured"] is True
    assert secret not in r_h2.text

    import httpx

    mock_401 = MagicMock()
    mock_401.status_code = 401
    monkeypatch.setattr(httpx, "post", lambda *a, **kw: mock_401)
    r_auth_fail = client.get("/api/health/llm")
    assert r_auth_fail.status_code == 200
    assert r_auth_fail.json()["status"] == "AUTH_FAILED"
    assert r_auth_fail.json()["auth_ok"] is False
    assert secret not in r_auth_fail.text

    # Case C: valid key + 200 NIM response -> VERIFIED
    mock_200 = MagicMock()
    mock_200.status_code = 200
    mock_200.raise_for_status = MagicMock()
    monkeypatch.setattr(httpx, "post", lambda *a, **kw: mock_200)
    r_ok = client.get("/api/health/llm")
    assert r_ok.status_code == 200
    assert r_ok.json()["status"] == "VERIFIED"
    assert r_ok.json()["auth_ok"] is True
    assert r_ok.json()["request_ok"] is True
    assert secret not in r_ok.text


def test_crewai_llm_factory_rejects_placeholder_and_passes_model(tmp_path: Path) -> None:
    s_bad = Settings(TRACEON_DB_PATH=str(tmp_path / "f1.db"), LLM_API_KEY="your_nvidia_nim_api_key_here")
    with pytest.raises(LLMConfigurationError):
        build_crewai_nim_llm(s_bad)

    s_good = Settings(
        TRACEON_DB_PATH=str(tmp_path / "f2.db"),
        LLM_API_KEY=' "nvapi-FactoryTestKey123456" ',
        LLM_MODEL="nvidia/nemotron-3.5-lightning-30b-a3b",
    )
    llm = build_crewai_nim_llm(s_good)
    assert "nvidia/nemotron-3.5-lightning-30b-a3b" in llm.model
    assert llm.api_key == "nvapi-FactoryTestKey123456"
