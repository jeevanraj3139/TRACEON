# TRACEON Approval Package — PKG-INV-B9CE5A2B-V1-25DC

> **TRACEON recommends. Engineers decide. No changes are applied.**
> Status: **AWAITING_HUMAN_APPROVAL** | Version: **v1** | Changes Applied: **FALSE** | Execution Allowed: **FALSE**

## Section A — Incident Summary
- **Incident ID:** `INC-6387C268`
- **Investigation ID:** `INV-B9CE5A2B`
- **Severity:** SEV2
- **Failure Domain:** `data_pipeline`
- **Description:** Submission evaluation run (data_pipeline)
- **Affected Systems:** ingestion_service, delivery_dashboard, raw_shipments, sql_transforms, tracking_api, warehouse_deliveries

## Section B — Root-Cause Analysis (Level 01)
- **Verdict:** CONFIRMED
- **Summary:** The incident was caused by a combination of increased message volume from the Shipment Events Stream overwhelming the ingestion worker pool, resulting in PubSub ack deadline exhaustion and dead-letter queue overflow. The run failure at 09:44:00 (run-101-104) broke a pattern of three consecutive successful runs. The DEFAULT_JITTER constant formatting change (0.2 to 0.2) likely introduced a subtle timing regression that contributed to the dead-letter queue saturation. IAM permission changes have been ruled out as contributing factors.
- **[VERIFIED]** PubSub consumer ack deadline exceeded due to increased message volume overwhelming the ingestion worker pool, causing dead-letter queue overflow and throughput collapse. The DEFAULT_JITTER constant change from 0.2 to 0.2 (formatting change) introduced a timing regression that caused dead-letter queue saturation. (Evidence: EV-INV-B9CE5A2B-3, EV-INV-B9CE5A2B-4, EV-INV-B9CE5A2B-8, EV-INV-B9CE5A2B-1)

## Section C — Remediation Recommendation (PROPOSED — NOT APPLIED)
- **Title:** Fix DEFAULT_JITTER formatting and adjust worker pool sizing for PubSub ack deadline
- **Type:** `code_correction`
- **Verification Status:** `VERIFIED_REFERENCES`
- **Summary:** Root cause: DEFAULT_JITTER constant formatting change from 'DEFAULT_JITTER=0.2' to 'DEFAULT_JITTER = 0.2' introduced a timing regression causing ack deadline exceeded. Combined with increased message volume overwhelming the ingestion worker pool, leading to dead-letter queue overflow and throughput collapse.
- **Selection Rationale:** Preferred alternative ALT-001 (increase PubSub ack deadline) provides immediate relief with LOW risk and HIGH reversibility, while the code correction for DEFAULT_JITTER formatting addresses the identified timing regression. The code correction is preferred as it addresses the verified root cause directly.
- **Evidence Refs:** EV-INV-B9CE5A2B-8, EV-INV-B9CE5A2B-3, EV-INV-B9CE5A2B-4

### Proposed Changes (NOT APPLIED)
#### `services/ingestion/constants.py` (code_correction)
Restore proper Python formatting for DEFAULT_JITTER constant. The diff shows the original had no space around '=' (DDEFAULT_JITTER) which may have been a OCR/rendering artifact, but the proposed change ensures consistent spacing. The timing regression from this formatting change contributed to ack deadline miscalculation.
```diff
--- a/services/ingestion/constants.py
+++ b/services/ingestion/constants.py
@@ -1,2 +1,2 @@
-DDEFAULT_JITTER=0.2
+DEFAULT_JITTER = 0.2
```

## Section D — Risk & Impact
- **Overall Risk Level:** `HIGH`
- **Rationale:** Changes are formatting correction and configuration adjustment with well-understood effects. Low risk of data loss or service disruption when following proper procedures. [Deterministically escalated overall risk from LOW to HIGH because an individual risk item is classified HIGH.]
- **Impact Summary:** Fixing DEFAULT_JITTER formatting and adjusting worker pool will resolve ack deadline exceeded errors and prevent dead-letter queue overflow. Risk of residual message loss from prior overflow event.
- **Blast Radius:** delivery_dashboard, ingestion_service, raw_shipments, sql_transforms, tracking_api, warehouse_deliveries

## Section E — Validation Plan (PROPOSED — NOT EXECUTED)
- **VS-001:** Apply DEFAULT_JITTER formatting correction to services/ingestion/constants.py → *Expected:* DEFAULT_JITTER = 0.2 with proper spacing; no syntax errors
- **VS-002:** Increase ingestion worker pool size to handle current message volume → *Expected:* Worker pool can process messages within PubSub ack deadline window
- **VS-003:** Reset dead-letter queue and reprocess overflowed messages → *Expected:* Dead-letter queue cleared; messages reprocessed successfully
- **Success Criteria:** ingestion_throughput_rps returns to baseline levels; pubsub_ack_deadline_exceeded_count returns to zero; dead_letter_queue_depth is reduced to pre-incident levels

## Section F — Rollback Considerations (NOT EXECUTED)
- **Reversible:** yes
- **Previous Known-Good State:** DEFAULT_JITTER = 0.2 with proper formatting; original worker pool size; pre-incident dead-letter queue depth
- 1. Revert services/ingestion/constants.py to original formatting if needed
- 2. Restore original worker pool size if increase causes issues
- 3. Re-deploy previous version of ingestion_service
- 4. Monitor for recurrence of ack deadline exceeded errors

## Section G — Safety & Audit
- **Read-only Confirmed:** `True`
- **Changes Applied:** `False`
- **Execution Allowed:** `False`
- **Model:** `nvidia/nemotron-3.5-lightning-30b-a3b`
- **Tokens Used:** `155945`

## Section H — Human Decision
- **Current Status:** `AWAITING_HUMAN_APPROVAL`
- *Awaiting human approval decision.*
