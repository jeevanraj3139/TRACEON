from __future__ import annotations

import time
from app.models.common import BudgetConfig, BudgetUsage
from app.safety.context_budget import StageTokenBudget, compute_stage_token_budgets


class BudgetExhaustedError(RuntimeError):
    """Raised when an investigation exceeds its configured budget."""


class BudgetTracker:
    def __init__(self, config: BudgetConfig) -> None:
        self.config = config
        self.usage = BudgetUsage()
        self._start_time = time.monotonic()
        self.stage_budgets: StageTokenBudget = compute_stage_token_budgets(
            max_tokens=config.max_tokens,
            diagnose_reserve_tokens=config.diagnose_reserve_tokens,
        )

    def _refresh_elapsed(self) -> None:
        self.usage.elapsed_seconds = round(time.monotonic() - self._start_time, 3)

    def remaining_tokens_for_stage(self, stage: str | None = None) -> int:
        if stage and stage.upper() == "DIAGNOSE":
            # DIAGNOSE may consume up to total max_tokens; if prior stages slightly overran,
            # preserve a small emergency reserve equal to diagnose_reserve_tokens so diagnosis can run.
            diag_used = self.usage.stage_tokens.get("DIAGNOSE", 0)
            total_rem = self.config.max_tokens - self.usage.tokens
            reserve_rem = self.stage_budgets.diagnose_reserve_tokens - diag_used
            return max(total_rem, reserve_rem, 0)
        if stage and stage.upper() in ("OBSERVE & DETECT", "OBSERVE_DETECT"):
            return max(0, self.stage_budgets.observe_detect_soft_cap - self.usage.tokens)
        if stage and stage.upper() == "INVESTIGATE":
            return max(0, self.stage_budgets.investigate_soft_cap - self.usage.tokens)
        return max(0, self.config.max_tokens - self.usage.tokens)

    def check_or_raise(self, stage: str | None = None) -> None:
        self._refresh_elapsed()
        is_diagnose = bool(stage and stage.upper() == "DIAGNOSE")
        if self.usage.tool_calls >= self.config.max_tool_calls:
            self._mark_exhausted(f"Tool call budget exhausted ({self.usage.tool_calls}/{self.config.max_tool_calls})")
        if self.usage.llm_calls >= self.config.max_llm_calls:
            self._mark_exhausted(f"LLM call budget exhausted ({self.usage.llm_calls}/{self.config.max_llm_calls})")
        if is_diagnose:
            # Never starve DIAGNOSE solely because INVESTIGATE overran the soft cap.
            diag_used = self.usage.stage_tokens.get("DIAGNOSE", 0)
            if self.usage.tokens >= self.config.max_tokens and diag_used >= self.stage_budgets.diagnose_reserve_tokens:
                self._mark_exhausted(
                    f"DIAGNOSE reserved token budget exhausted (diagnose={diag_used}/{self.stage_budgets.diagnose_reserve_tokens}, total={self.usage.tokens}/{self.config.max_tokens})"
                )
        elif self.usage.tokens >= self.config.max_tokens:
            self._mark_exhausted(f"Token budget exhausted ({self.usage.tokens}/{self.config.max_tokens})")
        if self.usage.elapsed_seconds >= self.config.max_seconds:
            self._mark_exhausted(f"Time budget exhausted ({self.usage.elapsed_seconds}s/{self.config.max_seconds}s)")

    def can_run_tool(self) -> bool:
        self._refresh_elapsed()
        return (
            self.usage.tool_calls < self.config.max_tool_calls
            and self.usage.elapsed_seconds < self.config.max_seconds
            and not self.usage.exhausted
        )

    def can_call_llm(self, stage: str | None = None) -> bool:
        self._refresh_elapsed()
        token_ok = self.remaining_tokens_for_stage(stage) > 0 if stage else (self.usage.tokens < self.config.max_tokens)
        return (
            self.usage.llm_calls < self.config.max_llm_calls
            and token_ok
            and self.usage.elapsed_seconds < self.config.max_seconds
            and not self.usage.exhausted
        )

    def record_tool_call(self) -> None:
        self.usage.tool_calls += 1
        self._refresh_elapsed()

    def record_llm_call(self, tokens_used: int = 0, stage: str | None = None) -> None:
        used = max(0, int(tokens_used))
        self.usage.llm_calls += 1
        self.usage.tokens += used
        if stage:
            key = stage.upper()
            self.usage.stage_tokens[key] = self.usage.stage_tokens.get(key, 0) + used
        self._refresh_elapsed()

    def _mark_exhausted(self, reason: str) -> None:
        self.usage.exhausted = True
        self.usage.exhausted_reason = reason
        raise BudgetExhaustedError(reason)
