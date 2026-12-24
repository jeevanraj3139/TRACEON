from __future__ import annotations

from typing import Any

from app.models.common import Severity, TriageClassification
from app.models.report import SeverityRuleFired


def compute_severity(
    classification: TriageClassification,
    downstream_count: int,
    has_failed_runs: bool,
    has_data_corruption_or_loss: bool,
    sla_breach: bool,
    duration_minutes: float,
) -> tuple[Severity, list[SeverityRuleFired]]:
    """Deterministic severity rules based on downstream impact, data loss, SLA breach, and duration."""
    rules: list[SeverityRuleFired] = [
        SeverityRuleFired(
            rule_id="RULE-FALSE-ALARM",
            description="Classification is FALSE_ALARM with no service impact.",
            matched=classification == TriageClassification.FALSE_ALARM,
            detail=f"classification={classification.value}",
        ),
        SeverityRuleFired(
            rule_id="RULE-DOWNSTREAM-BLAST",
            description="Downstream blast radius affects >= 3 components.",
            matched=downstream_count >= 3,
            detail=f"downstream_count={downstream_count}",
        ),
        SeverityRuleFired(
            rule_id="RULE-DATA-LOSS",
            description="Data loss, zero-row materialization, or failed pipeline run detected.",
            matched=has_failed_runs or has_data_corruption_or_loss,
            detail=f"failed_runs={has_failed_runs}, corruption={has_data_corruption_or_loss}",
        ),
        SeverityRuleFired(
            rule_id="RULE-SLA-BREACH",
            description="Freshness or API error SLA breach detected.",
            matched=sla_breach,
            detail=f"sla_breach={sla_breach}",
        ),
        SeverityRuleFired(
            rule_id="RULE-DURATION",
            description="Incident duration >= 20 minutes.",
            matched=duration_minutes >= 20.0,
            detail=f"duration_minutes={duration_minutes:.1f}",
        ),
    ]

    if classification == TriageClassification.FALSE_ALARM:
        return Severity.NONE, rules

    score = 0
    if downstream_count >= 3:
        score += 2
    elif downstream_count >= 1:
        score += 1
    if has_failed_runs or has_data_corruption_or_loss:
        score += 2
    if sla_breach:
        score += 2
    if duration_minutes >= 20.0:
        score += 1

    if score >= 6:
        sev = Severity.SEV1
    elif score >= 4:
        sev = Severity.SEV2
    elif score >= 2:
        sev = Severity.SEV3
    else:
        sev = Severity.SEV4

    return sev, rules


def extract_triage_signals(
    alerts_data: list[dict[str, Any]],
    metrics_data: dict[str, Any],
    runs_data: list[dict[str, Any]],
) -> dict[str, Any]:
    has_failed_runs = any(r.get("status") != "SUCCESS" for r in runs_data)
    freshness = metrics_data.get("warehouse_freshness_lag_minutes", {})
    freshness_latest = freshness.get("latest") or 0
    api_err = metrics_data.get("tracking_api_error_rate", {})
    api_err_latest = api_err.get("latest") or 0
    sla_breach = float(freshness_latest) > 20.0 or float(api_err_latest) > 0.02
    duration_minutes = float(freshness_latest) if float(freshness_latest) > 10 else (15.0 if alerts_data else 0.0)
    return {
        "has_failed_runs": has_failed_runs,
        "has_data_corruption_or_loss": has_failed_runs,
        "sla_breach": sla_breach,
        "duration_minutes": duration_minutes,
    }
