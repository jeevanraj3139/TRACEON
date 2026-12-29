# TRACEON — Official SHAASTRA 2027 Problem Statement Compliance Audit

**Project:** TRACEON — Autonomous Incident Intelligence (Level 01 + Level 02)  
**Hackathon:** IIT Madras SHAASTRA 2027 — Self-Healing Platform  
**Source of Truth:** Attached official 5-page PDF (`SHAASTRA 2027 Hackathon — Self – Healing Platform`)  
**Repository:** https://github.com/jeevanraj3139/TRACEON  
**Audit Date:** 2026-12-29  
**Baseline Commit:** `dcc708f`

---

## 1. Five Agent Responsibilities (PDF pp. 1–2)

| # | PDF Requirement & Page | Implementation File(s) | Verification | Actual Result | Status | Remaining Limitation |
|---|---|---|---|---|---|---|
| 1 | **Observe and detect** — ingest alerts/logs/metrics/runs/changes; real vs. false alarm; **group related alerts into one incident**; failure domain; **severity justified by business impact, SLA breach, downstream spread**; first affected component *(p. 1)* | `backend/app/agents/observe_detect_agent.py`, `backend/app/tasks/observe_detect_task.py`, `backend/app/agent/triage.py`, `backend/app/flows/routing.py` | Unit tests + live runs (`INV-C936A371`, `INV-8D4F7739`) | Deterministic severity rules (`RULE-FALSE-ALARM`, `RULE-DOWNSTREAM-BLAST`, `RULE-DATA-LOSS`, `RULE-SLA-BREACH`, `RULE-DURATION`); prompt updated to explicitly group related alerts into one incident and justify severity by business impact/SLA/downstream spread | **PASS** *(single-incident bundle grouping)* | Cross-incident alert correlation across separate incoming webhook streams is not implemented beyond a single bundle's alerts. `bundle-false-alarm-103` (`INV-7BF49044`) conservatively abstained (`UNCONFIRMED`) instead of short-circuiting to `FALSE_ALARM`. |
| 2 | **Investigate** — competing hypotheses; gather logs, config, runs, changes, source data, past incidents; timeline; upstream/downstream dependencies; cross-component correlation; record loops *(p. 1)* | `backend/app/agents/investigate_agent.py`, `backend/app/tools/crewai_tools.py`, `backend/app/flows/incident_investigation_flow.py` | `pytest` + live runs | 19 read-only tools, duplicate-call blocking, >= 3 competing hypotheses, conditional `INVESTIGATE ⇄ DIAGNOSE` loop (max 2 cycles) logged as `TraceEvent` records | **PASS** | — |
| 3 | **Diagnose (RCA)** — what/where/why; symptom vs. cause; causal chain; confidence; evidence behind each claim; honest uncertainty + missing evidence *(p. 2)* | `backend/app/agents/diagnose_agent.py`, `backend/app/agent/verifier.py`, `backend/app/safety/context_budget.py` | `test_diagnose_token_budget.py`, `test_phase3_agent_and_verifier.py`, live runs | Deterministic verification of `EV-...` IDs, commit hashes, file paths, chronological order & NetworkX path; heuristic confidence breakdown; missing evidence listed explicitly | **PASS** | `bundle-cascading-failure-113` (`INV-749E5000`) found verified root cause but remained conservative (`UNCONFIRMED → more_investigation`). |
| 4 | **Recommend remediation** — identify repo/file/config; minimal fix labelled **not applied**; risks, impacted components, validation approach, rollback considerations *(p. 2)* | `backend/app/agents/recommend_agent.py`, `backend/app/agent/remediation_verifier.py`, `backend/app/models/remediation.py` | `test_level2_remediation.py`, live runs | Tool-free advisor (`tools=[]`); `reconcile_overall_risk()` prevents LOW masking MEDIUM/HIGH; diffs labelled `PROPOSED CHANGE — NOT APPLIED`; validation/rollback labelled `NOT EXECUTED` | **PASS** | — |
| 5 | **Prepare the approval package** — incident, investigation, RCA, evidence, recommendation, risks; human approves, rejects, or sends back; **hard boundary, nothing changed before it** *(p. 2)* | `backend/app/services/approval_package_builder.py`, `frontend/src/pages/ApprovalPackagePage.tsx`, `backend/app/storage/repository.py` | Pydantic validation + Playwright download audit + live `APPROVE`/`REJECT`/`SEND_BACK` (`INV-9CD79061`) | Complete Sections A–H in JSON & Markdown; one-screen summary + expandable details/evidence links; all 3 decisions preserve `execution_allowed=false`, `changes_applied=false` | **PASS** | — |

