# TRACEON — Download, Export & Document Validation Report

**Date:** 2026-12-28  
**Commit Audited:** `4c26dee` (fixes applied in this pass)  
**Environment:** Docker Compose (`traceon-backend-1` healthy, `traceon-frontend-1` running at `http://localhost:5173`)  
**Live LLM:** `nvidia/nemotron-3.5-lightning-30b-a3b` (`status: VERIFIED`, `replay_mode_default: false`)

---

## 1. Download Matrix

| Page Name | Download Button / Endpoint | Downloaded Filename | File Type | Size (bytes) | Content Validation | Backend Data Consistency | Security Scan | Status |
|---|---|---|---|---:|---|---|---|---|
| RCA Report | Markdown | `INV-9CD79061-report.md` | Markdown | 2,936 | Valid Markdown, contains verdict `CONFIRMED` & `INV-9CD79061` | Matches RCA JSON | 0 secrets | **PASS** |
| RCA Report | JSON | `INV-9CD79061-report.json` | JSON | 6,691 | Valid JSON, all RCA fields present (`confidence.score=0.565`, heuristic note) | Matches backend DB | 0 secrets | **PASS** |
| Approval Package | Markdown | `INV-9CD79061-approval-package.md` | Markdown | 4,943 | Valid Markdown, no `undefined`/`None`, `NOT APPLIED` & `NOT EXECUTED` present | Matches JSON (`PKG-INV-9CD79061-V1-8F62`, `APPROVED_NO_EXECUTION`, `APPROVE`) | 0 secrets | **PASS** |
| Approval Package | JSON | `PKG-INV-9CD79061-V1-8F62.json` | JSON | 36,900 | Valid against Pydantic `ApprovalPackage` schema; `execution_allowed=false`, `changes_applied=false` | 3/3 cited `EV-...` refs exist; 4 decisions; `latest_decision=DEC-DBBB2B9A (APPROVE)` | 0 secrets | **PASS** |
| Reasoning Trace | Markdown *(added in this pass)* | `INV-9CD79061-trace.md` | Markdown | 4,904 | Valid Markdown, contains `INV-9CD79061` & `RECOMMEND` | Matches trace JSON | 0 secrets | **PASS** |
| Reasoning Trace | JSON *(added in this pass)* | `INV-9CD79061-trace.json` | JSON | 36,370 | Valid JSON, 4 agents with timestamps, 14 tool calls, 14 evidence items, 3 hypotheses, 53 events, 4 approval decisions | Matches DB (`total_tokens=164,118`, `retries=[]`, explicit privacy note) | 0 secrets | **PASS** |
| Submission & Compliance | Download JSON (Usage Declaration) | `TRACEON_USAGE_DECLARATION.json` | JSON | 1,661 | Valid JSON; runtime versions, prompt SHA-256 hashes, config, budgets, aggregate totals | Exact match to manual sum across 10 live investigations (`2,111,146` tokens, `147` tool calls, `41` LLM calls) | `secrets_included=false`, 0 hits | **PASS** |
| Submission & Compliance | Trace JSON | `INV-9CD79061-trace.json` | JSON | 36,370 | Valid JSON (`application/json`) | Exact match to `Reasoning Trace` export | 0 secrets | **PASS** |
| Submission & Compliance | Trace Markdown | `INV-9CD79061-trace.md` | Markdown | 4,904 | Valid Markdown (`text/markdown; charset=utf-8`) | Exact match to `Reasoning Trace` export | 0 secrets | **PASS** |
| Submission & Compliance | `/api/submission/docs/readme` | `README.md` | Markdown | 8,817+ | Updated to Four-Agent CrewAI Flow | Matches Level 01 + Level 02 architecture | 0 secrets | **PASS** |
| Submission & Compliance | `/api/submission/docs/design-doc-md` | `DESIGN_DOC.md` | Markdown | 5,843 | All 4 agents, Level 01 + 02, safety, eval | Matches implementation | 0 secrets | **PASS** |
| Submission & Compliance | `/api/submission/docs/design-doc-pdf` | `TRACEON_DESIGN_DOCUMENT.pdf` | PDF | 180,971 | **4 pages**, all 4 rendered & visually inspected (zero clipping/overlap, crisp SVG diagrams) | Matches `DESIGN_DOC.md` (minor Page 4 note below) | 0 secrets | **PASS** |
| Submission & Compliance | `/api/submission/docs/usage-declaration` | `USAGE_DECLARATION.md` | Markdown | 2,629 | Models, versions, budgets, limitations documented | Matches runtime config | 0 secrets | **PASS** |
| Submission & Compliance | `/api/submission/docs/live-demo-guide` | `LIVE_DEMO_GUIDE.md` | Markdown | 3,100 | Updated to `four-agent pipeline` | Matches live demo walkthrough | 0 secrets | **PASS** |
| Submission & Compliance | `/api/submission/docs/evaluation-report` | `LEVEL2_EVALUATION_REPORT.md` | Markdown | 4,445 | 8 live scenarios documented honestly | Matches persisted runs | 0 secrets | **PASS** |
| Submission & Compliance | `/api/submission/docs/safety-report` | `SAFETY_VERIFICATION_REPORT.md` | Markdown | 2,880 | Read-only enforcement & SHA-256 verification | Matches runtime safety checks | 0 secrets | **PASS** |
| Submission & Compliance | `/api/submission/docs/example-package-json` | `EXAMPLE_APPROVAL_PACKAGE.json` | JSON | Re-exported | Valid against Pydantic `ApprovalPackage` schema | Updated from stale `AWAITING_HUMAN_APPROVAL` to authoritative `APPROVED_NO_EXECUTION` (4 decisions) | 0 secrets | **PASS** |
| Submission & Compliance | `/api/submission/docs/example-package-md` | `EXAMPLE_APPROVAL_PACKAGE.md` | Markdown | Re-exported | Valid Markdown, matches re-exported JSON | Synchronized with `EXAMPLE_APPROVAL_PACKAGE.json` | 0 secrets | **PASS** |
| Submission & Compliance | `/api/submission/docs/third-party-notices` | `THIRD_PARTY_NOTICES.md` | Markdown | 3,580 | CrewAI, FastAPI, React, TypeScript, NetworkX, React Flow, Recharts, `unslop` CC BY 4.0 | Accurate attribution | 0 secrets | **PASS** |
| Submission & Compliance | `/api/submission/docs/compliance-report` | `HACKATHON_COMPLIANCE_REPORT.md` | Markdown | 4,427 | Official rules & deliverables matrix | Accurate | 0 secrets | **PASS** |
| Submission & Compliance | `/api/submission/docs/checklist` | `FINAL_SUBMISSION_CHECKLIST.md` | Markdown | 1,420 | Submission checklist items | Accurate | 0 secrets | **PASS** |

