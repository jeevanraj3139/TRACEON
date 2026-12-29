# TRACEON Approval Package — PKG-INV-113F24DB-V1-D63C

> **TRACEON recommends. Engineers decide. No changes are applied.**
> Status: **AWAITING_HUMAN_APPROVAL** | Version: **v1** | Changes Applied: **FALSE** | Execution Allowed: **FALSE**

## Section A — Incident Summary
- **Incident ID:** `INC-050652EE`
- **Investigation ID:** `INV-113F24DB`
- **Severity:** SEV3
- **Failure Domain:** `sql_transform`
- **Description:** Submission evaluation run (held_out_2)
- **Affected Systems:** raw_shipments, delivery_dashboard, sql_transforms, tracking_api, warehouse_deliveries

## Section B — Root-Cause Analysis (Level 01)
- **Verdict:** CONFIRMED
- **Summary:** The incident was caused by schema version drift from v12 to v13 in the SQL transform layer, which introduced an incompatible FLOAT64/STRING type mismatch on the weight_kg column. run-116-103 succeeded with schema v12; run-116-104 failed after the drift to v13. Alert ALT-116-01 at 09:56:00 confirms the mismatch. Upstream data type change (HYP-2) is refuted by source sample data showing numeric weight_kg values. Infrastructure change hypothesis (HYP-3) is refuted by absence of config differences and operational GCP services.
- **[VERIFIED]** Schema version drift in SQL transform layer (v12 -> v13) introduced incompatible FLOAT64/STRING type mismatch on weight_kg column, causing pipeline failure. (Evidence: EV-INV-113F24DB-1, EV-INV-113F24DB-3, EV-INV-113F24DB-6, EV-INV-113F24DB-7)

## Section C — Remediation Recommendation (PROPOSED — NOT APPLIED)
- **Title:** Fix FLOAT64/STRING type mismatch in sql_transforms weight_kg column
- **Type:** `sql_transform_correction`
- **Verification Status:** `VERIFIED_REFERENCES`
- **Summary:** Schema version drift v12->v13 in transforms.sql introduced incompatible CAST on weight_kg column; run-116-104 failed with 'No matching signature for operator / for argument types: FLOAT64, STRING'.
- **Selection Rationale:** The unified_diff in proposed_changes directly addresses the verified root cause (FLOAT64/STRING mismatch on weight_kg) with minimal content change. Alternative ALT-050652EE-001 is preferred as a secondary approach for edge-case robustness, but the primary fix is the CAST addition.
- **Evidence Refs:** EV-INV-113F24DB-6, EV-INV-113F24DB-7, EV-INV-113F24DB-3

### Proposed Changes (NOT APPLIED)
#### `sql/transforms.sql` (sql_transform_correction)
Cast weight_kg to FLOAT64 to match the numerator type, preventing the FLOAT64/STRING signature error observed in run-116-104.
```diff
@@ -1,3 +1,3 @@ 
 L1: -- Model: dw.fact_deliveries (mart_deliveries.sql) L2: INSERT INTO dw.fact_deliveries (delivery_id, shipment_id, carrier_code, cost_per_kg, sla_met, delivered_at) L3: SELECT L4: CONCAT(s.shipment_id, '-', s.hub_id) AS delivery_id, L5: s.shipment_id, L6: s.carrier_code, L7: SAFE_DIVIDE(CAST(s.declared_value_usd AS FLOAT64), s.weight_kg) AS cost_per_kg, L8: TIMESTAMP_DIFF(CURRENT_TIMESTAMP(), s.event_ts, HOUR) <= 24 AS sla_met, L9: s.event_ts AS delivered_at L10: FROM raw.shipments_events s L11: WHERE s.event_ts >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 24 HOUR);
--- a/sql/transforms.sql
+++ b/sql/transforms.sql
@@ -1,3 +1,3 @@ 
 -- Model: dw.fact_deliveries (mart_deliveries.sql) 
 INSERT INTO dw.fact_deliveries (delivery_id, shipment_id, carrier_code, cost_per_kg, sla_met, delivered_at) 
 SELECT 
 CONCAT(s.shipment_id, '-', s.hub_id) AS delivery_id, 
 s.shipment_id, 
 s.carrier_code, 
 SAFE_DIVIDE(CAST(s.declared_value_usd AS FLOAT64), CAST(s.weight_kg AS FLOAT64)) AS cost_per_kg, 
 TIMESTAMP_DIFF(CURRENT_TIMESTAMP(), s.event_ts, HOUR) <= 24 AS sla_met, 
 s.event_ts AS delivered_at 
 FROM raw.shipments_events s 
 WHERE s.event_ts >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 24 HOUR);
```

## Section D — Risk & Impact
- **Overall Risk Level:** `MEDIUM`
- **Rationale:** Type cast correction is a low-risk, reversible change to the SQL transform layer. [Deterministically escalated overall risk from LOW to MEDIUM because an individual risk item is classified MEDIUM.]
- **Impact Summary:** Fixing the type mismatch will restore pipeline execution for logistics_daily_mart; downstream consumers (delivery_dashboard, tracking_api, warehouse_deliveries) will resume receiving data.
- **Blast Radius:** delivery_dashboard, raw_shipments, sql_transforms, tracking_api, warehouse_deliveries

## Section E — Validation Plan (PROPOSED — NOT EXECUTED)
- **VALIDATE-001:** Apply the CAST fix to transforms.sql → *Expected:* SAFE_DIVIDE receives two FLOAT64 arguments
- **VALIDATE-002:** Re-run run-116-104 or a targeted backfill for the 24-hour window → *Expected:* run status = SUCCESS, rows_processed > 0
- **VALIDATE-003:** Inspect cost_per_kg output for a sample of rows; verify no NULLs introduced by the fix → *Expected:* cost_per_kg is a numeric FLOAT64 value, no pipeline re-failure
- **Success Criteria:** run-116-104 status = SUCCESS; rows_processed > 0; cost_per_kg is numeric for all output rows

## Section F — Rollback Considerations (NOT EXECUTED)
- **Reversible:** HIGH
- **Previous Known-Good State:** transforms.sql with CAST(s.weight_kg AS FLOAT64) removed; schema_version v12; run-116-103 SUCCESS
- Revert transforms.sql to prior state: remove CAST(s.weight_kg AS FLOAT64)
- Confirm schema_version reverts to v12
- Re-run run-116-103 to verify restoration to last known good state

## Section G — Safety & Audit
- **Read-only Confirmed:** `True`
- **Changes Applied:** `False`
- **Execution Allowed:** `False`
- **Model:** `nvidia/nemotron-3.5-lightning-30b-a3b`
- **Tokens Used:** `162659`

## Section H — Human Decision
- **Current Status:** `AWAITING_HUMAN_APPROVAL`
- *Awaiting human approval decision.*
