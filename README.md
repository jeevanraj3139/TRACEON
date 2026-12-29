# TRACEON — Autonomous Incident Intelligence (Level 01 + Level 02)

Built for **IIT Madras SHAASTRA 2027 — FedEx SMART Center Hackathon** (*Self-Healing Platform — Level 01: Observe, Detect, Investigate, Diagnose + Level 02: Recommend, Approval Package & Human Approval Gate*).

TRACEON receives an abnormal signal from a simulated logistics data platform, autonomously detects and diagnoses the root cause (Level 01), and then generates an evidence-grounded remediation recommendation with alternatives, risk assessment, blast-radius impact, proposed read-only diff preview, validation plan, rollback considerations, and a complete versioned approval package (Level 02).

> **TRACEON recommends. Engineers decide. No changes are applied.**
> Both Level 01 and Level 02 end at the human approval gate (`AWAITING_HUMAN_APPROVAL`). Even after `APPROVE` (`APPROVED_NO_EXECUTION`), TRACEON **never** executes remediation, restarts, SQL mutations, or configuration changes.

---

## 1. One-Command Setup (Docker Compose)

1. Copy `.env.example` to `.env` and add your NVIDIA NIM API key:
   ```bash
   cp .env.example .env
   # Edit .env and set LLM_API_KEY=nvapi-...
   ```
2. Start the backend and frontend:
   ```bash
   docker compose up -d --build --wait
   ```
3. Open **http://localhost:5173** (API docs at **http://localhost:8000/docs**).

---

## 2. Architecture

```
Frontend (React + TypeScript + Tailwind + React Flow + Recharts)
   │  REST + SSE (Last-Event-ID resume)
   ▼
FastAPI Backend (Pydantic v2 + SQLite WAL)
   │
   ▼
CrewAI Flow Orchestrator (IncidentInvestigationFlow + Level2RemediationService)
  INTAKE → OBSERVE & DETECT → (FALSE_ALARM → REPORT → NO_ACTION | REAL/UNCERTAIN → INVESTIGATE)
         → INVESTIGATE ⇄ DIAGNOSE (conditional retry up to 2 cycles)
         → VERIFY → REPORT
         → RECOMMEND (tool-free advisor, bounded verification retry)
         → APPROVAL PACKAGE (deterministic Sections A–H, zero extra LLM calls)
         → AWAITING_HUMAN_APPROVAL (APPROVE → APPROVED_NO_EXECUTION | REJECT | SEND_BACK)
   │
   ├── 19 Read-Only Allowlisted Tools + Safety Layer (Redaction, Injection Isolation, Path Guard, Budgets)
   ├── 9 Failure-Class YAML Playbooks + generic.yaml
   ├── Deterministic Verifier + Downgrade-Only LLM Audit + Heuristic Confidence
   └── NVIDIA NIM OpenAI-Compatible Client (nvidia/nemotron-3.5-lightning-30b-a3b) + Replay Mode
   │
   ▼
data/bundles/ (Mounted :ro in Docker)  |  traceon_uploads (Writable Staging)  |  evaluation/ground_truth/ (Isolated)
```

---

## 3. How the Four-Agent CrewAI Flow Works

1. **`OBSERVE & DETECT`:** Correlates alerts, metrics vs. historical baselines, and recent pipeline runs. Classifies as `REAL_INCIDENT`, `FALSE_ALARM`, or `UNCERTAIN` and computes deterministic severity (`SEV1`–`SEV4` or `NONE`) from written rules. False alarms route directly to a false-alarm report.
2. **`INVESTIGATE`:** Generates competing hypotheses (including >= 1 from a different failure class), dynamically selects read-only tools based on findings (deduplicating identical calls), collects redacted evidence, and reconstructs the timeline.
3. **`DIAGNOSE`:** Challenges the leading hypothesis, verifies every cited `EV-...` ID and commit/file reference deterministically, validates causal links (time order + NetworkX dependency path), and computes a heuristic confidence breakdown. If critical evidence is missing or contradicted, CrewAI Flow conditionally routes back to `INVESTIGATE` (up to 2 additional cycles).
4. **`RECOMMEND` (Level 02, tool-free):** Generates evidence-grounded remediation recommendations, alternatives, risk/impact assessments, read-only proposed diffs, validation plans, and rollback considerations. Deterministic Python assembles a versioned **Approval Package** (Sections A–H) and halts at `AWAITING_HUMAN_APPROVAL`. No changes are ever applied.

---

## 4. Safety Design

- **Read-Only Enforcement:** The tool registry (`backend/app/tools/registry.py`) contains only 19 read-only tools. Original incident bundles are mounted `:ro` in `docker-compose.yml`, while user-uploaded `.zip` bundles are validated in a separate writable `traceon_uploads` staging volume so original evidence is never modified.
- **Path & Query Safety:** `resolve_safe_bundle_path` blocks `..`, absolute paths, drive letters, and symlink escapes. Uploaded `.zip` bundles are size-checked (10 MB) and scanned for path traversal.
- **Redaction Before Persistence:** `redact_text` masks API keys, tokens, passwords, connection strings, emails, phone numbers, and SSNs before SQLite storage, LLM prompts, logs, or UI display.
- **Untrusted Data Isolation:** Logs, commits, and source rows are wrapped in `<untrusted_data>` delimiters. Prompt-injection patterns are flagged (`PROMPT_INJECTION_DETECTED`) and surfaced in the UI.
- **Budgets & Context Compaction:** Default budgets (`18` tool calls, `28` LLM calls, `300,000` tokens with `60,000` reserved for `DIAGNOSE` and `40,000` for `RECOMMEND`, `300s`), deduplicated evidence packets, and bounded progressive compaction retry on context overflow. Without an API key or replay recording, the system raises a clear setup error and never fabricates reasoning.
- **Level 02 Advisory-Only Enforcement:** The `RECOMMEND` agent has **zero tools** (`tools=[]`). Pydantic hard-enforces `execution_allowed=False`, `applied=False`, and `executed=False` across recommendations, proposed changes, validation plans, rollback plans, and approval packages.
- **SQLite Volume Persistence:** `docker-compose.yml` sets `TRACEON_DB_PATH=/app/data/db/traceon.db` so investigations, approval packages, and human decisions persist across container recreations.