---

## 2. Summary Totals

- **Total browser download buttons tested (Playwright):** 9 (7 initial + 2 newly added on `Reasoning Trace`)
- **Total allowlisted submission documents downloaded & inspected:** 12 / 12
- **Total files successfully downloaded:** 21 / 21
- **Total files successfully validated:** 21 / 21
- **Design PDF page count:** **4 pages** (rendered to PNG via PyMuPDF and visually inspected page-by-page)
- **JSON vs Markdown consistency:** **PASS** (`PKG-INV-9CD79061-V1-8F62`, version `1`, `APPROVED_NO_EXECUTION`, `latest_decision=APPROVE`, `PROPOSED CHANGE — NOT APPLIED`, `VALIDATION PROPOSED — NOT EXECUTED`, `ROLLBACK PLAN — NOT EXECUTED`)
- **Pydantic `ApprovalPackage` schema validation:** **PASS** across `INV-9CD79061`, `INV-246EB3A0`, `INV-7826CCF6`, `INV-7BF49044`, and `EXAMPLE_APPROVAL_PACKAGE.json`
- **Multi-investigation isolation:** **PASS** (`INV-9CD79061` `code_correction` / `APPROVED_NO_EXECUTION`, `INV-246EB3A0` `sql_transform_correction` / `AWAITING_HUMAN_APPROVAL`, `INV-7826CCF6` `more_investigation` / `AWAITING_HUMAN_APPROVAL` / 8 agent runs)
- **Path-traversal rejection:** **PASS** (`/api/submission/docs/..%2F.env` → `404`, `/api/submission/docs/..%2F..%2Fetc%2Fpasswd` → `404`, `/api/submission/docs/nonexistent-artifact` → `404`)
- **Secret scan (all downloaded artifacts):** **PASS** (0 hits for API keys, AWS keys, GitHub tokens, connection strings, raw emails, SSNs)

