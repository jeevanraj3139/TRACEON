# TRACEON Approval Package — PKG-INV-8D4F7739-V1-8972

> **TRACEON recommends. Engineers decide. No changes are applied.**
> Status: **AWAITING_HUMAN_APPROVAL** | Version: **v1** | Changes Applied: **FALSE** | Execution Allowed: **FALSE**

## Section A — Incident Summary
- **Incident ID:** `INC-87B7D9A3`
- **Investigation ID:** `INV-8D4F7739`
- **Severity:** SEV2
- **Failure Domain:** `data_pipeline`
- **Description:** Unseen held-out incident live evaluation
- **Affected Systems:** ingestion_service

## Section B — Root-Cause Analysis (Level 01)
- **Verdict:** CONFIRMED
- **Summary:** Root cause confirmed: Config change v43 increased ingestion batch_size from 5000 to 500000, exceeding the 2Gi memory limit in ingestion pods and causing OOMKilled events. Pipeline log line L4 directly confirms OOMKilled while buffering batch_size=500000. Upstream data volume spike and GCP platform constraints are ruled out by source data sampling and platform status checks respectively. Investigation complete but actual pod memory utilization vs limit remains unverified.
- **[VERIFIED]** Config change v43 increased batch_size from 5000 to 500000, causing memory exhaustion in ingestion pods beyond the 2Gi limit, triggering OOMKilled events. (Evidence: EV-INV-8D4F7739-9, EV-INV-8D4F7739-14)

## Section C — Remediation Recommendation (PROPOSED — NOT APPLIED)
- **Title:** Remediate ingestion_service OOM from batch_size config change v43
- **Type:** `config_correction`
- **Verification Status:** `VERIFIED_REFERENCES`
- **Summary:** Config change v43 increased ingestion batch_size from 5000 to 500000, exceeding 2Gi pod memory limit and causing OOMKilled events. Remediation requires reducing batch_size to safe limit and adding memory safeguards.
- **Selection Rationale:** Reducing batch_size to 5000 is preferred because it directly addresses the verified root cause (batch_size exceeding memory limit), is reversible, requires no additional cluster resources, and restores the pre-v43 safe operating point. Increasing pod memory is a valid alternative but does not fix the underlying config issue and consumes more resources.
- **Evidence Refs:** EV-INV-8D4F7739-9, EV-INV-8D4F7739-14

### Proposed Changes (NOT APPLIED)
#### `services/ingestion/config.yaml` (config_correction)
Reduce batch_size from 500000 to 5000 to fit within 2Gi pod memory limit, preventing OOMKilled events. This matches the pre-v43 safe operating point.
```diff
@@ -1 +1 @@
-ingestion.batch_size: 500000
+ingestion.batch_size: 5000

```

## Section D — Risk & Impact
- **Overall Risk Level:** `MEDIUM`
- **Rationale:** Batch_size reduction is a contained config change with well-understood mechanism and easy reversibility. [Deterministically escalated overall risk from LOW to MEDIUM because an individual risk item is classified MEDIUM.]
- **Impact Summary:** Reducing batch_size from 500000 to 5000 will prevent OOMKilled events but may increase processing frequency. No data loss expected. Incident impacted ingestion_service availability; remediation will restore stability with minor throughput change.
- **Blast Radius:** None

## Section E — Validation Plan (PROPOSED — NOT EXECUTED)
- **VL-001:** Apply batch_size reduction from 500000 to 5000 in ingestion config → *Expected:* No OOMKilled events on pod restart; successful batch processing
- **VL-002:** Restart ingestion pods to apply new config → *Expected:* Pods restart successfully; no OOMKilled events in new cycle
- **VL-003:** Monitor ingestion_throughput_rps and OOMKilled events for 2 pipeline cycles → *Expected:* OOMKilled events at 0; throughput_rps within acceptable range of pre-incident baseline
- **Success Criteria:** No OOMKilled events in next 2 ingestion cycles; rows_processed >= 100000 per pipeline run; ingestion_throughput_rps stable or improved

## Section F — Rollback Considerations (NOT EXECUTED)
- **Reversible:** true
- **Previous Known-Good State:** config version v42 with batch_size=5000, runs run-115-101 through run-115-103 succeeded with 148K-150K rows processed
- Revert ingestion.batch_size from 5000 to 500000 in config
- Restart ingestion pods to apply reverted config
- Monitor for OOMKilled events
- If OOMKilled returns, increase pod memory limit to 4Gi as secondary fallback

## Section G — Safety & Audit
- **Read-only Confirmed:** `True`
- **Changes Applied:** `False`
- **Execution Allowed:** `False`
- **Model:** `nvidia/nemotron-3.5-lightning-30b-a3b`
- **Tokens Used:** `159506`

## Section H — Human Decision
- **Current Status:** `AWAITING_HUMAN_APPROVAL`
- *Awaiting human approval decision.*
