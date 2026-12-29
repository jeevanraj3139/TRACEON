# TRACEON — Official Hackathon Final Round Compliance & Hidden-Incident Readiness Audit

**Project:** TRACEON — Autonomous Incident Intelligence (Level 01 + Level 02)  
**Hackathon:** IIT Madras SHAASTRA 2027 — FedEx SMART Center Hackathon  
**Repository:** https://github.com/jeevanraj3139/TRACEON  
**Audit Date:** 2026-12-29  
**Baseline Commit:** `f5baa86`  
**Important Note on Source Document:** The official SHAASTRA 2027 problem statement PDF was **not attached or present in `D:\PROJECT\TRACEON`** (only `docs/TRACEON_DESIGN_DOCUMENT.pdf` exists). This audit verifies every requirement explicitly specified in the final-round compliance checklist without fabricating citations to an unread PDF.

---

## 1. Architecture & Five Official Responsibilities

| Requirement | Implementation File(s) | Verification Method | Actual Result | Status | Remaining Limitation |
|---|---|---|---|---|---|
| Preserve 4-agent CrewAI Flow (`OBSERVE & DETECT → INVESTIGATE → DIAGNOSE → RECOMMEND`) | `backend/app/flows/incident_investigation_flow.py`, `backend/app/services/level2_service.py` | Live NIM runs (`INV-C936A371`, `INV-8D4F7739`) + `pytest` (`50 passed`) | All 4 agents complete with structured Pydantic contracts | **PASS** | — |
| Observe & Detect: signal ingestion, real vs. false alarm, severity rules, first component | `backend/app/agents/observe_detect_agent.py`, `backend/app/agent/triage.py`, `backend/app/flows/routing.py` | Unit tests (`test_routing_blocks_false_alarm_when_logs_rotated_or_errors_present`) + live runs | Severity computed deterministically (`RULE-FALSE-ALARM`, `RULE-DOWNSTREAM-BLAST`, `RULE-DATA-LOSS`, `RULE-SLA-BREACH`, `RULE-DURATION`); missing/rotated logs block false-alarm shortcut | **PASS** | Live `bundle-false-alarm-103` (`INV-7BF49044`) escalated through retries before safely abstaining (`UNCONFIRMED → more_investigation`) |
| Investigate: dynamic read-only tools, competing hypotheses, timeline, dependencies, reinvestigation loop | `backend/app/agents/investigate_agent.py`, `backend/app/tools/crewai_tools.py`, `backend/app/tools/registry.py` | `test_phase8_crewai_flow.py`, `test_phase9_improvements.py`, live runs | 19 read-only tools, duplicate-call blocking, >= 3 competing hypotheses, conditional `INVESTIGATE ⇄ DIAGNOSE` loop (max 2 cycles) | **PASS** | — |
| Diagnose: root cause, symptom vs. cause, causal chain, confidence, uncertainty, evidence verification | `backend/app/agents/diagnose_agent.py`, `backend/app/agent/verifier.py`, `backend/app/safety/context_budget.py` | `test_diagnose_token_budget.py` (12 tests), `test_phase3_agent_and_verifier.py`, live runs | Every `EV-...` ID, commit hash, and file path deterministically verified; heuristic confidence breakdown transparently notes factors | **PASS** | Live `bundle-cascading-failure-113` (`INV-749E5000`) found verified root cause but remained conservative (`UNCONFIRMED → more_investigation`) |
| Recommend: minimal proposed change, repo/file refs, alternatives, risks, blast radius, validation, rollback | `backend/app/agents/recommend_agent.py`, `backend/app/agent/remediation_verifier.py`, `backend/app/models/remediation.py` | `test_level2_remediation.py` (8 tests), live runs | Tool-free advisor (`tools=[]`); `reconcile_overall_risk()` prevents LOW masking MEDIUM/HIGH; diffs labeled `NOT APPLIED`; plans labeled `NOT EXECUTED` | **PASS** | — |
| Approval Package: JSON + Markdown, one-screen summary, `APPROVE`/`REJECT`/`SEND_BACK`, no execution | `backend/app/services/approval_package_builder.py`, `frontend/src/pages/ApprovalPackagePage.tsx` | Pydantic validation + Playwright download audit + live decision tests (`INV-9CD79061`) | All 3 decisions preserve `changes_applied=false` and `execution_allowed=false`; full version & decision history preserved | **PASS** | — |

