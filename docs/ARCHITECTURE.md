# TRACEON — Autonomous Incident Intelligence (Level 01) Architecture

## 1. System Overview

TRACEON is an autonomous Level 01 incident intelligence platform (Observe, Detect, Investigate, Diagnose) for a simulated logistics data platform. Given an abnormal signal, an adaptive Python orchestrator inspects read-only evidence bundles, formulates competing root-cause hypotheses, selects discriminating tools, actively challenges its leading hypothesis, verifies every claim deterministically, and produces an evidence-backed diagnostic report for human review.

**Boundary:** Level 01 ends at `AWAITING_HUMAN_REVIEW`. No remediation actions exist or are executed.

## 2. Layered Architecture

```
+-------------------------------------------------------------------+
| Frontend (React + TypeScript + Vite + Tailwind + React Flow)      |
|  Overview | Workspace | Live Investigation | Hypotheses | Evidence|
|  Causal Graph | RCA Report | Reasoning Trace | Evaluation         |
+---------------------------------+---------------------------------+
                                  | REST + SSE (with Last-Event-ID)
+---------------------------------v---------------------------------+
| Backend API (FastAPI + Pydantic v2)                               |
|  Routes: /incidents, /investigations, /scenarios, /evaluation     |
+---------------------------------+---------------------------------+
                                  |
+---------------------------------v---------------------------------+
| Agent Orchestrator (Custom State Machine)                         |
|  INTAKE -> TRIAGE -> HYPOTHESIZE -> PLAN -> ACT -> EVALUATE       |
|  -> (PLAN | CHALLENGE) -> VERIFY -> REPORT -> AWAITING_HUMAN_REVIEW|
|                                                                   |
|  +--------------+  +-------------+  +--------------------------+  |
|  | Playbooks    |  | LLM Client  |  | Deterministic Verifier   |  |
|  | (9+1 YAML)   |  | (NIM/Replay)|  | (Citations, Causal, Conf)|  |
|  +--------------+  +-------------+  +--------------------------+  |
+---------------------------------+---------------------------------+
                                  | Allowlisted Read-Only Tools
+---------------------------------v---------------------------------+
| Safety Layer & Tools (19 Read-Only Tools)                         |
|  Path traversal guard | Redaction | Injection isolation | Budgets |
+---------------------------------+---------------------------------+
                                  | Read-only handle / RO mount
+---------------------------------v---------------------------------+
| Data & Storage                                                    |
|  data/bundles/ (JSON/YAML/SQL/Logs)  |  SQLite (app state/traces) |
|  evaluation/ (ground truth, isolated from tools & LLM)            |
+-------------------------------------------------------------------+
```

## 3. Core Components

- **Storage (`backend/app/storage/`):** SQLite database storing `incidents`, `investigations`, `evidence`, `hypotheses`, `tool_calls`, `trace_events`, `reports`, `human_reviews`, and `evaluation_runs`.
- **Safety (`backend/app/safety/`):**
  - `redaction.py`: Masks API keys, tokens, passwords, connection strings, emails, phone numbers, and SSNs before storage, LLM calls, logs, or UI display.
  - `injection.py`: Detects prompt-injection patterns in untrusted data, flags them (`trust_flags`), and wraps untrusted content in strict XML-like data delimiters.
  - `paths.py`: Enforces canonical path resolution within the allowed bundle root; rejects `..`, symlinks escaping root, and arbitrary queries.
  - `budgets.py`: Tracks and enforces `max_tool_calls=15`, `max_llm_calls=25`, `max_tokens=60000`, `max_seconds=180`.
- **Tools (`backend/app/tools/`):** 19 typed, read-only tools registered in an explicit allowlist. Every call creates bounded `Evidence` records (`EV-<inv>-<n>`) with content hashes and `simulated=True` when reading simulated bundles.
- **LLM (`backend/app/llm/`):** OpenAI-compatible client targeting NVIDIA NIM (`LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL`, `LLM_TEMPERATURE=0`), with strict JSON fallback + Pydantic validation (up to 2 retries) and deterministic `REPLAY` mode from recorded responses.
- **Orchestrator (`backend/app/agent/`):** Explicit state machine with adaptive planning (maximizing information gain across live hypotheses), mandatory adversarial `CHALLENGE` phase before confirmation, and hypothesis reopening on contradicting evidence.
- **Verifier (`backend/app/agent/verifier.py`):** Deterministic verification of evidence IDs, timestamps, commit hashes, metric values, config keys, file references, causal time-order + dependency-path checks, plus a secondary LLM claim-support check that can only downgrade claims, and heuristic confidence scoring.
- **Simulator (`simulator/`):** Seeded generator for a realistic logistics data platform (`shipment_events -> ingestion -> raw_tables -> sql_transforms -> warehouse -> delivery_dashboard & tracking_api`), covering all 9 failure classes, edge cases (false alarm, insufficient evidence, misleading change, cascading failure, prompt injection, secrets/PII), and 2 held-out unfamiliar scenarios.
