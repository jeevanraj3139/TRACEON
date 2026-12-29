# TRACEON Approval Package — PKG-INV-18AF0E17-V1-DC36

> **TRACEON recommends. Engineers decide. No changes are applied.**
> Status: **AWAITING_HUMAN_APPROVAL** | Version: **v1** | Changes Applied: **FALSE** | Execution Allowed: **FALSE**

## Section A — Incident Summary
- **Incident ID:** `INC-A5F29CD2`
- **Investigation ID:** `INV-18AF0E17`
- **Severity:** SEV2
- **Failure Domain:** `api_dependency`
- **Description:** Carrier webhook API error spike
- **Affected Systems:** carrier_webhook_api, delivery_dashboard, ingestion_service, raw_shipments, sql_transforms, tracking_api, warehouse_deliveries

## Section B — Root-Cause Analysis (Level 01)
- **Verdict:** CONFIRMED
- **Summary:** The incident was caused by external carrier webhook API degradation with 42% error rate and 4800ms p95 latency, which propagated to tracking_api via upstream enrichment failure. Application log EV-INV-18AF0E17-5 directly attributes tracking_api degradation to carrier_webhook_api 5xx/429 errors. api_stats EV-INV-18AF0E17-6 confirms carrier_webhook_api DEGRADED status. HYP-2 (ingestion_service configuration) and HYP-3 (tracking_api schema change) were ruled out by evidence showing tracking_api health and explicit upstream attribution. Remaining uncertainty around the exact carrier-side cause prevents 100% confidence, but the dependency chain is well-established.
- **[VERIFIED]** External carrier webhook API rate limiting and 5xx errors caused tracking_api degradation via upstream enrichment failure (Evidence: EV-INV-18AF0E17-1, EV-INV-18AF0E17-5, EV-INV-18AF0E17-6)

## Section C — Remediation Recommendation (PROPOSED — NOT APPLIED)
- **Title:** Rate Limit Handling for carrier_webhook_api Enrichment Degradation
- **Type:** `rate_limit_handling`
- **Verification Status:** `VERIFIED_REFERENCES`
- **Summary:** External carrier webhook API rate limiting (42% error rate, 4800ms p95 latency) caused upstream enrichment failure, degrading tracking_api via dependency path carrier_webhook_api -> ingestion_service -> raw_shipments -> sql_transforms -> warehouse_deliveries -> tracking_api. Missing evidence on root cause of error rate requires rate limit handling remediation.
- **Selection Rationale:** ALT-RLH-001 (exponential backoff with jitter) is preferred as it directly addresses the retry burst pattern contributing to carrier_webhook_api pressure with LOW risk and HIGH reversibility, requiring only a constant change versus the HIGH complexity of a full circuit breaker implementation.
- **Evidence Refs:** EV-INV-18AF0E17-1, EV-INV-18AF0E17-5, EV-INV-18AF0E17-6

### Proposed Changes (NOT APPLIED)
#### `services/ingestion/constants.py` (code_correction)
Increase DEFAULT_JITTER from 0.2s to 2.0s in ingestion_service retry backoff constants to reduce burst pressure on carrier_webhook_api during recovery, aligning with git_diff evidence EV-INV-18AF0E17-10 showing recent constant formatting change.
```diff
--- a/services/ingestion/constants.py
+++ b/services/ingestion/constants.py
@@ -1,2 +1,2 @@
 -DEFAULT_JITTER=0.2
 +DEFAULT_JITTER = 2.0
```

## Section D — Risk & Impact
- **Overall Risk Level:** `LOW`
- **Rationale:** Changing a retry jitter constant in ingestion_service is a low-risk code correction with immediate reversibility. Risk is limited to potential over-slowing of retries if jitter is too high, which is easily adjustable.
- **Impact Summary:** Rate limit handling remediation targets ingestion_service retry behavior to reduce carrier_webhook_api pressure. Impact is localized to ingestion and tracking APIs.
- **Blast Radius:** carrier_webhook_api, delivery_dashboard, ingestion_service, raw_shipments, sql_transforms, tracking_api, warehouse_deliveries

## Section E — Validation Plan (PROPOSED — NOT EXECUTED)
- **STEP-001:** Apply DEFAULT_JITTER change from 0.2 to 2.0 in services/ingestion/constants.py → *Expected:* Carrier API error rate decreases; tracking_api p95 latency improves
- **STEP-002:** Deploy change via canary to 10% of ingestion_service instances → *Expected:* Error rate trend stabilizes without increasing latency significantly
- **STEP-003:** Monitor carrier_webhook_api error_rate_5xx and p95_latency_ms for 30 minutes post-deploy → *Expected:* error_rate_5xx trends toward 0; p95_latency_ms trends toward baseline <500ms
- **Success Criteria:** carrier_webhook_api error_rate_5xx decreases from 0.42 toward 0.05; tracking_api p95_latency_ms returns to <50ms baseline; warehouse_deliveries freshness_lag_minutes does not increase

## Section F — Rollback Considerations (NOT EXECUTED)
- **Reversible:** HIGH
- **Previous Known-Good State:** DEFAULT_JITTER=0.2 in services/ingestion/constants.py (commit b4e5f6a, EV-INV-18AF0E17-9)
- Revert DEFAULT_JITTER from 2.0 back to 0.2 in services/ingestion/constants.py
- Redeploy ingestion_service with reverted constant
- Monitor tracking_api p95 latency for recovery to baseline
- Validate warehouse_deliveries freshness_lag_minutes returns to pre-change level

## Section G — Safety & Audit
- **Read-only Confirmed:** `True`
- **Changes Applied:** `False`
- **Execution Allowed:** `False`
- **Model:** `nvidia/nemotron-3.5-lightning-30b-a3b`
- **Tokens Used:** `154415`

## Section H — Human Decision
- **Current Status:** `AWAITING_HUMAN_APPROVAL`
- *Awaiting human approval decision.*