---

## 2. Nine Official Failure Classes (PDF pp. 2–3)

All 9 classes exist as YAML playbooks under `backend/app/playbooks/` plus `generic.yaml` fallback (*"Not confined to the given failure classes"*):

1. Data pipeline failures (`data_pipeline.yaml`)
2. Schema or data-contract changes (`schema_contract.yaml`)
3. SQL or transformation errors (`sql_transform.yaml`)
4. GCP service degradation or misconfiguration (`gcp_platform.yaml`)
5. Authentication, permissions, connectivity (`auth_connectivity.yaml`)
6. Infrastructure or configuration changes (`infra_config.yaml`)
7. API failures, rate limits, dependency issues (`api_dependency.yaml`)
8. Data-quality or unexpected source-data conditions (`data_quality.yaml`)
9. Framework or application-code defects (`app_code.yaml`)
10. Unfamiliar / unseen classes (`generic.yaml`)

*Verified by `test_all_playbooks_load_cleanly`. Passing a single unseen held-out live run (`bundle-held-out-1-115` → `INV-8D4F7739`) demonstrates generalization on that scenario and does **not** guarantee correctness on all hidden incidents.*

---

## 3. Eleven Official Rules & Constraints (PDF pp. 3–4)

| # | Official Rule & PDF Page | Implementation / Enforcement | Verification Result | Status | Remaining Limitation |
|---|---|---|---|---|---|
| 1 | **Read-only investigation** — no write/restart/redeploy/permissions; tool endpoints enforce & **attempted writes are logged** *(p. 3)* | `backend/app/tools/registry.py` (`dispatch_tool`), `backend/app/tools/crewai_tools.py`, `docker-compose.yml` (`:ro` mount) | 19 read-only tools only; `RECOMMEND` has `tools=[]`; unauthorized tool calls return `ToolCallStatus.BLOCKED`, save `tool_guard` Evidence + `ToolCall(status="BLOCKED")` + `TraceEvent`; **348/348** `data/bundles/` SHA-256 exact match (`48d285bb...`) | **PASS** | — |
| 2 | **Human approval gate** — every package ends at gate, cannot mark applied *(p. 3)* | `backend/app/models/remediation.py` (`Literal[False]`), `backend/app/services/level2_service.py` | Verified via unit tests + live `APPROVE`, `REJECT`, `SEND_BACK` (`changes_applied=false`) | **PASS** | — |
| 3 | **No hard-coding to known incidents** — no lookup tables keyed on incident IDs, error strings, table names, or expected answers *(p. 3)* | Static audit of `backend/app/**/*.py` | 0 hardcoded incident IDs, table-to-answer mappings, or `EV-...` IDs; `ground_truth` accessed only in `api/routes.py` evaluation endpoint | **PASS** | — |
| 4 | **Evidence grounding** — every RCA claim cites actually retrieved evidence *(p. 3)* | `backend/app/agent/verifier.py`, `backend/app/agent/remediation_verifier.py` | Deterministic check of `EV-...` IDs, commits, file paths; unit tests reject fabricated IDs/commits | **PASS** | — |
| 5 | **Framework-driven design** — playbooks per failure class, generic fallback, documented way to add a new class *(p. 3)* | `backend/app/playbooks/*.yaml`, `loader.py`, `README.md` §4.2, `docs/TRACEON_DESIGN_DOCUMENT.pdf` p. 2 | 9 class playbooks + `generic.yaml` auto-discovered without rewriting agents; documented in both README and Design PDF | **PASS** | — |
| 6 | **Untrusted data handling** — logs/commits/tickets/data treated as data, never instructions; flagged *(p. 3)* | `backend/app/safety/injection.py`, `crewai_tools.py` | `<untrusted_data>` delimiters + `PROMPT_INJECTION_DETECTED` flags verified by `test_injection_detection_and_isolation` | **PASS** | — |
| 7 | **Sensitive data protection** — secrets/tokens/PII masked in package and **never sent outside approved environment** *(p. 3)* | `backend/app/safety/redaction.py`, `remediation_verifier.py` | `redact_text()` runs before persistence, LLM calls, logs & exports; 0 hits across 62 exported files | **PASS (masking)** / **ACTION NEEDED (policy)** | Only redacted summaries leave the container to NVIDIA NIM (`https://integrate.api.nvidia.com/v1`). Team must confirm organizer approval for this external LLM endpoint. |
| 8 | **Honest uncertainty** — low confidence + missing evidence when weak *(p. 4)* | `backend/app/agent/verifier.py`, `backend/app/services/level2_service.py` | Verified live on `bundle-insufficient-evidence-111` (`INV-7826CCF6`) and `bundle-cascading-failure-113` (`INV-749E5000`) | **PASS** | — |
| 9 | **Time and cost budget** — wall-clock limit (proposed 15 min) + declared model/token/tool usage *(p. 4)* | `backend/app/safety/budgets.py`, `docker-compose.yml` | Enforces `300s` (5 min), `300,000` cumulative tokens (`60k` `DIAGNOSE`, `40k` `RECOMMEND`), `18` tools, `28` LLM calls; live runs take ~2.5–3.5 min | **PASS** | CrewAI exposes cumulative total tokens per stage, not separate prompt/completion splits. |
| 10 | **Reproducibility** — document model versions, prompts, seeds, config *(p. 4)* | `USAGE_DECLARATION.md`, `/api/submission/usage-summary` | Documents model ID, runtime versions, SHA-256 prompt hashes, `temperature=0`, budgets, simulator seeds | **PASS** | Live NIM calls with `temperature=0` reduce but do not eliminate minor variance; use Replay Mode for exact bit-for-bit replay. |
| 11 | **Original work and licensing** — built during hackathon; open-source attribution & compatible licenses *(p. 4)* | `THIRD_PARTY_NOTICES.md`, Git history | Attributes CrewAI, FastAPI, React, TypeScript, NetworkX, React Flow, Recharts, `unslop` (CC BY 4.0); honest commit history preserved | **PASS** | — |

