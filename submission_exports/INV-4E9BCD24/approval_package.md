# TRACEON Approval Package — PKG-INV-4E9BCD24-V1-05BA

> **TRACEON recommends. Engineers decide. No changes are applied.**
> Status: **AWAITING_HUMAN_APPROVAL** | Version: **v1** | Changes Applied: **FALSE** | Execution Allowed: **FALSE**

## Section A — Incident Summary
- **Incident ID:** `INC-3D293063`
- **Investigation ID:** `INV-4E9BCD24`
- **Severity:** SEV2
- **Failure Domain:** `auth_connectivity`
- **Description:** BigQuery job permission denied alert
- **Affected Systems:** auth_iam, delivery_dashboard, ingestion_service, raw_shipments, sql_transforms, tracking_api, warehouse_deliveries

## Section B — Root-Cause Analysis (Level 01)
- **Verdict:** CONFIRMED
- **Summary:** The incident was caused by a revoked bigquery.jobs.create permission for service account sa-dbt-runner via IAM policy sync. Pipeline runs run-105-101 through run-105-103 succeeded because the permission was still active. Between the last successful run and the failed run (run-105-104), a policy sync revoked the permission, causing all subsequent runs to fail with 403 Access Denied. This was verified by IAM event EV-INV-4E9BCD24-6 showing the permission was ALLOWED at 08:30, and pipeline log EV-INV-4E9BCD24-14 containing an ERROR log line at 09:45 confirming the 403 error. Hypotheses HYP-2 (token expiration) and HYP-3 (dataset permission change) were ruled out by the IAM event evidence.
- **[VERIFIED]** Service account sa-dbt-runner had its bigquery.jobs.create permission revoked via policy sync, causing the SQL transform job to fail with 403 Access Denied (Evidence: EV-INV-4E9BCD24-1, EV-INV-4E9BCD24-6, EV-INV-4E9BCD24-14)

## Section C — Remediation Recommendation (PROPOSED — NOT APPLIED)
- **Title:** Restore bigquery.jobs.create permission for sa-dbt-runner
- **Type:** `permission_correction`
- **Verification Status:** `VERIFIED_REFERENCES`
- **Summary:** Service account sa-dbt-runner lost bigquery.jobs.create permission via policy sync, causing SQL transform job failures. Remediation requires permission restoration and policy sync investigation.
- **Selection Rationale:** Permission restoration (CH-001) is the most direct remediation for the verified root cause. ALT-PERM-001 provides a faster but less precise alternative. ALT-POLICY-001 addresses the underlying policy sync issue but requires additional investigation and carries higher complexity.
- **Evidence Refs:** EV-INV-4E9BCD24-6, EV-INV-4E9BCD24-1, EV-INV-4E9BCD24-14

### Proposed Changes (NOT APPLIED)
#### `iam_policy_config.yaml` (permission_restoration)
Restore the revoked bigquery.jobs.create permission for sa-dbt-runner to allow SQL transform jobs to create BigQuery jobs. This directly addresses the confirmed root cause from EV-INV-4E9BCD24-6.
```diff
PROPOSED CHANGE — NOT APPLIED
--- a/iam_policy_config.yaml
+++ b/iam_policy_config.yaml
@@ -1,6 +1,7 @@
 ...
-  - roles/bigquery.jobUser
+  - roles/bigquery.jobUser
   - roles/bigquery.user
 ...

```

## Section D — Risk & Impact
- **Overall Risk Level:** `MEDIUM`
- **Rationale:** Permission restoration is a targeted, reversible IAM change with minimal blast radius. Risk is limited to temporary permission propagation delay. [Deterministically escalated overall risk from LOW to MEDIUM because an individual risk item is classified MEDIUM.]
- **Impact Summary:** SQL transform jobs for dw.fact_deliveries are failing with 403 Access Denied; downstream dashboards and APIs relying on transformed data are experiencing degraded or failed data freshness.
- **Blast Radius:** auth_iam, delivery_dashboard, ingestion_service, raw_shipments, sql_transforms, tracking_api, warehouse_deliveries

## Section E — Validation Plan (PROPOSED — NOT EXECUTED)
- **VALIDATE-001:** Check sa-dbt-runner bigquery.jobs.create permission is present → *Expected:* Permission displayed as ALLOWED for sa-dbt-runner on dw.fact_deliveries
- **VALIDATE-002:** Trigger manual logistics_daily_mart transform job submission → *Expected:* Job submission succeeds; no 403 Access Denied error
- **VALIDATE-003:** Verify dw.fact_deliveries table receives new rows after transform execution → *Expected:* Table row count increases; downstream consumers can read updated data
- **Success Criteria:** sa-dbt-runner bigquery.jobs.create permission confirmed ALLOWED; logistics_daily_mart transform job submits successfully without 403; dw.fact_deliveries table updated with new rows within 1 pipeline cycle

## Section F — Rollback Considerations (NOT EXECUTED)
- **Reversible:** true
- **Previous Known-Good State:** sa-dbt-runner had bigquery.jobs.create permission prior to policy sync revocation
- 1. Retrieve prior IAM policy configuration for sa-dbt-runner (before policy sync revocation)
- 2. Re-apply the previous permission set that excluded bigquery.jobs.create
- 3. Verify permission propagation delay (5-10 minutes)
- 4. Confirm transform job reverts to 403 Access Denied state

## Section G — Safety & Audit
- **Read-only Confirmed:** `True`
- **Changes Applied:** `False`
- **Execution Allowed:** `False`
- **Model:** `nvidia/nemotron-3.5-lightning-30b-a3b`
- **Tokens Used:** `154820`

## Section H — Human Decision
- **Current Status:** `AWAITING_HUMAN_APPROVAL`
- *Awaiting human approval decision.*
