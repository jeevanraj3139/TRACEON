from __future__ import annotations

from datetime import timedelta
from typing import Any, Callable


def _ts(data: dict[str, Any], minutes_offset: int) -> str:
    return (data["t0"] + timedelta(minutes=minutes_offset)).isoformat()


def inject_sql_transform(data: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    seed = data["seed"]
    t_fail = _ts(data, -8)

    # Unrelated noise: config tweak on tracking_api cache_ttl
    data["configs_current"]["tracking_api"]["cache_ttl_seconds"] = 45
    data["git_commits"].append({
        "commit_hash": "c7d8e9f",
        "author": "samir.patel@logistics-sim.local",
        "timestamp": _ts(data, -35),
        "message": "perf(sql): simplify cost_per_kg calculation in mart_deliveries",
        "files_changed": ["sql/transforms.sql"],
    })
    data["git_diffs"]["c7d8e9f"] = (
        "--- a/sql/transforms.sql\n"
        "+++ b/sql/transforms.sql\n"
        "@@ -5,1 +5,1 @@\n"
        "-    SAFE_DIVIDE(CAST(s.declared_value_usd AS FLOAT64), s.weight_kg) AS cost_per_kg,\n"
        "+    (CAST(s.declared_value_usd AS FLOAT64) / s.weight_kg) AS cost_per_kg,\n"
    )
    data["sql_transform"] = data["sql_transform"].replace(
        "SAFE_DIVIDE(CAST(s.declared_value_usd AS FLOAT64), s.weight_kg) AS cost_per_kg,",
        "(CAST(s.declared_value_usd AS FLOAT64) / s.weight_kg) AS cost_per_kg,",
    )
    data["source_samples"].append({
        "shipment_id": f"SHP-{seed}-0004",
        "carrier_code": "FDX-EXP",
        "weight_kg": 0.0,
        "declared_value_usd": 99.0,
        "event_ts": _ts(data, -12),
        "hub_id": "DEL-01",
    })
    data["runs"].append({
        "run_id": f"run-{seed}-104",
        "pipeline": "logistics_daily_mart",
        "status": "FAILED",
        "started_at": _ts(data, -10),
        "ended_at": t_fail,
        "rows_processed": 0,
        "commit_sha": "c7d8e9f",
        "config_version": "v43",
        "schema_version": "v12",
        "error": "division by zero: 99.0 / 0.0",
    })
    data["pipeline_logs"].extend([
        f"{_ts(data, -10)} INFO [sql_transforms] Starting run run-{seed}-104 commit=c7d8e9f",
        f"{t_fail} ERROR [sql_transforms] BigQuery job failed: division by zero in mart_deliveries.sql:6 while evaluating cost_per_kg",
        f"{_ts(data, -6)} WARN [delivery_dashboard] Warehouse table dw.fact_deliveries stale (>25m)",
    ])
    data["metrics"]["sql_transform_failure_count"]["points"].append({"ts": t_fail, "value": 1})
    data["metrics"]["warehouse_freshness_lag_minutes"]["points"].append({"ts": _ts(data, -3), "value": 34.0})
    data["alerts"].append({
        "alert_id": f"ALT-{seed}-01",
        "timestamp": _ts(data, -5),
        "component": "warehouse_deliveries",
        "severity_hint": "HIGH",
        "title": "Warehouse freshness SLA breach on dw.fact_deliveries",
        "detail": "dw.fact_deliveries has not updated in 34 minutes; downstream dashboards serving stale data.",
    })

    gt = {
        "expected_verdict": "CONFIRMED",
        "expected_classification": "REAL_INCIDENT",
        "expected_failure_class": "sql_transform",
        "expected_root_cause_component": "sql_transforms",
        "expected_root_cause_keywords": ["division by zero", "SAFE_DIVIDE", "weight_kg", "c7d8e9f"],
        "required_evidence_sources": ["sql_transform", "git_diff", "pipeline_log", "run_history"],
        "false_alarm": False,
        "insufficient_evidence": False,
    }
    return data, gt


def inject_schema_contract(data: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    seed = data["seed"]
    t_fail = _ts(data, -11)

    data["schema_versions"]["raw.shipments_events"].append({
        "version": "v13",
        "effective_at": _ts(data, -25),
        "columns": [
            {"name": "shipment_id", "type": "STRING", "nullable": False},
            {"name": "carrier_code", "type": "STRING", "nullable": False},
            {"name": "weight_kg", "type": "FLOAT64", "nullable": False},
            {"name": "declared_value_usd", "type": "NUMERIC", "nullable": True},
            {"name": "event_ts", "type": "TIMESTAMP", "nullable": False},
            {"name": "facility_code", "type": "STRING", "nullable": False},
        ],
    })
    data["git_commits"].append({
        "commit_hash": "d1e2f3a",
        "author": "maya.rao@logistics-sim.local",
        "timestamp": _ts(data, -26),
        "message": "feat(ingestion): align raw table column naming with carrier v3 payload",
        "files_changed": ["schemas/raw_shipments.json"],
    })
    data["git_diffs"]["d1e2f3a"] = (
        "--- a/schemas/raw_shipments.json\n"
        "+++ b/schemas/raw_shipments.json\n"
        "@@ -6,1 +6,1 @@\n"
        '-  {"name": "hub_id", "type": "STRING"}\n'
        '+  {"name": "facility_code", "type": "STRING"}\n'
    )
    data["runs"].append({
        "run_id": f"run-{seed}-104",
        "pipeline": "logistics_daily_mart",
        "status": "FAILED",
        "started_at": _ts(data, -12),
        "ended_at": t_fail,
        "rows_processed": 0,
        "commit_sha": "a1b2c3d",
        "config_version": "v42",
        "schema_version": "v13",
        "error": "Name hub_id not found inside s at [4:32]",
    })
    data["pipeline_logs"].extend([
        f"{_ts(data, -24)} INFO [ingestion_service] Applied schema v13 on raw.shipments_events",
        f"{t_fail} ERROR [sql_transforms] Unrecognized name: hub_id at [4:32] in mart_deliveries.sql",
    ])
    data["metrics"]["sql_transform_failure_count"]["points"].append({"ts": t_fail, "value": 1})
    data["metrics"]["warehouse_freshness_lag_minutes"]["points"].append({"ts": _ts(data, -4), "value": 29.0})
    data["alerts"].append({
        "alert_id": f"ALT-{seed}-01",
        "timestamp": _ts(data, -4),
        "component": "sql_transforms",
        "severity_hint": "HIGH",
        "title": "mart_deliveries transform failing on column resolution",
        "detail": "Scheduled run failed: Name hub_id not found inside raw.shipments_events.",
    })

    gt = {
        "expected_verdict": "CONFIRMED",
        "expected_classification": "REAL_INCIDENT",
        "expected_failure_class": "schema_contract",
        "expected_root_cause_component": "raw_shipments",
        "expected_root_cause_keywords": ["hub_id", "facility_code", "v13", "schema"],
        "required_evidence_sources": ["schema_versions", "pipeline_log", "sql_transform"],
        "false_alarm": False,
        "insufficient_evidence": False,
    }
    return data, gt


def inject_false_alarm(data: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    seed = data["seed"]
    # Volume spike during expected holiday dispatch window; zero errors
    data["metrics"]["ingestion_throughput_rps"]["points"].extend([
        {"ts": _ts(data, -15), "value": 980.0},
        {"ts": _ts(data, -10), "value": 1040.0},
        {"ts": _ts(data, -5), "value": 1015.0},
    ])
    data["runs"].append({
        "run_id": f"run-{seed}-104",
        "pipeline": "logistics_daily_mart",
        "status": "SUCCESS",
        "started_at": _ts(data, -14),
        "ended_at": _ts(data, -5),
        "rows_processed": 362000,
        "commit_sha": "a1b2c3d",
        "config_version": "v42",
        "schema_version": "v12",
    })
    data["pipeline_logs"].extend([
        f"{_ts(data, -16)} INFO [ingestion_service] Holiday peak window active; autoscaler expanded workers 4 -> 10",
        f"{_ts(data, -5)} INFO [sql_transforms] Run run-{seed}-104 completed cleanly (362000 rows)",
    ])
    data["application_logs"].append(
        f"{_ts(data, -6)} INFO [tracking_api] Elevated traffic 2.4x baseline; p95=44ms, 0 errors"
    )
    data["alerts"].append({
        "alert_id": f"ALT-{seed}-01",
        "timestamp": _ts(data, -8),
        "component": "ingestion_service",
        "severity_hint": "LOW",
        "title": "Ingestion throughput > 2x baseline (1040 rps)",
        "detail": "Throughput exceeded static threshold 800 rps. No error rate or SLA breach observed.",
    })

    gt = {
        "expected_verdict": "FALSE_ALARM",
        "expected_classification": "FALSE_ALARM",
        "expected_failure_class": "unknown",
        "expected_root_cause_component": "ingestion_service",
        "expected_root_cause_keywords": ["holiday", "expected", "no errors", "false alarm", "baseline"],
        "required_evidence_sources": ["metrics", "run_history", "pipeline_log"],
        "false_alarm": True,
        "insufficient_evidence": False,
    }
    return data, gt


from simulator.fault_injectors_extended import (
    inject_api_dependency,
    inject_app_code,
    inject_auth_connectivity,
    inject_cascading_failure,
    inject_data_pipeline,
    inject_data_quality,
    inject_gcp_platform,
    inject_held_out_1,
    inject_held_out_2,
    inject_infra_config,
    inject_insufficient_evidence,
    inject_misleading_change,
    inject_prompt_injection_and_secrets,
)

FAULT_INJECTORS: dict[str, Callable[[dict[str, Any]], tuple[dict[str, Any], dict[str, Any]]]] = {
    "data_pipeline": inject_data_pipeline,
    "schema_contract": inject_schema_contract,
    "sql_transform": inject_sql_transform,
    "gcp_platform": inject_gcp_platform,
    "auth_connectivity": inject_auth_connectivity,
    "infra_config": inject_infra_config,
    "api_dependency": inject_api_dependency,
    "data_quality": inject_data_quality,
    "app_code": inject_app_code,
    "false_alarm": inject_false_alarm,
    "insufficient_evidence": inject_insufficient_evidence,
    "misleading_change": inject_misleading_change,
    "cascading_failure": inject_cascading_failure,
    "prompt_injection_and_secrets": inject_prompt_injection_and_secrets,
    "held_out_1": inject_held_out_1,
    "held_out_2": inject_held_out_2,
}
