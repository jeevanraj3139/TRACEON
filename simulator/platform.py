from __future__ import annotations

import hashlib
import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import yaml


BASE_TIME = datetime(2026, 12, 20, 10, 0, 0, tzinfo=timezone.utc)


def compute_bundle_hash(bundle_dir: Path) -> str:
    h = hashlib.sha256()
    for path in sorted(bundle_dir.rglob("*")):
        if path.is_file():
            rel = path.relative_to(bundle_dir).as_posix()
            h.update(rel.encode("utf-8"))
            h.update(path.read_bytes())
    return h.hexdigest()[:16]


def build_base_platform(seed: int) -> dict[str, Any]:
    rng = random.Random(seed)
    t0 = BASE_TIME

    def ts(minutes_offset: int) -> str:
        return (t0 + timedelta(minutes=minutes_offset)).isoformat()

    dependencies = {
        "nodes": [
            {"id": "shipment_events", "label": "Shipment Events Stream", "layer": 0, "type": "source", "sla_tier": "tier1"},
            {"id": "carrier_webhook_api", "label": "Carrier Webhook API", "layer": 0, "type": "external_api", "sla_tier": "tier2"},
            {"id": "auth_iam", "label": "GCP IAM & Service Auth", "layer": 0, "type": "security", "sla_tier": "tier1"},
            {"id": "gcp_bigquery", "label": "GCP BigQuery Platform", "layer": 0, "type": "cloud_infra", "sla_tier": "tier1"},
            {"id": "ingestion_service", "label": "Shipment Ingestion Service", "layer": 1, "type": "service", "sla_tier": "tier1"},
            {"id": "raw_shipments", "label": "raw.shipments_events", "layer": 2, "type": "table", "sla_tier": "tier1"},
            {"id": "sql_transforms", "label": "SQL Transform (mart_deliveries)", "layer": 3, "type": "transform", "sla_tier": "tier1"},
            {"id": "warehouse_deliveries", "label": "dw.fact_deliveries", "layer": 4, "type": "table", "sla_tier": "tier1"},
            {"id": "delivery_dashboard", "label": "Ops Delivery Dashboard", "layer": 5, "type": "dashboard", "sla_tier": "tier1"},
            {"id": "tracking_api", "label": "Customer Tracking API", "layer": 5, "type": "api", "sla_tier": "tier1"},
        ],
        "edges": [
            {"source": "shipment_events", "target": "ingestion_service", "relationship": "streams_to"},
            {"source": "carrier_webhook_api", "target": "ingestion_service", "relationship": "enriches"},
            {"source": "auth_iam", "target": "ingestion_service", "relationship": "authenticates"},
            {"source": "auth_iam", "target": "sql_transforms", "relationship": "authenticates"},
            {"source": "gcp_bigquery", "target": "raw_shipments", "relationship": "hosts"},
            {"source": "gcp_bigquery", "target": "warehouse_deliveries", "relationship": "hosts"},
            {"source": "ingestion_service", "target": "raw_shipments", "relationship": "writes"},
            {"source": "raw_shipments", "target": "sql_transforms", "relationship": "feeds"},
            {"source": "sql_transforms", "target": "warehouse_deliveries", "relationship": "materializes"},
            {"source": "warehouse_deliveries", "target": "delivery_dashboard", "relationship": "serves"},
            {"source": "warehouse_deliveries", "target": "tracking_api", "relationship": "serves"},
        ],
    }

    runs = [
        {
            "run_id": f"run-{seed}-101",
            "pipeline": "logistics_daily_mart",
            "status": "SUCCESS",
            "started_at": ts(-180),
            "ended_at": ts(-172),
            "rows_processed": 148200 + rng.randint(-500, 500),
            "commit_sha": "a1b2c3d",
            "config_version": "v42",
            "schema_version": "v12",
        },
        {
            "run_id": f"run-{seed}-102",
            "pipeline": "logistics_daily_mart",
            "status": "SUCCESS",
            "started_at": ts(-120),
            "ended_at": ts(-112),
            "rows_processed": 149100 + rng.randint(-500, 500),
            "commit_sha": "a1b2c3d",
            "config_version": "v42",
            "schema_version": "v12",
        },
        {
            "run_id": f"run-{seed}-103",
            "pipeline": "logistics_daily_mart",
            "status": "SUCCESS",
            "started_at": ts(-60),
            "ended_at": ts(-51),
            "rows_processed": 150400 + rng.randint(-500, 500),
            "commit_sha": "a1b2c3d",
            "config_version": "v42",
            "schema_version": "v12",
        },
    ]

    # Noise commits unrelated to incident
    git_commits = [
        {
            "commit_hash": "a1b2c3d",
            "author": "alex.chen@logistics-sim.local",
            "timestamp": ts(-240),
            "message": "chore(docs): update runbook links for warehouse dashboards",
            "files_changed": ["docs/runbook.md"],
        },
        {
            "commit_hash": "b4e5f6a",
            "author": "priya.nair@logistics-sim.local",
            "timestamp": ts(-95),
            "message": "style(ingestion): format retry backoff constants",
            "files_changed": ["services/ingestion/constants.py"],
        },
    ]

    git_diffs = {
        "a1b2c3d": "--- a/docs/runbook.md\n+++ b/docs/runbook.md\n@@ -10,2 +10,3 @@\n-Owner: data-platform\n+Owner: logistics-sre\n+Escalation: #ops-alerts\n",
        "b4e5f6a": "--- a/services/ingestion/constants.py\n+++ b/services/ingestion/constants.py\n@@ -1,2 +1,2 @@\n-DEFAULT_JITTER=0.2\n+DEFAULT_JITTER = 0.2\n",
    }

    configs_previous = {
        "version": "v42",
        "ingestion": {
            "batch_size": 5000,
            "timeout_seconds": 30,
            "max_retries": 3,
            "pubsub_subscription": "projects/sim-logistics/subscriptions/shipments-sub",
        },
        "sql_transforms": {
            "query_timeout_seconds": 300,
            "slot_reservation": "logistics-prod-slots",
            "partition_filter_required": True,
        },
        "tracking_api": {
            "rate_limit_rpm": 12000,
            "cache_ttl_seconds": 60,
        },
    }
    configs_current = json.loads(json.dumps(configs_previous))

    schema_versions = {
        "raw.shipments_events": [
            {
                "version": "v12",
                "effective_at": ts(-300),
                "columns": [
                    {"name": "shipment_id", "type": "STRING", "nullable": False},
                    {"name": "carrier_code", "type": "STRING", "nullable": False},
                    {"name": "weight_kg", "type": "FLOAT64", "nullable": False},
                    {"name": "declared_value_usd", "type": "NUMERIC", "nullable": True},
                    {"name": "event_ts", "type": "TIMESTAMP", "nullable": False},
                    {"name": "hub_id", "type": "STRING", "nullable": False},
                ],
            }
        ],
        "dw.fact_deliveries": [
            {
                "version": "v12",
                "effective_at": ts(-300),
                "columns": [
                    {"name": "delivery_id", "type": "STRING", "nullable": False},
                    {"name": "shipment_id", "type": "STRING", "nullable": False},
                    {"name": "carrier_code", "type": "STRING", "nullable": False},
                    {"name": "cost_per_kg", "type": "FLOAT64", "nullable": True},
                    {"name": "sla_met", "type": "BOOL", "nullable": False},
                    {"name": "delivered_at", "type": "TIMESTAMP", "nullable": False},
                ],
            }
        ],
    }

    sql_transform = """-- Model: dw.fact_deliveries (mart_deliveries.sql)
INSERT INTO dw.fact_deliveries (delivery_id, shipment_id, carrier_code, cost_per_kg, sla_met, delivered_at)
SELECT
    CONCAT(s.shipment_id, '-', s.hub_id) AS delivery_id,
    s.shipment_id,
    s.carrier_code,
    SAFE_DIVIDE(CAST(s.declared_value_usd AS FLOAT64), s.weight_kg) AS cost_per_kg,
    TIMESTAMP_DIFF(CURRENT_TIMESTAMP(), s.event_ts, HOUR) <= 24 AS sla_met,
    s.event_ts AS delivered_at
FROM raw.shipments_events s
WHERE s.event_ts >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 24 HOUR);
"""

    source_samples = [
        {
            "shipment_id": f"SHP-{seed}-0001",
            "carrier_code": "FDX-EXP",
            "weight_kg": 12.4,
            "declared_value_usd": 420.0,
            "event_ts": ts(-20),
            "hub_id": "MAA-01",
        },
        {
            "shipment_id": f"SHP-{seed}-0002",
            "carrier_code": "FDX-GND",
            "weight_kg": 4.2,
            "declared_value_usd": 115.5,
            "event_ts": ts(-18),
            "hub_id": "BLR-02",
        },
        {
            "shipment_id": f"SHP-{seed}-0003",
            "carrier_code": "FDX-INT",
            "weight_kg": 28.0,
            "declared_value_usd": 1890.0,
            "event_ts": ts(-15),
            "hub_id": "BOM-01",
        },
    ]

    metrics = {
        "ingestion_throughput_rps": {
            "baseline_mean": 420.0,
            "baseline_std": 35.0,
            "points": [
                {"ts": ts(-60), "value": 415.0 + rng.uniform(-15, 15)},
                {"ts": ts(-45), "value": 428.0 + rng.uniform(-15, 15)},
                {"ts": ts(-30), "value": 419.0 + rng.uniform(-15, 15)},
                {"ts": ts(-15), "value": 422.0 + rng.uniform(-15, 15)},
                {"ts": ts(-5), "value": 418.0 + rng.uniform(-15, 15)},
            ],
        },
        "warehouse_freshness_lag_minutes": {
            "baseline_mean": 8.0,
            "baseline_std": 2.0,
            "points": [
                {"ts": ts(-60), "value": 7.5},
                {"ts": ts(-45), "value": 8.1},
                {"ts": ts(-30), "value": 7.9},
                {"ts": ts(-15), "value": 8.4},
                {"ts": ts(-5), "value": 8.2},
            ],
        },
        "tracking_api_error_rate": {
            "baseline_mean": 0.002,
            "baseline_std": 0.001,
            "points": [
                {"ts": ts(-60), "value": 0.002},
                {"ts": ts(-45), "value": 0.001},
                {"ts": ts(-30), "value": 0.002},
                {"ts": ts(-15), "value": 0.002},
                {"ts": ts(-5), "value": 0.002},
            ],
        },
        "sql_transform_failure_count": {
            "baseline_mean": 0.0,
            "baseline_std": 0.0,
            "points": [
                {"ts": ts(-60), "value": 0},
                {"ts": ts(-45), "value": 0},
                {"ts": ts(-30), "value": 0},
                {"ts": ts(-15), "value": 0},
                {"ts": ts(-5), "value": 0},
            ],
        },
    }

    pipeline_logs = [
        f"{ts(-55)} INFO [ingestion_service] Batch batch-991 committed 5000 rows to raw.shipments_events",
        f"{ts(-51)} INFO [sql_transforms] Run run-{seed}-103 completed in 540s, 150400 rows materialized",
        f"{ts(-30)} INFO [ingestion_service] Heartbeat OK, consumer lag=120ms",
    ]

    application_logs = [
        f"{ts(-50)} INFO [tracking_api] GET /v1/track/SHP-1001 200 OK 18ms",
        f"{ts(-40)} INFO [delivery_dashboard] Cache warmed for 14 regional hubs",
        f"{ts(-25)} INFO [tracking_api] Health check passed",
    ]

    alerts: list[dict[str, Any]] = []

    past_incidents = [
        {
            "incident_id": "INC-HIST-014",
            "date": "2026-10-12",
            "component": "carrier_webhook_api",
            "summary": "Transient 429 rate limits from Carrier Webhook API during morning dispatch peak.",
            "resolution_note": "Backoff tuning resolved transient spikes.",
        },
        {
            "incident_id": "INC-HIST-029",
            "date": "2026-11-03",
            "component": "sql_transforms",
            "summary": "Warehouse freshness alert caused by BigQuery slot contention during backfill.",
            "resolution_note": "Backfill paused.",
        },
    ]

    platform_status = {
        "provider": "GCP (Simulated)",
        "region": "asia-south1",
        "services": {
            "BigQuery": {"status": "OPERATIONAL", "incidents": []},
            "PubSub": {"status": "OPERATIONAL", "incidents": []},
            "CloudIAM": {"status": "OPERATIONAL", "incidents": []},
            "CloudRun": {"status": "OPERATIONAL", "incidents": []},
        },
    }

    iam_events = [
        {
            "timestamp": ts(-90),
            "principal": "sa-ingestion@sim-logistics.iam.gserviceaccount.com",
            "action": "bigquery.tables.insertRows",
            "resource": "raw.shipments_events",
            "status": "ALLOWED",
        },
        {
            "timestamp": ts(-52),
            "principal": "sa-dbt-runner@sim-logistics.iam.gserviceaccount.com",
            "action": "bigquery.jobs.create",
            "resource": "dw.fact_deliveries",
            "status": "ALLOWED",
        },
    ]

    api_dependency_stats = {
        "carrier_webhook_api": {
            "p95_latency_ms": 145,
            "error_rate_5xx": 0.001,
            "rate_limit_429_count": 0,
            "status": "HEALTHY",
        },
        "tracking_api": {
            "p95_latency_ms": 38,
            "error_rate_5xx": 0.002,
            "rate_limit_429_count": 0,
            "status": "HEALTHY",
        },
    }

    return {
        "seed": seed,
        "t0": t0,
        "dependencies": dependencies,
        "runs": runs,
        "git_commits": git_commits,
        "git_diffs": git_diffs,
        "configs_previous": configs_previous,
        "configs_current": configs_current,
        "schema_versions": schema_versions,
        "sql_transform": sql_transform,
        "source_samples": source_samples,
        "metrics": metrics,
        "pipeline_logs": pipeline_logs,
        "application_logs": application_logs,
        "alerts": alerts,
        "past_incidents": past_incidents,
        "platform_status": platform_status,
        "iam_events": iam_events,
        "api_dependency_stats": api_dependency_stats,
    }


