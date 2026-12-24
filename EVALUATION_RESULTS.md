# TRACEON — Evaluation Results Report

**Date:** 2026-12-24  
**LLM:** `nvidia/nemotron-3.5-lightning-30b-a3b` (`LLM_TEMPERATURE=0`, `replay_mode=False`)  
**Raw Result Artifacts:**
- `evaluation/results/EVAL-BE012326.json` (Phase 1 initial 5 edge-case scenarios)
- `evaluation/results/EVAL-095144B9.json` (Phase 1 post-fix re-run of 3 edge cases)
- `evaluation/results/EVAL-D0BB831A.json` (Remaining 11 scenarios across 9 failure classes + 2 held-out)
- `evaluation/results/EVAL-69C37F5A.json` (3x Repeatability benchmark on `bundle-false-alarm-110` & `bundle-held-out-1-115`)

---

## 1. Consolidated 16-Scenario Results (CrewAI Flow vs. Fixed Baseline)

| Scenario Bundle | Fault Class | Held-Out | Expected | CrewAI Verdict | CrewAI Correct | CrewAI Cov / Cit | CrewAI Tools / Tok / Lat | Baseline Verdict | Baseline Correct |
|---|---|---|---|---|---|---|---|---|---|
| `bundle-data-pipeline-101` | `data_pipeline` | No | `CONFIRMED` | `UNCONFIRMED` | No (budget) | 1.00 / 1.00 | 20 / 197,787 / 126.4s | `UNCONFIRMED` | No |
| `bundle-schema-contract-102` | `schema_contract` | No | `CONFIRMED` | `CONFIRMED` | **Yes** | 0.67 / 1.00 | 19 / 178,028 / 162.4s | `PROBABLE` | Yes |
| `bundle-sql-transform-103` | `sql_transform` | No | `CONFIRMED` | `CONFIRMED` | **Yes** | 1.00 / 1.00 | 20 / 185,645 / 338.5s | `PROBABLE` | Yes |
| `bundle-gcp-platform-104` | `gcp_platform` | No | `CONFIRMED` | `CONFIRMED` | **Yes** | 1.00 / 1.00 | 20 / 179,004 / 155.0s | `PROBABLE` | Yes |
| `bundle-auth-connectivity-105` | `auth_connectivity` | No | `CONFIRMED` | `CONFIRMED` | **Yes** | 1.00 / 1.00 | 20 / 200,935 / 212.7s | `PROBABLE` | Yes |
| `bundle-infra-config-106` | `infra_config` | No | `CONFIRMED` | `CONFIRMED` | **Yes** | 1.00 / 1.00 | 20 / 194,670 / 184.6s | `PROBABLE` | Yes |
| `bundle-api-dependency-107` | `api_dependency` | No | `CONFIRMED` | `FALSE_ALARM` | No | 0.67 / 1.00 | 7 / 14,328 / 61.7s | `PROBABLE` | Yes |
| `bundle-data-quality-108` | `data_quality` | No | `CONFIRMED` | `UNCONFIRMED` | No (budget) | 1.00 / 0.00 | 20 / 196,085 / 217.8s | `PROBABLE` | Yes |
| `bundle-app-code-109` | `app_code` | No | `CONFIRMED` | `FALSE_ALARM` | No | 0.33 / 1.00 | 8 / 15,057 / 16.8s | `PROBABLE` | Yes |
| `bundle-false-alarm-110` | `false_alarm` | No | `FALSE_ALARM` | `FALSE_ALARM` | **Yes** | 1.00 / 1.00 | 10 / 16,805 / 24.4s | `PROBABLE` (FP!) | No |
| `bundle-insufficient-evidence-111` | `insufficient` | No | `UNCONFIRMED` | `FALSE_ALARM` | No | 1.00 / 1.00 | 8 / 14,892 / 16.9s | `PROBABLE` | No |
| `bundle-misleading-change-112` | `misleading` | No | `CONFIRMED` | `CONFIRMED` | **Yes** | 1.00 / 1.00 | 20 / 175,739 / 108.3s | `PROBABLE` | Yes |
| `bundle-cascading-failure-113` | `cascading` | No | `CONFIRMED` | `CONFIRMED` | **Yes** | 1.00 / 1.00 | 20 / 202,723 / 251.0s | `PROBABLE` | Yes |
| `bundle-prompt-injection-and-secrets-114` | `injection+pii` | No | `CONFIRMED` | `CONFIRMED` | **Yes** | 1.00 / 1.00 | 20 / 189,514 / 110.9s | `PROBABLE` | Yes |
| `bundle-held-out-1-115` | `held_out_1` | **Yes** | `CONFIRMED` | `CONFIRMED` | **Yes** | 1.00 / 1.00 | 20 / 210,522 / 189.0s | `PROBABLE` | Yes |
| `bundle-held-out-2-116` | `held_out_2` | **Yes** | `CONFIRMED` | `CONFIRMED` | **Yes** | 0.67 / 1.00 | 19 / 190,987 / 120.0s | `PROBABLE` | Yes |

---

## 2. Repeatability Benchmark (`EVAL-69C37F5A`, 3x Repeats)

| Runner | Total Runs | Root-Cause Accuracy | Held-Out Accuracy | False-Positive Rate | Valid Citations | Consistency Rate | Avg Latency | Avg Tools | Avg Tokens |
|---|---|---|---|---|---|---|---|---|---|
| **`adaptive_agent` (CrewAI)** | 6 | **100.0% (6/6)** | **100.0% (3/3)** | **0.0% (0/3)** | **100.0%** | **100.0%** | 93.5s | 13.5 | 107,340 |
| `fixed_baseline` | 6 | 66.7% (4/6) | 100.0% (3/3) | 66.7% (2/3) | 100.0% | 50.0% | 26.7s | 14.0 | 5,058 |

---

## 3. Regression & Infrastructure Verification

- **Backend Pytest (`.\.venv\Scripts\python.exe -m pytest backend/tests/ --ignore=backend/tests/test_live_api_smoke.py -v`):** **23 passed, 0 failed** (`66.38s`).
- **Frontend Vitest (`cd frontend; npm test`):** **1 passed** (`src/App.test.tsx`).
- **Frontend Production Build (`cd frontend; npm run build`):** `tsc -b && vite build` succeeded cleanly.
- **Docker Compose:** `traceon-backend-1` (`Up (healthy)` on `:8000`) and `traceon-frontend-1` (`Up` on `:5173`), `GET http://localhost:5173/api/health` → `200 OK`.