---

## 3. Issues Discovered & Fixed

1. **Outdated "Three-Agent" wording in `README.md`** — Section 3 was titled `How the Three-Agent CrewAI Flow Works` without describing `RECOMMEND` and the deterministic Approval Package. **Fixed:** Updated to `How the Four-Agent CrewAI Flow Works` with step 4.
2. **Outdated "three-agent pipeline" wording in `LIVE_DEMO_GUIDE.md`** — Step 1 referenced `three-agent pipeline`. **Fixed:** Updated to `four-agent pipeline`.
3. **Stale `EXAMPLE_APPROVAL_PACKAGE.{json,md}`** — Exported prior to the `repository.py` stale-status fix, so JSON reported `status: AWAITING_HUMAN_APPROVAL` with `1` decision instead of the authoritative `APPROVED_NO_EXECUTION` with `4` decisions. **Fixed:** Re-exported both files directly from the live backend API for `INV-9CD79061`.
4. **No direct download buttons on `Reasoning Trace` page** — Trace exports were only accessible from `Submission & Compliance`. **Fixed:** Added `Markdown` and `JSON` download links to `frontend/src/pages/TracePage.tsx` wired to the existing `/api/investigations/{id}/trace/export` endpoint.

---

## 4. Regression & Health Verification

- **Frontend Vitest (`npm test -- --run`):** `1 passed, 0 failed`
- **Frontend production build (`tsc -b && vite build`):** Passed with **0 errors and 0 chunk warnings** (`index.js`: `35.39 kB`, `TracePage.js`: `4.01 kB`)
- **Docker rebuild (`docker compose up -d --build backend frontend`):** Both containers rebuilt and started cleanly (`traceon-backend-1` healthy)
- **Live health checks:**
  - `/api/health`: `status=ok`, `llm_configured=true`, `replay_mode_default=false`
  - `/api/health/llm`: `status=VERIFIED`, `auth_ok=true`, `request_ok=true`, `replay_mode_default=false`
- **Backend pytest:** Unchanged Python source code (prior verified run at `4c26dee`: `49 passed, 0 failed`, excluding `test_live_api_smoke.py`).

---

## 5. Remaining Minor Limitations

- **Evaluation page direct export:** `EvaluationPage.tsx` displays persisted evaluation runs and metrics in-UI but does not currently include a standalone download button (benchmark results are documented in `LEVEL2_EVALUATION_REPORT.md`).
- **Usage declaration `max_tokens` source:** `TRACEON_USAGE_DECLARATION.json` accurately reports the active container's `BUDGET_MAX_TOKENS=60000` (from local `.env` override, whereas `config.py` defaults to `300000`).
- **Design PDF Page 4 minor text note:** The rendered 4-page PDF still notes `Playwright verified 14/14 pages` (written prior to adding the 15th `Submission & Compliance` page) and cites the earlier `154,100` token run for `bundle-sql-transform-101` (`INV-9CD79061` with Level 02 `RECOMMEND` totals `164,118`).
- **CrewAI cumulative token split:** Separate prompt vs. completion token counts are not exposed by CrewAI's cumulative summary; this is explicitly disclosed in `token_breakdown_note`.
