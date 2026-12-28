from __future__ import annotations

from crewai import LLM

from app.config import Settings
from app.llm.client import LLMConfigurationError


def build_crewai_nim_llm(settings: Settings) -> LLM:
    """Create a CrewAI LLM instance pointing to NVIDIA NIM (no silent ReplayLLM fallback)."""
    key = (settings.llm_api_key or "").strip()
    if not key or key == "your_nvidia_nim_api_key_here":
        raise LLMConfigurationError(
            "LLM_API_KEY is not configured in .env. Live CrewAI agents require a valid NVIDIA NIM API key."
        )

    model_id = settings.llm_model
    # CrewAI / LiteLLM uses openai/<model> for OpenAI-compatible endpoints
    prefixed_model = model_id if model_id.startswith("openai/") else f"openai/{model_id}"

    max_out = max(4096, min(16384, int(getattr(settings, "llm_max_output_tokens", 8192))))
    kwargs: dict = {
        "model": prefixed_model,
        "base_url": settings.llm_base_url.rstrip("/"),
        "api_key": key,
        "temperature": settings.llm_temperature,
        "max_tokens": max_out,
        "timeout": 150,
    }
    if "nemotron" in model_id.lower() or "qwen" in model_id.lower():
        kwargs["extra_body"] = {"chat_template_kwargs": {"enable_thinking": False}}

    return LLM(**kwargs)
