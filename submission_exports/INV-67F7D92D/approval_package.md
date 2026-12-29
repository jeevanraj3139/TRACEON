# TRACEON Approval Package — PKG-INV-67F7D92D-V1-F3FC

> **TRACEON recommends. Engineers decide. No changes are applied.**
> Status: **AWAITING_HUMAN_APPROVAL** | Version: **v1** | Changes Applied: **FALSE** | Execution Allowed: **FALSE**

## Section A — Incident Summary
- **Incident ID:** `INC-9EF9DE86`
- **Investigation ID:** `INV-67F7D92D`
- **Severity:** SEV2
- **Failure Domain:** `auth_connectivity`
- **Description:** Submission evaluation run (misleading_change)
- **Affected Systems:** auth_iam, delivery_dashboard, ingestion_service, raw_shipments, sql_transforms, tracking_api, warehouse_deliveries

## Section B — Root-Cause Analysis (Level 01)
- **Verdict:** CONFIRMED
- **Summary:** The incident was caused by an IAM policy revocation that removed the bigquery.jobs.create permission from service account sa-dbt-runner. This prevented the SQL transform job from creating BigQuery jobs, resulting in a 403 Access Denied error. The timeline shows the policy revocation occurred before 08:30, the last successful run was at 09:00, and the first failure occurred at 09:44. Multiple evidence streams (alert, run history, IAM events, pipeline logs) consistently point to this IAM policy change as the root cause. Hypothesis HYP-2 (config change) was ruled out by run history showing identical config version v42 succeeded in prior runs.
- **[VERIFIED]** IAM policy revocation for service account sa-dbt-runner removed bigquery.jobs.create permission, causing SQL transform job to fail with 403 Access Denied (Evidence: EV-INV-67F7D92D-1, EV-INV-67F7D92D-3, EV-INV-67F7D92D-6)

## Section C — Remediation Recommendation (PROPOSED — NOT APPLIED)
- **Title:** IAM Policy Permission Restoration for sa-dbt-runner
- **Type:** `permission_correction`
- **Verification Status:** `VERIFIED_REFERENCES`
- **Summary:** Restore bigquery.jobs.create permission for service account sa-dbt-runner revoked by policy sync at 2026-12-20T09:40:00+00:00, causing SQL transform job failure with 403 Access Denied.
- **Selection Rationale:** Preferred alternative ALT-PERM-002 investigates the policy sync mechanism to prevent future revocations, while immediate permission restoration via ALT-PERM-001 (bigquery.jobs.create grant) addresses the active failure. Both are needed: immediate fix first, then systemic investigation.
- **Evidence Refs:** EV-INV-67F7D92D-6, EV-INV-67F7D92D-10, EV-INV-67F7D92D-11

### Proposed Changes (NOT APPLIED)
#### `iam_policy_sa-dbt-runner` (permission_grant)
Grant bigquery.jobs.create permission to sa-dbt-runner to restore SQL transform job functionality. The revocation was caused by policy sync at 2026-12-20T09:40:00+00:00 per EV-INV-67F7D92D-6.
```diff
PROPOSED CHANGE — NOT APPLIED
--- a/iam_policy_sa-dbt-runner
+++ b/iam_policy_sa-dbt-runner
@@ -1 +1,2 @@
-roles/bigquery.jobUser
+roles/bigquery.jobUser
+roles/bigquery.jobs.create

```

## Section D — Risk & Impact
- **Overall Risk Level:** `HIGH`
- **Rationale:** Permission restoration grants least-privilege access; alternative role assignment carries excess privileges; investigation is read-only until policy changes applied. [Deterministically escalated overall risk from LOW to HIGH because an individual risk item is classified HIGH.]
- **Impact Summary:** Restoring bigquery.jobs.create permission resolves the 403 Access Denied error for SQL transform jobs.
- **Blast Radius:** auth_iam, delivery_dashboard, ingestion_service, raw_shipments, sql_transforms, tracking_api, warehouse_deliveries

## Section E — Validation Plan (PROPOSED — NOT EXECUTED)
- **VALIDATE-001:** Run logistics_daily_mart pipeline test job → *Expected:* Pipeline run succeeds; dw.fact_deliveries written; no 403 error
- **Success Criteria:** logistics_daily_mart pipeline run succeeds with rows_processed > 0; No 403 Access Denied errors in sql_transform logs; dw.fact_deliveries populated within expected SLA

## Section F — Rollback Considerations (NOT EXECUTED)
- **Reversible:** true
- **Previous Known-Good State:** IAM policy with roles/bigquery.jobUser only (before bigquery.jobs.create addition)
- 1. Revert IAM policy to previous state (roles/bigquery.jobUser only)
- 2. Trigger re-run of failed pipeline runs to confirm recurrence
- 3. Validate root cause re-emerges (403 Access Denied)

## Section G — Safety & Audit
- **Read-only Confirmed:** `True`
- **Changes Applied:** `False`
- **Execution Allowed:** `False`
- **Model:** `nvidia/nemotron-3.5-lightning-30b-a3b`
- **Tokens Used:** `159116`

## Section H — Human Decision
- **Current Status:** `AWAITING_HUMAN_APPROVAL`
- *Awaiting human approval decision.*
