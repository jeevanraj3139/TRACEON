# TRACEON Approval Package — PKG-INV-058E4A83-V1-7E51

> **TRACEON recommends. Engineers decide. No changes are applied.**
> Status: **AWAITING_HUMAN_APPROVAL** | Version: **v1** | Changes Applied: **FALSE** | Execution Allowed: **FALSE**

## Section A — Incident Summary
- **Incident ID:** `INC-22D7BA50`
- **Investigation ID:** `INV-058E4A83`
- **Severity:** SEV3
- **Failure Domain:** `app_code`
- **Description:** Submission evaluation run (app_code)
- **Affected Systems:** tracking_api, delivery_dashboard, sql_transforms, warehouse_deliveries

## Section B — Root-Cause Analysis (Level 01)
- **Verdict:** CONFIRMED
- **Summary:** The root cause is a Decimal serialization change in commit e9f0a1b that converts float to Decimal without None handling, causing TypeError when cost_per_kg values are null. Pipeline runs succeed (3 consecutive SUCCESS runs) producing data with null cost_per_kg values from SAFE_DIVIDE, but the Tracking API serializer fails when encountering None values. The 500 error spike on /v1/track requests is a direct downstream symptom. Hypothesis HYP-2 is refuted by pipeline run history and missing metric/log evidence. Carrier webhook API degradation (HYP-3) is ruled out by api_stats showing HEALTHY status.
- **[VERIFIED]** Decimal serialization change in commit e9f0a1b that converts float to Decimal without None handling, causing TypeError on cost_per_kg null values in Tracking API (Evidence: EV-INV-058E4A83-7)

## Section C — Remediation Recommendation (PROPOSED — NOT APPLIED)
- **Title:** Fix Decimal serialization TypeError in tracking_api serializer
- **Type:** `code_correction`
- **Verification Status:** `VERIFIED_REFERENCES`
- **Summary:** Root cause: commit e9f0a1b changed serializer.py to use Decimal(row['cost_per_kg']) without None handling, causing TypeError when cost_per_kg is null from SAFE_DIVIDE. Fix: add None guard to serializer.
- **Selection Rationale:** Code correction in serializer.py is the most direct fix for the verified root cause (commit e9f0a1b). It is low complexity, highly reversible, and addresses the immediate TypeError. SQL fix is complementary but slower to validate.
- **Evidence Refs:** EV-INV-058E4A83-7, EV-INV-058E4A83-12, EV-INV-058E4A83-6

### Proposed Changes (NOT APPLIED)
#### `services/tracking_api/serializer.py` (code_correction)
Add None guard using 'or 0.0' before Decimal conversion, matching the pre-change float handling pattern. This prevents TypeError when cost_per_kg is null from SAFE_DIVIDE.
```diff
--- a/services/tracking_api/serializer.py
+++ b/services/tracking_api/serializer.py
@@ -12,1 +12,1 @@
 - return Decimal(row['cost_per_kg'])
 + return Decimal(row['cost_per_kg'] or 0.0)
```

## Section D — Risk & Impact
- **Overall Risk Level:** `LOW`
- **Rationale:** Simple None guard in serializer; no data migration, schema change, or downtime required.
- **Impact Summary:** Fixes TypeError in tracking_api; no breaking changes.
- **Blast Radius:** delivery_dashboard, sql_transforms, tracking_api, warehouse_deliveries

## Section E — Validation Plan (PROPOSED — NOT EXECUTED)
- **STEP-058E4A83-001:** Apply unified_diff to services/tracking_api/serializer.py → *Expected:* Serializer handles null cost_per_kg without TypeError
- **Success Criteria:** tracking_api returns HTTP 200 for previously failing /v1/track requests

## Section F — Rollback Considerations (NOT EXECUTED)
- **Reversible:** HIGH
- **Previous Known-Good State:** commit a1b2c3d serializer.py with float(row['cost_per_kg'] or 0.0)
- Redeploy tracking_api service using commit a1b2c3d serializer.py
- Verify tracking_api_error_rate decreases
- Monitor for 15 minutes

## Section G — Safety & Audit
- **Read-only Confirmed:** `True`
- **Changes Applied:** `False`
- **Execution Allowed:** `False`
- **Model:** `nvidia/nemotron-3.5-lightning-30b-a3b`
- **Tokens Used:** `152697`

## Section H — Human Decision
- **Current Status:** `AWAITING_HUMAN_APPROVAL`
- *Awaiting human approval decision.*
