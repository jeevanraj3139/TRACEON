# TRACEON — Official Hackathon Compliance Report

**Hackathon:** IIT Madras SHAASTRA 2027 — FedEx SMART Center Hackathon  
**Repository:** https://github.com/jeevanraj3139/TRACEON  
**Platform Scope:** Level 01 (Detect, Investigate, Diagnose) + Level 02 (Recommend, Approval Package, Human Approval Gate)

## 1. Mandatory Deliverables Matrix

| # | Official Deliverable | Implementation / Artifact | Verification Method | Status |
|---|---|---|---|---|
| 1 | Working agentic framework + README + one-command setup | `backend/`, `frontend/`, `docker-compose.yml`, `README.md` | `docker compose up -d --build` + live NIM run | **PASS** |
| 2 | Approval packages (JSON + human-readable Markdown) | `approval_packages` table, `/api/investigations/{id}/approval-package`, `/markdown`, `EXAMPLE_APPROVAL_PACKAGE.{json,md}` | Exported live from `INV-9CD79061` | **PASS** |
| 3 | Design document (max 4 pages) | `DESIGN_DOC.md`, `docs/TRACEON_DESIGN_DOCUMENT.pdf` | Rendered via Playwright & verified exact page count (`4`) | **PASS** |
| 4 | Auditable reasoning traces per incident | `TraceEvent`, `ToolCall`, `Evidence`, `AgentExecution`, `/api/investigations/{id}/trace/export?format=json\|markdown` | Tested live JSON + Markdown download | **PASS** |
| 5 | Live demonstration | `LIVE_DEMO_GUIDE.md` + persisted live runs (`INV-9CD79061`, etc.) | End-to-end live NIM execution + Playwright QA | **PASS** |
| 6 | Usage declaration (models, versions, tokens, tools, services) | `USAGE_DECLARATION.md` + `/api/submission/usage-summary` | Verified live versions & aggregate SQLite metrics | **PASS** |

## 2. Official Rules Compliance Matrix

| # | Rule | Enforcement Mechanism | Actual Verification Result | Status |
|---|---|---|---|---|
| 1 | Read-only against investigated systems | 19 read-only tools only; `RECOMMEND` has `tools=[]`; `:ro` Docker bind mount | 348/348 bundle SHA-256 exact match before/after 8 live runs | **PASS** |
| 2 | Mandatory human approval gate | `AWAITING_HUMAN_APPROVAL`; `APPROVE`/`REJECT`/`SEND_BACK` never execute | Tested all 3 live on `INV-9CD79061` (`changes_applied=false`) | **PASS** |
| 3 | No hard-coding to known incidents | Zero incident ID/answer mappings in `backend/app/agents`, `tasks`, `flows` | Static audit + live multi-scenario matrix | **PASS** |
| 4 | Hidden-incident generalization | Isolated `evaluation/ground_truth/`; dynamic scenario generator + `.zip` upload | Tested via randomized seed scenario + live matrix | **PASS** |
| 5 | Evidence-grounded claims | Deterministic verifier (`verifier.py`, `remediation_verifier.py`) | `5/5` single-fault live runs `VERIFIED_REFERENCES` | **PASS** |
| 6 | Reusable framework for new failure classes | 9 YAML playbooks + `generic.yaml` fallback + tool registry | All 10 playbooks load cleanly; 8 failure classes tested live | **PASS** |
| 7 | Untrusted data isolated from instructions | `<untrusted_data>` wrapping + `PROMPT_INJECTION_DETECTED` flags | Unit test `test_injection_detection_and_isolation` | **PASS** |
| 8 | Secrets & PII masked | `redact_text()` prior to persistence, LLM calls, logs, UI, and exports | Unit test `test_redaction_masks_secrets_and_pii` + verifier check | **PASS** |
| 9 | Honest uncertainty reporting | `UNCONFIRMED` → `more_investigation` (`UNKNOWN` risk) | Verified live on `bundle-insufficient-evidence-111` & `bundle-cascading-failure-113` | **PASS** |
| 10 | Model versions, prompts, seeds & config documented | `USAGE_DECLARATION.md` + `/api/submission/usage-summary` | SHA-256 prompt hashes + live versions | **PASS** |
| 11–12 | Open-source attribution & compatible licenses | `THIRD_PARTY_NOTICES.md` | MIT / BSD-3 / Apache-2.0 / ISC / OFL-1.1 / CC BY 4.0 | **PASS** |
| 14–15 | No remediation applied; stops at approval gate | Pydantic `Literal[False]` invariants on `execution_allowed`, `applied`, `executed` | Unit tests + live API checks | **PASS** |

## 3. Honest Known Limitations

- `bundle-false-alarm-103` (`INV-7BF49044`) conservatively escalated through conditional retries before safely abstaining (`UNCONFIRMED` → `more_investigation`) at the `300,000` token cap.
- `bundle-cascading-failure-113` (`INV-749E5000`) found the verified root cause (`claim_verified=true`) but stayed conservative (`UNCONFIRMED` → `more_investigation`).
- CrewAI exposes cumulative total tokens per stage; separate prompt vs. completion splits are not exposed by CrewAI's cumulative summary.