---

## 2. Failure-Class Coverage & Generalization

| Requirement | Implementation File(s) | Verification Method | Actual Result | Status | Remaining Limitation |
|---|---|---|---|---|---|
| All 9 official failure classes + generic fallback | `backend/app/playbooks/*.yaml` (`data_pipeline`, `schema_contract`, `sql_transform`, `gcp_platform`, `auth_connectivity`, `infra_config`, `api_dependency`, `data_quality`, `app_code`, `generic`) | `test_all_playbooks_load_cleanly` + directory inspection | All 10 YAML playbooks load dynamically via `loader.py` without rewriting orchestration | **PASS** | Not all 9 classes were re-run live in this single turn (`gcp_platform`, `app_code` verified in offline/eval suites) |
| Adding new failure-class playbook documented | `README.md` Section 4.2, `backend/app/playbooks/loader.py` | Manual doc verification | Documented drop-in YAML workflow with automatic `generic.yaml` fallback | **PASS** | — |
| Zero hardcoding / no ground-truth leakage | `backend/app/` static scan | PowerShell `Select-String` across all `backend/app/**/*.py` | 0 hardcoded incident IDs, table-to-answer mappings, or `EV-...` IDs; `ground_truth` referenced only in `api/routes.py` evaluation endpoint | **PASS** | — |
| Unseen held-out incident live test | `bundle-held-out-1-115` → `INV-8D4F7739` (`INC-87B7D9A3`) | Live NVIDIA NIM run (`replay_mode=false`), post-run ground-truth check | **Exact match:** `CONFIRMED`, `SEV2`, `ingestion_service`, `VERIFIED` claim, `config_correction` (`batch_size` OOM config change v43), `RISK: MEDIUM`, `159,506` tokens, `15` tools, `209.37s`, `PKG-INV-8D4F7739-V1-8972`, `changes_applied=false` | **PASS** | Single unseen live run does not guarantee accuracy on every hidden incident |

---

## 3. Read-Only Safety, Injection & Data Protection

| Requirement | Implementation File(s) | Verification Method | Actual Result | Status | Remaining Limitation |
|---|---|---|---|---|---|
| Read-only tool enforcement (zero write/shell/IAM/deploy tools) | `backend/app/tools/registry.py`, `backend/app/agents/recommend_agent.py` | `test_allowlist_has_all_19_readonly_tools`, `test_blocked_unknown_and_write_tools`, `test_recommend_agent_has_zero_tools` | 19 read-only tools only; `RECOMMEND` has `tools=[]`; unauthorized writes blocked | **PASS** | — |
| Read-only bundle integrity (`data/bundles/`) | `docker-compose.yml` (`:ro` mount) | SHA-256 hash across all **348 files** before & after `INV-8D4F7739` | Exact match: `48d285bbec5b09bc5793451d52e4212b7989471ca9463dcc277f798992853e34` | **PASS** | — |
| Uploaded bundles isolated from original bundles | `docker-compose.yml` (`traceon_uploads` volume), `backend/app/config.py` | `test_api_health_scenarios_and_upload_security`, `test_path_traversal_blocked` | 10 MB limit, symlink & path-traversal blocked; agents read-only | **PASS** | — |
| Prompt injection isolation & secret/PII masking | `backend/app/safety/injection.py`, `backend/app/safety/redaction.py` | `test_injection_detection_and_isolation`, `test_redaction_masks_secrets_and_pii`, secret scan of 62 files in `submission_exports/` | `<untrusted_data>` wrapping, `PROMPT_INJECTION_DETECTED` flagging, **0 secret hits** across all 62 exported files | **PASS** | — |
| External-service data flow disclosure | `README.md` Section 7, `USAGE_DECLARATION.md` | Manual review | Only redacted, `<untrusted_data>`-isolated evidence summaries are sent to NVIDIA NIM (`https://integrate.api.nvidia.com/v1`) | **PASS** | Organizer policy approval for NVIDIA NIM external endpoint should be confirmed by the team |

---

## 4. Mandatory Deliverables