def write_bundle(bundle_dir: Path, data: dict[str, Any], manifest: dict[str, Any]) -> str:
    bundle_dir.mkdir(parents=True, exist_ok=True)
    (bundle_dir / "logs").mkdir(exist_ok=True)
    (bundle_dir / "git_diffs").mkdir(exist_ok=True)
    (bundle_dir / "configs").mkdir(exist_ok=True)
    (bundle_dir / "schemas").mkdir(exist_ok=True)
    (bundle_dir / "sql").mkdir(exist_ok=True)
    (bundle_dir / "source_samples").mkdir(exist_ok=True)

    (bundle_dir / "alerts.json").write_text(json.dumps(data["alerts"], indent=2), encoding="utf-8")
    (bundle_dir / "logs" / "pipeline.log").write_text("\n".join(data["pipeline_logs"]) + "\n", encoding="utf-8")
    (bundle_dir / "logs" / "application.log").write_text("\n".join(data["application_logs"]) + "\n", encoding="utf-8")
    (bundle_dir / "metrics.json").write_text(json.dumps(data["metrics"], indent=2), encoding="utf-8")
    (bundle_dir / "runs.json").write_text(json.dumps(data["runs"], indent=2), encoding="utf-8")
    (bundle_dir / "git_history.json").write_text(json.dumps(data["git_commits"], indent=2), encoding="utf-8")

    for sha, diff_text in data["git_diffs"].items():
        (bundle_dir / "git_diffs" / f"{sha}.diff").write_text(diff_text, encoding="utf-8")

    (bundle_dir / "configs" / "previous.yaml").write_text(yaml.safe_dump(data["configs_previous"], sort_keys=False), encoding="utf-8")
    (bundle_dir / "configs" / "current.yaml").write_text(yaml.safe_dump(data["configs_current"], sort_keys=False), encoding="utf-8")
    (bundle_dir / "schemas" / "versions.json").write_text(json.dumps(data["schema_versions"], indent=2), encoding="utf-8")
    (bundle_dir / "sql" / "transforms.sql").write_text(data["sql_transform"], encoding="utf-8")
    (bundle_dir / "source_samples" / "shipments_sample.json").write_text(json.dumps(data["source_samples"], indent=2), encoding="utf-8")
    (bundle_dir / "dependencies.json").write_text(json.dumps(data["dependencies"], indent=2), encoding="utf-8")
    (bundle_dir / "past_incidents.json").write_text(json.dumps(data["past_incidents"], indent=2), encoding="utf-8")
    (bundle_dir / "platform_status.json").write_text(json.dumps(data["platform_status"], indent=2), encoding="utf-8")
    (bundle_dir / "iam_events.json").write_text(json.dumps(data["iam_events"], indent=2), encoding="utf-8")
    (bundle_dir / "api_dependency_stats.json").write_text(json.dumps(data["api_dependency_stats"], indent=2), encoding="utf-8")

    # Write manifest last, then compute hash
    (bundle_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    bundle_hash = compute_bundle_hash(bundle_dir)
    manifest["bundle_hash"] = bundle_hash
    (bundle_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return bundle_hash