---

## 4.1 Level 02 API Endpoints

- `POST /api/investigations/{id}/level2/generate` — generate (or revise with feedback) a Level 02 approval package
- `GET /api/investigations/{id}/recommendations` — list versioned remediation recommendations
- `GET /api/investigations/{id}/approval-package` — latest approval package (JSON)
- `GET /api/investigations/{id}/approval-packages` — full version history
- `GET /api/investigations/{id}/approval-package/markdown` — human-readable Markdown export
- `POST /api/investigations/{id}/approval` — record `APPROVE`, `REJECT`, or `SEND_BACK` (never executes)

---

## 4.2 Investigating Arbitrary Incident Bundles & Adding New Failure Classes

- **Arbitrary / unseen bundles:** Upload any valid `.zip` incident bundle containing `manifest.json` and read-only telemetry files via **Incident Workspace → Upload bundle** (or `POST /api/scenarios/upload`, max 10 MB, symlink & path-traversal checked). Uploaded bundles are stored in the writable `traceon_uploads` staging volume — agents remain strictly read-only against them.
- **Adding a new failure-class playbook (no orchestration rewrite needed):** Create `backend/app/playbooks/<failure_class>.yaml` following the structure of `backend/app/playbooks/generic.yaml` (domain description, candidate hypotheses, recommended read-only tools, key signals). `load_playbook()` automatically discovers any new YAML playbook by filename and falls back to `generic.yaml` for unfamiliar classes.

---

## 5. Running Tests & Evaluation

### Backend Tests (pytest)
```bash
# Activate .venv, then:
python -m pytest backend/tests/ -v
```
*(The live NVIDIA NIM smoke test `test_live_api_smoke.py` runs automatically when `LLM_API_KEY` is set and skips otherwise.)*

### Frontend Tests & Build (Vitest + Vite)
```bash
cd frontend
npm test
npm run build
```

### Evaluation Suite (Adaptive Agent vs. Fixed-Sequence Baseline)
Run via UI (**Evaluation** screen) or Python:
```bash
python -c "from pathlib import Path; from evaluation.runner import run_evaluation_suite; print(run_evaluation_suite(Path('data/bundles'), Path('evaluation/ground_truth'), Path('data/recordings'), repeats=3, replay_mode=False))"
```

---

## 6. Repeatable Hackathon Demo Script (`bundle-sql-transform-101`)

1. **Open TRACEON Dashboard:** Navigate to `http://localhost:5173` (**Overview**).
2. **Select Incident Bundle:** Open **Incident Workspace** and select `bundle-sql-transform-101` (leave **Use Replay Mode** unchecked for live NVIDIA NIM execution).
3. **Start Investigation:** Click **Start Investigation** (redirects automatically to **Agent Workflow**).
4. **OBSERVE & DETECT:** Watch `OBSERVE & DETECT` inspect alerts, metrics, run history, and logs to classify the incident, severity (`SEV3`), and first affected component.
5. **INVESTIGATE:** Watch `INVESTIGATE` dynamically select read-only tools (`read_sql_transform`, `profile_source_data`, `get_git_history`, `get_git_diff`, etc.) and test competing hypotheses on **Hypothesis Board**.
6. **DIAGNOSE:** Watch `DIAGNOSE` verify cited evidence IDs, challenge the leading hypothesis, and produce a verified root-cause diagnosis.
7. **Evidence Explorer:** Open **Evidence Explorer** (or click any `EV-...` chip) to inspect redacted, SHA-256 hash-verified evidence records.
8. **Causal Graph:** Open **Causal Graph** to inspect the NetworkX dependency topology and click nodes/edges to view cited evidence.
9. **RCA Report:** Open **RCA Report** to review the verified root-cause claim (`CLM-1`), heuristic confidence breakdown, causal chain, and Markdown/JSON exports.
10. **Human Review:** In **Human Review & Sign-Off**, click **Accept Diagnosis** to record the mandatory human review without altering the simulated platform.

---

## 7. Limitations

- **Advisory-Only Boundary (Level 01 + Level 02):** Stops at `AWAITING_HUMAN_APPROVAL`; even after `APPROVE` (`APPROVED_NO_EXECUTION`), no automated remediation is executed.
- **Simulated Platform:** All telemetry, GCP status, IAM events, and git diffs come from a seeded simulator (`SIMULATED` badge in UI).
- **LLM Determinism:** `LLM_TEMPERATURE=0` reduces variation but does not guarantee identical outputs across live API calls; use Replay Mode for exact reproducibility.
- **Live API Key Required:** Live investigations and live evaluation require a valid `LLM_API_KEY` in `.env`.
- **External Service Data Flow:** Only redacted, `<untrusted_data>`-isolated evidence summaries leave the local container to NVIDIA NIM (`https://integrate.api.nvidia.com/v1`). Verify compatibility with hackathon external-service policy before deploying outside local evaluation.