---

## 4. Six Mandatory Deliverables (PDF p. 4)

| # | Deliverable & PDF Page | Path / Endpoint | Verification Result | Status | Remaining Limitation |
|---|---|---|---|---|---|
| 1 | **Working agentic framework** — README, one-command setup, instructions for any incident bundle *(p. 4)* | `README.md`, `docker-compose.yml`, `.env.example` | `docker compose up -d --build --wait` documented and verified; `.zip` upload instructions for arbitrary bundles included | **PASS** | — |
| 2 | **Approval packages** — JSON + human-readable **for every practice and evaluation incident** *(p. 4)* | `submission_exports/` (`INDEX.json`, `INDEX.md`, 21 investigation dirs) | **21 completed live runs across all 17/17 unique scenario bundles** exported (JSON + Markdown, incl. **9/9 official failure classes**, `false_alarm-110`, `misleading_change-112`, `prompt_injection_and_secrets-114`, `held_out_1-115`, and `held_out_2-116` `INV-113F24DB` & `INV-32ECC0F8`); **107 files, 0 secrets** | **PASS** *(all 17 distinct eval scenarios)* | 3 extra SQL demo copies are intentionally not exported separately: `bundle-sql-transform-103` (duplicate seed of `sql_transform`, already exported 4× via `101`) and local staging uploads `bundle-sql-transform-202` / `bundle-uploaded-demo-901`. |
| 3 | **Design document (up to 4 pages)** — architecture, framework/templates, how new class is added, tools used, guardrails, known limits *(p. 4)* | `docs/TRACEON_DESIGN_DOCUMENT.pdf` (`189,339` bytes) | Exact **4 pages**; visually inspected; verified website download; covers 50/50 tests, 443k/382k overrun root cause, `8192` nuance, NIM data flow, and simulated vs. live execution | **PASS** | — |
| 4 | **Reasoning traces** — exported step-by-step trace per incident (tools, evidence, hypotheses) *(p. 4)* | `submission_exports/<INV-ID>/trace.{json,md}`, `/api/investigations/{id}/trace/export` | **21 completed live investigations** exported across all 17 distinct scenario bundles with timestamps, tools, evidence IDs, hypotheses, events & decisions | **PASS** *(all 17 distinct eval scenarios)* | Same 3 duplicate/staging SQL demo copies noted above. |
| 5 | **Live demo** — Level 01 + Level 02 *(pp. 4–5)* | `LIVE_DEMO_GUIDE.md`, persisted backup runs (`INV-9CD79061`, `INV-C936A371`, `INV-8D4F7739`, `INV-113F24DB`) | Confirmed live NIM health (`VERIFIED`) + live runs across all 9 failure classes & both held-out scenarios | **PASS** | — |
| 6 | **Usage declaration** — models, versions, token & tool-call totals, external services *(p. 4)* | `USAGE_DECLARATION.md`, `/api/submission/usage-summary`, `submission_exports/<INV-ID>/usage.json` | 25 live investigations (0 replay), **`4,046,355` tokens**, `344` tool calls, `91` LLM calls, `3,202.86s`, `0` retries; external service NVIDIA NIM disclosed | **PASS** | Separate prompt vs. completion token splits unavailable from CrewAI's cumulative summary. |

