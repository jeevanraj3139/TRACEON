# TRACEON Approval Package — PKG-INV-1115FE4C-V1-4BBD

> **TRACEON recommends. Engineers decide. No changes are applied.**
> Status: **AWAITING_HUMAN_APPROVAL** | Version: **v1** | Changes Applied: **FALSE** | Execution Allowed: **FALSE**

## Section A — Incident Summary
- **Incident ID:** `INC-83039CA7`
- **Investigation ID:** `INV-1115FE4C`
- **Severity:** SEV2
- **Failure Domain:** `data_quality`
- **Description:** Unexpected null surge in delivery metrics
- **Affected Systems:** shipment_events

## Section B — Root-Cause Analysis (Level 01)
- **Verdict:** CONFIRMED
- **Summary:** Root cause confirmed: Source data batch for pipeline run-108-104 contained malformed rows with null shipment_id (2 rows) and negative weight_kg values (1 row with -5.0). These rows passed through ingestion into raw.shipments_events but were rejected by sql_transforms NOT NULL constraints during the INSERT INTO ... SELECT operation into dw.fact_deliveries. The failure is isolated to run-108-104, as runs 101-103 with identical config/schema versions succeeded. No evidence of recent ingestion service changes or carrier webhook API malformation. HYP-1 is the definitive root cause with 0.92 confidence supported by 4 independent evidence sources.
- **[VERIFIED]** Source data batch contains malformed rows with null shipment_id and negative weight_kg values, which were rejected by sql_transforms NOT NULL constraints during the INSERT INTO ... SELECT operation in run-108-104. (Evidence: EV-INV-1115FE4C-3, EV-INV-1115FE4C-4, EV-INV-1115FE4C-8, EV-INV-1115FE4C-15)

## Section C — Remediation Recommendation (PROPOSED — NOT APPLIED)
- **Title:** Remediate sql_transforms NOT NULL constraint rejection in logistics_daily_mart
- **Type:** `sql_transform_correction`
- **Verification Status:** `VERIFIED_REFERENCES`
- **Summary:** Source batch contains malformed rows with null shipment_id and negative weight_kg; sql_transforms INSERT INTO ... SELECT enforced NOT NULL constraints, causing run-108-104 to FAIL with 0 rows processed. Fix must ensure valid rows pass while anomalous rows are handled safely.
- **Selection Rationale:** Primary recommendation adds NOT NULL and positive-weight filters to the sql_transform SELECT, diverting anomalous rows to a quality_review audit table. This preserves data integrity, prevents pipeline failure, and maintains downstream compatibility. Alternative ALT-01 (ingestion validation) is preferred only if upstream validation gap is confirmed; ALT-02 (schema relaxation) is rejected due to data integrity risks on a tier1 table.
- **Evidence Refs:** EV-INV-1115FE4C-3, EV-INV-1115FE4C-4, EV-INV-1115FE4C-7, EV-INV-1115FE4C-8

### Proposed Changes (NOT APPLIED)
#### `sql/transforms.sql` (sql_transform_correction)
Added NOT NULL and positive-weight filters to the main SELECT to prevent constraint violations. Added a secondary INSERT to divert anomalous rows to a quality_review audit table, preserving data lineage without blocking the pipeline.
```diff
+-- Model: dw.fact_deliveries (mart_deliveries.sql)
++-- INSERT INTO dw.fact_deliveries (delivery_id, shipment_id, carrier_code, cost_per_kg, sla_met, delivered_at)
++-- SELECT CONCAT(s.shipment_id, '-', s.hub_id) AS delivery_id,
++-- s.shipment_id,
++-- s.carrier_code,
++-- SAFE_DIVIDE(CAST(s.declared_value_usd AS FLOAT64), s.weight_kg) AS cost_per_kg,
++-- TIMESTAMP_DIFF(CURRENT_TIMESTAMP(), s.event_ts, HOUR) <= 24 AS sla_met,
++-- s.event_ts AS delivered_at
++-- FROM raw.shipments_events s
++-- WHERE s.event_ts >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 24 HOUR)
++-- AND s.shipment_id IS NOT NULL
++-- AND s.weight_kg > 0;
++++
++-- -- Anomalous rows diverted to quality_review table for audit
++++
++-- INSERT INTO raw.shipment_events_quality_review (shipment_id, carrier_code, weight_kg, declared_value_usd, event_ts, rejection_reason)
++++
++-- SELECT s.shipment_id, s.carrier_code, s.weight_kg, s.declared_value_usd, s.event_ts, 'NOT_NULL_CONSTRAINT_VIOLATION' AS rejection_reason
++++
++-- FROM raw.shipments_events s
++++
++-- WHERE s.event_ts >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 24 HOUR)
++-- AND (s.shipment_id IS NULL OR s.weight_kg <= 0);
      
```

## Section D — Risk & Impact
- **Overall Risk Level:** `MEDIUM`
- **Rationale:** Change is confined to sql_transforms; quality_review table diversion is auditable and reversible. Risk of data loss is minimal since anomalous rows are captured, not deleted. [Deterministically escalated overall risk from LOW to MEDIUM because an individual risk item is classified MEDIUM.]
- **Impact Summary:** Remediation will allow pipeline to process valid rows while auditing anomalous rows. No downtime expected; quality_review table provides audit trail.
- **Blast Radius:** None

## Section E — Validation Plan (PROPOSED — NOT EXECUTED)
- **VAL-01:** Apply sql_transform_correction to sql/transforms.sql → *Expected:* Pipeline processes valid rows; anomalous rows captured in quality_review
- **VAL-02:** Execute run-108-105 and verify status SUCCESS → *Expected:* run-108-105 status SUCCESS; rows_processed > 0
- **VAL-03:** Verify quality_review table contains diverted anomalous rows → *Expected:* quality_review row count > 0 with rejection_reason NOT_NULL_CONSTRAINT_VIOLATION
- **Success Criteria:** run-108-105 status SUCCESS; rows_processed > 0; quality_review contains diverted anomalous rows; No NULL shipment_id in fact_deliveries output; No negative weight_kg in fact_deliveries output

## Section F — Rollback Considerations (NOT EXECUTED)
- **Reversible:** true
- **Previous Known-Good State:** Original sql/transforms.sql without NOT NULL filters and without quality_review INSERT
- Restore original sql/transforms.sql from git using commit a1b2c3d (last known good commit sha from run_history)
- Re-execute failed run-108-104 to confirm rollback restores pipeline flow
- Investigate source data batch for persistent malformation before re-applying fix

## Section G — Safety & Audit
- **Read-only Confirmed:** `True`
- **Changes Applied:** `False`
- **Execution Allowed:** `False`
- **Model:** `nvidia/nemotron-3.5-lightning-30b-a3b`
- **Tokens Used:** `167372`

## Section H — Human Decision
- **Current Status:** `AWAITING_HUMAN_APPROVAL`
- *Awaiting human approval decision.*
