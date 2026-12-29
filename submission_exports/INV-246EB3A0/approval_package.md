# TRACEON Approval Package — PKG-INV-246EB3A0-V1-AC8F

> **TRACEON recommends. Engineers decide. No changes are applied.**
> Status: **AWAITING_HUMAN_APPROVAL** | Version: **v1** | Changes Applied: **FALSE** | Execution Allowed: **FALSE**

## Section A — Incident Summary
- **Incident ID:** `INC-E3FEEB71`
- **Investigation ID:** `INV-246EB3A0`
- **Severity:** SEV2
- **Failure Domain:** `schema_contract`
- **Description:** Downstream schema mismatch on shipments ingestion
- **Affected Systems:** mart_deliveries.sql transform

## Section B — Root-Cause Analysis (Level 01)
- **Verdict:** CONFIRMED
- **Summary:** The incident was caused by a schema evolution in raw.shipments_events (commit d1e2f3a) that replaced the hub_id column with facility_code in version v13, while the mart_deliveries.sql transform continued to reference hub_id on line 4. Three consecutive successful runs used schema v12 which still contained hub_id. When the pipeline was run with schema v13, the column resolution failed. The root cause is a schema-transform mismatch, not a code change or pipeline configuration drift.
- **[VERIFIED]** Schema evolution broke column reference: raw.shipments_events table underwent DDL change in commit d1e2f3a that replaced hub_id column with facility_code column in schema version v13, while mart_deliveries.sql transform still references hub_id on line 4. (Evidence: EV-INV-246EB3A0-6, EV-INV-246EB3A0-7, EV-INV-246EB3A0-11)

## Section C — Remediation Recommendation (PROPOSED — NOT APPLIED)
- **Title:** Fix mart_deliveries.sql column reference after schema evolution
- **Type:** `sql_transform_correction`
- **Verification Status:** `VERIFIED_REFERENCES`
- **Summary:** Schema v13 replaced hub_id with facility_code in raw.shipments_events; mart_deliveries.sql line 4 still references hub_id causing column resolution failure. Fix requires updating the SQL transform to use facility_code instead of hub_id.
- **Selection Rationale:** Direct code correction is preferred over view alias because it addresses the root cause (column reference mismatch) with minimal change and no indirection. The view alternative preserves backward compatibility but defers the schema mismatch and adds operational overhead.
- **Evidence Refs:** EV-INV-246EB3A0-6, EV-INV-246EB3A0-7, EV-INV-246EB3A0-8, EV-INV-246EB3A0-11

### Proposed Changes (NOT APPLIED)
#### `sql/transforms.sql:L4` (sql_transform_correction)
Replace hub_id reference with facility_code to match schema v13 column rename. This is the minimal change to restore transform functionality.
```diff
@@ -1 +1 @@
-CONCAT(s.shipment_id, '-', s.hub_id) AS delivery_id
+CONCAT(s.shipment_id, '-', s.facility_code) AS delivery_id
```

## Section D — Risk & Impact
- **Overall Risk Level:** `MEDIUM`
- **Rationale:** Change is a single identifier swap in a SQL transform; risk is limited to incorrect results if facility_code values are sparse or semantically different. [Deterministically escalated overall risk from LOW to MEDIUM because an individual risk item is classified MEDIUM.]
- **Impact Summary:** Transform failure blocks the logistics_daily_mart pipeline; fixing the column reference restores data flow.
- **Blast Radius:** None

## Section E — Validation Plan (PROPOSED — NOT EXECUTED)
- **VL-001:** Apply the SQL transform correction to mart_deliveries.sql line 4 → *Expected:* Transform compiles without column resolution error
- **VL-002:** Re-run the logistics_daily_mart pipeline → *Expected:* Pipeline status SUCCESS with rows_processed > 0
- **VL-003:** Validate fact_deliveries row count and data quality → *Expected:* Row count matches expected volume; delivery_id values are valid concatenations
- **Success Criteria:** Pipeline status SUCCESS; rows_processed > 0; facility_code IS NOT NULL for > 95% of rows

## Section F — Rollback Considerations (NOT EXECUTED)
- **Reversible:** yes
- **Previous Known-Good State:** mart_deliveries.sql with hub_id reference; schema v12 active; pipeline runs SUCCESS under v12
- Restore mart_deliveries.sql line 4 to CONCAT(s.shipment_id, '-', s.hub_id) AS delivery_id
- Revert schema version reference or ensure pipeline runs under schema v12 if possible
- Re-run pipeline to confirm restoration to last known good state

## Section G — Safety & Audit
- **Read-only Confirmed:** `True`
- **Changes Applied:** `False`
- **Execution Allowed:** `False`
- **Model:** `nvidia/nemotron-3.5-lightning-30b-a3b`
- **Tokens Used:** `161841`

## Section H — Human Decision
- **Current Status:** `AWAITING_HUMAN_APPROVAL`
- *Awaiting human approval decision.*