---

## 5. Gaps Found & Fixed in Final Audit Passes

1. **Design PDF Deliverable 3 gap (PDF p. 4):** Added explicit coverage on Page 2 of `docs/TRACEON_DESIGN_DOCUMENT.pdf` for YAML playbooks, how to add a new failure class without rewriting agents (`generic.yaml` fallback), and core guardrails (including logged `BLOCKED` write attempts). Updated Page 4 with `50/50` full suite, `21/21` targeted regression, `443k`/`382k` overrun explanation, `8192` nuance, NVIDIA NIM external-service flow, and simulated vs. live clarity.
2. **Observe & Detect prompt wording gap (PDF p. 1):** Updated `backend/app/tasks/observe_detect_task.py` to explicitly instruct grouping related alerts into the single incident and justifying severity by business impact, SLA breach, and downstream spread.
3. **Validator robustness fixes surfaced by live runs:**
   - `backend/app/models/remediation.py` (`RollbackPlan`): coerce plain `str` to `[str]` for list fields (recovered `INV-53A15400` Level 02 cleanly as `PKG-INV-53A15400-V2-8B4E`).
   - `backend/app/contracts/investigation_request.py` (`InvestigationRequest`): clamp `cycle_number` into `[1, 2]` (enabling clean completion of `INV-113F24DB` / `bundle-held-out-2-116`).
4. **Submission export coverage:** Exported **21 completed live investigations covering all 17/17 unique evaluation bundles** (107 files in `submission_exports/`, 0 secret hits). Only 3 extra duplicate/staging `sql_transform` copies remain unexported.
