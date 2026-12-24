# TRACEON — Baseline Comparison Report

**Date:** 2026-12-24  
**Model:** `nvidia/nemotron-3.5-lightning-30b-a3b` (`replay_mode=False`)  
**Systems Compared:**
- **A. TRACEON CrewAI Workflow (`adaptive_agent`):** 3-agent CrewAI Flow (`OBSERVE & DETECT` → `INVESTIGATE` ↔ `DIAGNOSE`) with conditional routing, hypothesis competition, and adversarial challenge.
- **B. Fixed-Sequence Baseline (`fixed_baseline`):** Calls 14 tools in a fixed hardcoded order (`FixedBaselineRunner`) and synthesizes a single-pass report using the same LLM and deterministic verifier.

---

## 1. Aggregate Comparison Across All 16 Unique Scenarios

*(Combined from live evaluation runs `EVAL-BE012326`, `EVAL-095144B9`, and `EVAL-D0BB831A` using the latest post-fix CrewAI Flow runs.)*

| Metric | TRACEON CrewAI (`adaptive_agent`) | Fixed Baseline (`fixed_baseline`) | Winner / Observation |
|---|---|---|---|
| **Scenarios Correct (16 total)** | **11 / 16 (68.8%)** | **12 / 16 (75.0%)** | Baseline higher on raw count due to `app_code`/`api_dependency` triage misses |
| **Held-Out Accuracy (2 scenarios)** | **2 / 2 (100.0%)** | **2 / 2 (100.0%)** | Tie (`held_out_1`, `held_out_2`) |
| **False-Positive Rate (False Alarm)** | **0.0% (0 / 1)** | **100.0% (1 / 1)** | **TRACEON** — baseline falsely flagged holiday spike as `PROBABLE` incident |
| **Abstention Accuracy (Insufficient)** | **0.0% (0 / 1)** | **0.0% (0 / 1)** | Both failed (`adaptive_agent`→`FALSE_ALARM`, `baseline`→`PROBABLE`) |
| **Verdict Strength on True Incidents** | **`CONFIRMED`** on all 10 diagnosed real incidents | **`PROBABLE`** only (never `CONFIRMED`) | **TRACEON** — performs adversarial challenge |
| **Valid Citation Ratio** | **93.8%** (15/16) | **93.8%** (15/16) | Tie (both use deterministic verifier) |
| **Avg Tool Calls** | **16.6** | **14.0** | Baseline fixed at 14; TRACEON adapts (8–10 on false alarms, 19–20 on deep faults) |
| **Avg Latency** | **146.4s** | **24.2s** | Baseline ~6x faster (single LLM synthesis vs multi-agent CrewAI loop) |
| **Avg Tokens** | **144,327** | **5,467** | Baseline ~26x fewer tokens |

---

## 2. Where TRACEON Wins vs. Where Baseline Wins

### Where TRACEON Wins
1. **False-Alarm Discrimination (`0%` vs `100%` FPR):** `OBSERVE & DETECT` inspects metrics vs. baselines and run statuses before launching deep investigation, correctly stopping at `FALSE_ALARM` in `24.4s` / `10` tools. `fixed_baseline` blindly runs all 14 tools and produces a false-positive `PROBABLE` incident report.
2. **Adversarial Verification (`CONFIRMED` vs `PROBABLE`):** `DIAGNOSE` actively challenges the leading hypothesis and verifies causal chains, achieving `CONFIRMED` verdicts on `sql_transform`, `schema_contract`, `gcp_platform`, `auth_connectivity`, `infra_config`, `cascading_failure`, `misleading_change`, `prompt_injection_and_secrets`, `held_out_1`, and `held_out_2`.
3. **Evidence Coverage on Adversarial Noise (`prompt_injection_and_secrets`):** `adaptive_agent` achieved `1.00` required evidence coverage vs `0.75` for `fixed_baseline`.

### Where Baseline Wins (Honest Assessment)
1. **Latency & Token Cost:** `fixed_baseline` uses a single LLM report-synthesis call (`~24s`, `~5.5k` tokens) whereas CrewAI's multi-turn ReAct/tool-calling loop across 3 agents averages `~146s` and `~144k` tokens.
2. **Application-Only Faults (`api_dependency`, `app_code`):** On `bundle-api-dependency-107` and `bundle-app-code-109`, `runs.json` showed all `SUCCESS` (the fault was in `application.log` and `api_dependency_stats`, not pipeline runs). `OBSERVE & DETECT` prematurely classified both as `FALSE_ALARM`, whereas `fixed_baseline` unconditionally ran `search_application_logs` and `get_api_dependency_stats` and diagnosed both (`PROBABLE`).
