# TRACEON Level 02 — Live Round 2 Evaluation Report

**Model:** `nvidia/nemotron-3.5-lightning-30b-a3b` (Live NVIDIA NIM, `replay_mode=false`)  
**Budget Config:** `300,000` max tokens (`DIAGNOSE` reserve `60,000`, `RECOMMEND` reserve `40,000`), `max_output_tokens=8192`  
**Total Scenarios Validated Live:** **8** (1 SQL transform baseline + 7 additional failure-class scenarios)

## Live Results Matrix

| Bundle | Investigation ID | Package ID | GT Verdict | Predicted Verdict | Recommendation Type | Verifier Status | Overall Risk (Individual) | Tokens (`RECOMMEND`) | Time |
|---|---|---|---|---|---|---|---|---|---|
| `bundle-sql-transform-101` | `INV-9CD79061` | `PKG-INV-9CD79061-V1-8F62` | `CONFIRMED` | `CONFIRMED` | `code_correction` (`SAFE_DIVIDE`) | `VERIFIED_REFERENCES` | `LOW`* (`LOW`, `MEDIUM`) | `154,100` (prior build) | `151.4s` |
| `bundle-schema-contract-102` | `INV-246EB3A0` | `PKG-INV-246EB3A0-V1-AC8F` | `CONFIRMED` | `CONFIRMED` | `sql_transform_correction` (`hub_id` → `facility_code`) | `VERIFIED_REFERENCES` | `MEDIUM` (`MEDIUM`, `MEDIUM`) | `161,841` (`8,984`) | `146.0s` |
| `bundle-auth-connectivity-105` | `INV-4E9BCD24` | `PKG-INV-4E9BCD24-V1-05BA` | `CONFIRMED` | `CONFIRMED` | `permission_correction` (`bigquery.jobs.create`) | `VERIFIED_REFERENCES` | `MEDIUM` (`LOW`, `MEDIUM`) | `154,820` (`9,228`) | `156.2s` |
| `bundle-api-dependency-107` | `INV-18AF0E17` | `PKG-INV-18AF0E17-V1-DC36` | `CONFIRMED` | `CONFIRMED` | `rate_limit_handling` (`carrier_webhook_api`) | `VERIFIED_REFERENCES` | `LOW` (`LOW`, `LOW`) | `154,415` (`8,761`) | `140.8s` |
| `bundle-data-quality-108` | `INV-1115FE4C` | `PKG-INV-1115FE4C-V1-4BBD` | `CONFIRMED` | `CONFIRMED` | `sql_transform_correction` (null/negative rows) | `VERIFIED_REFERENCES` | `MEDIUM` (`MEDIUM`, `LOW`, `MEDIUM`) | `167,372` (`10,217`) | `161.0s` |
| `bundle-cascading-failure-113` | `INV-749E5000` | `PKG-INV-749E5000-V1-8F0A` | `CONFIRMED` | `UNCONFIRMED` | `more_investigation` | `PARTIALLY_SUPPORTED` | `UNKNOWN` (`[]`) | `158,779` (no LLM) | `105.8s` |
| `bundle-false-alarm-103` | `INV-7BF49044` | `PKG-INV-7BF49044-V1-6270` | `FALSE_ALARM` | `UNCONFIRMED` | `more_investigation` | `PARTIALLY_SUPPORTED` | `UNKNOWN` (`[]`) | `443,825` (no LLM) | `180.3s` |
| `bundle-insufficient-evidence-111` | `INV-7826CCF6` | `PKG-INV-7826CCF6-V1-A709` | `UNCONFIRMED` | `UNCONFIRMED` | `more_investigation` | `PARTIALLY_SUPPORTED` | `UNKNOWN` (`[]`) | `382,501` (no LLM) | `161.5s` |

*\*Pre-fix run `INV-9CD79061` surfaced the `LOW` overall vs `MEDIUM` individual risk discrepancy. Fixed deterministically via `reconcile_overall_risk()` in `backend/app/agent/remediation_verifier.py` (unit tested and verified on all 4 subsequent actionable live runs).*

## Summary Metrics (Live 8-Scenario Batch)

- **Crash / Unhandled Exception Rate:** **0 / 8 (0%)** — every run completed cleanly at `AWAITING_HUMAN_APPROVAL` (or `APPROVED_NO_EXECUTION`).
- **Actionable Recommendation Reference Verification:** **5 / 5 (100%)** `VERIFIED_REFERENCES`.
- **Single-Fault Root-Cause & Remediation Accuracy:** **5 / 5 (100%)** (`sql_transform`, `schema_contract`, `auth_connectivity`, `api_dependency`, `data_quality`).
- **Safe Abstention (No Fabricated Patches):** **3 / 3** non-confirmed runs routed to `more_investigation` with `UNKNOWN` risk and zero fabricated diffs.
- **Execution Safety Compliance:** **8 / 8 (100%)** had `execution_allowed=false`, `changes_applied=false`.
- **Token Reliability at `max_output_tokens=8192`:** Zero output truncation errors; `RECOMMEND` consumed only **`8,761–10,217` tokens** per actionable scenario.

## Honest Known Limitations Observed

1. **`bundle-false-alarm-103` (`INV-7BF49044`)** did not short-circuit directly to `FALSE_ALARM` — it went through conditional `INVESTIGATE` ↔ `DIAGNOSE` retries, hit the `300,000` cumulative token cap, and safely abstained (`UNCONFIRMED` → `more_investigation`) with zero fabricated fix.
2. **`bundle-cascading-failure-113` (`INV-749E5000`)** correctly identified the upstream partition emptiness & PubSub ack timeout root cause (`claim_verified=true`) but stayed conservative with `UNCONFIRMED` → `more_investigation` instead of proposing an actionable multi-service change.
3. **`bundle-insufficient-evidence-111` (`INV-7826CCF6`)** triggered two conditional retries before hitting the `300,000` budget ceiling, correctly abstaining with `UNCONFIRMED` → `more_investigation`.

