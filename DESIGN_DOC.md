# TRACEON — System Design Document (Level 01 + Level 02)

**Event:** IIT Madras SHAASTRA 2027 — FedEx SMART Center Hackathon  
**Repository:** https://github.com/jeevanraj3139/TRACEON  
**Core Principle:** *TRACEON recommends. Engineers decide. No changes are applied.*

---

## 1. Architecture Overview

TRACEON is a strictly read-only, multi-agent incident intelligence platform combining **Level 01** (detection, investigation, root-cause diagnosis) and **Level 02** (remediation recommendation, risk/impact analysis, validation/rollback planning, and versioned human approval packages).

```text
React + TypeScript + Tailwind (Unslop Graphite UI, 14 Pages, React Flow, Recharts)
        │  REST + SSE (Last-Event-ID resume)
        ▼
FastAPI Backend (Pydantic v2, SQLite WAL on persistent volume)
        │
        ▼
CrewAI Flow Orchestrator (IncidentInvestigationFlow + Level2RemediationService)
  INTAKE → OBSERVE & DETECT → (FALSE_ALARM → REPORT → NO_ACTION)
                            → (REAL/UNCERTAIN → INVESTIGATE ⇄ DIAGNOSE)
                            → VERIFY → REPORT
                            → RECOMMEND (tool-free advisor, bounded retry)
                            → APPROVAL PACKAGE (deterministic Sections A–H)
                            → AWAITING_HUMAN_APPROVAL (APPROVE / REJECT / SEND_BACK)
```

---

## 2. Specialized Agent Responsibilities

| Agent | Tools | Responsibility |
|---|---|---|
| `OBSERVE & DETECT` | 6 read-only observability tools | Validate alert signal, filter false alarms (blocked if logs rotated or error markers exist), assign failure domain, severity (`SEV1`–`SEV4`/`NONE`), and first affected component |
| `INVESTIGATE` | 13 read-only diagnostic tools | Generate ≥ 3 competing hypotheses across failure classes, dynamically select tools with duplicate-call blocking, collect redacted evidence, build timeline |
| `DIAGNOSE` | 6 read-only challenge tools | Adversarially challenge leading hypothesis, verify causal chain and timestamps, return structured diagnosis or request bounded follow-up investigation |
| `RECOMMEND` | **0 tools** (`tools=[]`) | Strictly advisory remediation strategist: preferred fix, alternatives comparison, risk/impact assessment, read-only unified diff preview, validation plan, rollback considerations |

---

## 3. Token Budgeting & Context Engineering

TRACEON uses a single cumulative budget tracker (`BudgetTracker`) with **explicit per-stage token reservations** and **compact, deduplicated handoff packets** (`safety/context_budget.py`):

- Default budget: `300,000` cumulative tokens (`DIAGNOSE` reserve: `60,000`, `RECOMMEND` reserve: `40,000`), `18` tool calls, `28` LLM calls, `300s`.
- Output limit: `llm_max_output_tokens = 8192` (sized so structured `RecommendOutput` JSON completes without truncation while remaining well inside the `131,072` model context window).
- Evidence deduplication: removes duplicate `id` / identical same-source hashes **without** merging distinct sources or contradictory observations. Full raw redacted evidence remains persisted in SQLite and visible in Evidence Explorer.
- Bounded recovery: `CONTEXT_OVERFLOW` triggers progressive compaction retries (`level 0 → 1 → 2`); `RATE_LIMIT` respects `Retry-After` with bounded backoff; `AUTH_ERROR`/`MODEL_UNAVAILABLE` fail fast without retry.
- Deterministic Approval Package assembly: Sections A–H are built purely in Python with **zero extra LLM calls**.

---

## 4. Deterministic Verification & Risk Aggregation

LLM outputs are never blindly trusted:
- **Level 01 (`agent/verifier.py`):** Verifies cited `EV-...` IDs exist in the investigation, referenced commit hashes and file paths appear in cited evidence, causal edges respect time ordering + NetworkX dependency paths, and computes a transparent heuristic confidence breakdown.
- **Level 02 (`agent/remediation_verifier.py`):** Validates 12+ deterministic checks (evidence ownership, file/commit grounding, presence of risk/impact/validation/rollback, `execution_allowed=False`, `applied=False`, `executed=False`, and secret/PII redaction).
- **Deterministic Risk Escalation (`reconcile_overall_risk`):** Guarantees `overall_risk_level >= max(individual risk severities)` so a `LOW` overall label can never mask a `MEDIUM`, `HIGH`, or `CRITICAL` individual risk.

---

## 5. Safety Boundaries & Human Approval Gate

- **No execution capability:** There is no execution agent, no deployment agent, no shell tool, no SQL write tool, and no cloud mutation tool.
- **Hard Pydantic enforcement:** `execution_allowed=True`, `applied=True`, and `executed=True` raise `ValidationError` in backend schemas.
- **Read-only evidence isolation:** `data/bundles` is mounted `:ro` in Docker Compose; user-uploaded `.zip` bundles go to a validated writable staging volume (`traceon_uploads`).
- **Pre-persistence redaction & injection guards:** Secrets/PII are masked before SQLite storage and LLM prompts; untrusted logs are isolated in `<untrusted_data>` tags with `PROMPT_INJECTION_DETECTED` flagging.
- **Human decision outcomes:**
  - `APPROVE` → `APPROVED_NO_EXECUTION` (`changes_applied: false`)
  - `REJECT` → `REJECTED` (`changes_applied: false`)
  - `SEND_BACK` → `SEND_BACK` (`changes_applied: false`, full decision & package version history preserved)

---

## 6. Persistence & API Surface

SQLite (WAL mode) mounted inside Docker volume `traceon_db` (`TRACEON_DB_PATH=/app/data/db/traceon.db`) persists `incidents`, `investigations`, `evidence`, `hypotheses`, `tool_calls`, `trace_events`, `reports`, `agent_executions`, `human_reviews`, `evaluation_runs`, `remediation_recommendations`, `approval_packages`, and `approval_decisions`.

All live progress streams via Server-Sent Events (`/api/investigations/{id}/events`) with `Last-Event-ID` resume support.