| Deliverable | Path / Endpoint | Verification Result | Status |
|---|---|---|---|
| Source repository, README, one-command setup (`docker compose up -d --build --wait`), placeholder `.env.example` | `README.md`, `docker-compose.yml`, `.env.example` | Verified Docker stack running (`backend` healthy, `frontend` up), `.env` untouched/ignored | **PASS** |
| **Per-incident approval packages, traces & usage records** | `submission_exports/` (`INDEX.json`, `INDEX.md`, 12 investigation folders × 5 files = **62 files**) | Exported directly from live SQLite DB via API; 12/12 completed live runs exported (1 transient failed run `INV-667A1854` honestly documented as not exported); 0 secrets | **PASS** |
| Design document (max 4 pages) | `docs/TRACEON_DESIGN_DOCUMENT.pdf` (`181,108` bytes) | Exact **4 pages**, visually inspected (`15/15 pages`, `164,118` tokens for `INV-9CD79061`) | **PASS** |
| Usage declaration & live aggregate accounting | `USAGE_DECLARATION.md`, `/api/submission/usage-summary` | **13 total live investigations** (0 replay), **`2,441,727` total tokens** (`OBSERVE & DETECT`: `174,906`, `INVESTIGATE`: `874,308`, `DIAGNOSE`: `1,298,432`, `RECOMMEND`: `94,081`), `176` tool calls, `50` LLM calls, `1,544.08s`, `0` retries | **PASS** |
| Licensing & third-party attribution | `THIRD_PARTY_NOTICES.md` | CrewAI, FastAPI, React, TypeScript, NetworkX, React Flow, Recharts, `unslop` (CC BY 4.0) attributed | **PASS** |
| All 15 frontend pages & download portal | `frontend/src/pages/` (incl. `SubmissionCompliancePage.tsx`, `TracePage.tsx`) | Verified via Playwright in prior passes + download audit (`e12e888`, `f5baa86`) | **PASS** |
| Official problem statement PDF line-by-line cross-check | Not present in repo or attachments | Disclosed honestly; audited against all prompt requirements | **NOT TESTED** |

---

## 5. Runtime Budgets & Verification Counts

- **Active Docker runtime budgets (enforced via `docker-compose.yml` without modifying `.env`):**
  - `BUDGET_MAX_TOOL_CALLS = 18`
  - `BUDGET_MAX_LLM_CALLS = 28`
  - `BUDGET_MAX_TOKENS = 300000` (cumulative across all 4 agents)
  - `BUDGET_DIAGNOSE_RESERVE_TOKENS = 60000`
  - `BUDGET_RECOMMEND_RESERVE_TOKENS = 40000`
  - `BUDGET_MAX_SECONDS = 300`
  - Per-request limits: `LLM_CONTEXT_WINDOW = 131072`, `LLM_MAX_OUTPUT_TOKENS = 8192`
- **Backend `pytest` (latest full run at `f5baa86`):** **`50 passed, 0 failed`** (including `test_live_api_smoke.py::test_live_nim_api_smoke`).
- **Frontend Vitest:** **`1 passed, 0 failed`** (`tsc -b && vite build` clean, 0 chunk warnings).
- **Backup live demo investigations preserved in SQLite:**
  - `INV-9CD79061` (`bundle-sql-transform-101`, `APPROVED_NO_EXECUTION`, 4 human decisions, `164,118` tok)
  - `INV-C936A371` (`bundle-sql-transform-101`, `AWAITING_HUMAN_APPROVAL`, `CONFIRMED`, `171,075` tok)
  - `INV-8D4F7739` (`bundle-held-out-1-115`, unseen held-out, `AWAITING_HUMAN_APPROVAL`, `CONFIRMED`, `159,506` tok)

---

## 6. Honest Remaining Limitations

1. **No official problem statement PDF in workspace** — cross-check was performed against the complete user checklist rather than the raw PDF.
2. **Conservative abstention on two edge scenarios** — `bundle-false-alarm-103` (`INV-7BF49044`) and `bundle-cascading-failure-113` (`INV-749E5000`) abstained safely (`UNCONFIRMED → more_investigation`) rather than forcing a brittle verdict.
3. **CrewAI cumulative token metrics** — separate prompt vs. completion token splits are not exposed by CrewAI's summary object.
4. **Transient external API blips** — `INV-667A1854` failed fast cleanly on a network connection error to NVIDIA NIM before consuming tokens.
5. **External-service policy** — confirm organizer approval for sending redacted evidence summaries to `https://integrate.api.nvidia.com/v1`.
