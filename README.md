# TRACEON — Autonomous Incident Intelligence (Level 01)

Built for **IIT Madras SHAASTRA 2027 — FedEx SMART Center Hackathon** (*Self-Healing Platform, Level 01: Observe, Detect, Investigate, Diagnose*).

TRACEON receives an abnormal signal from a simulated logistics data platform and autonomously decides whether it is a real incident, selects read-only diagnostic tools adaptively, tests competing root-cause hypotheses, challenges its leading hypothesis adversarially, verifies every claim deterministically, and produces an evidence-backed diagnostic report for human review.

**Level 01 Scope:** TRACEON ends at `AWAITING_HUMAN_REVIEW`. It never executes remediation, restarts, or configuration changes.

---

## 1. One-Command Setup (Docker Compose)

1. Copy `.env.example` to `.env` and add your NVIDIA NIM API key:
   ```bash
   cp .env.example .env
   # Edit .env and set LLM_API_KEY=nvapi-...
   ```
2. Start the backend and frontend:
   ```bash
   docker compose up --build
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
Custom Python Orchestrator (No LangChain / CrewAI / AutoGen / Vector DB)
  INTAKE → TRIAGE → HYPOTHESIZE → PLAN → ACT → EVALUATE
         → (PLAN | CHALLENGE) → VERIFY → REPORT → AWAITING_HUMAN_REVIEW
   │
   ├── 19 Read-Only Allowlisted Tools + Safety Layer (Redaction, Injection Isolation, Path Guard, Budgets)
   ├── 9 Failure-Class YAML Playbooks + generic.yaml
   ├── Deterministic Verifier + Downgrade-Only LLM Audit + Heuristic Confidence
   └── NVIDIA NIM OpenAI-Compatible Client + Replay Mode
   │
   ▼
data/bundles/ (Mounted Read-Only in Docker)   |   evaluation/ground_truth/ (Isolated)
```

---

## 3. How the Agent Decides

1. **Intake & Triage:** Correlates alerts, metrics vs. historical baselines, and recent pipeline runs. Classifies as `REAL_INCIDENT`, `FALSE_ALARM`, or `UNCERTAIN` and computes deterministic severity (`SEV1`–`SEV4` or `NONE`) from written rules.
2. **Hypothesize:** Generates at least 3 competing hypotheses (including >= 1 from a different failure class), each with confirming and refuting predictions.
3. **Adaptive Plan (`PLAN → ACT → EVALUATE`):** Chooses the next tool by expected ability to separate live hypotheses weighed against tool cost. Identical `(tool_name, arguments)` calls are blocked.
4. **Adversarial Challenge (`CHALLENGE`):** Before confirming any cause, runs at least one check designed to refute the leading hypothesis. Contradicting evidence reopens the investigation and can revive a rejected hypothesis.
5. **Deterministic Verification (`VERIFY`):** Verifies every claim cites existing `EV-...` IDs and matching commits/files, verifies causal links have both time order (`source <= target`) and a NetworkX dependency path, runs a downgrade-only secondary LLM audit, and computes a heuristic confidence score (not a calibrated probability).

---

## 4. Safety Design

- **Read-Only Enforcement:** The tool registry (`backend/app/tools/registry.py`) contains only 19 read-only tools. Original incident bundles are mounted `:ro` in `docker-compose.yml`, while user-uploaded `.zip` bundles are validated in a separate writable `traceon_uploads` staging volume so original evidence is never modified.
- **Path & Query Safety:** `resolve_safe_bundle_path` blocks `..`, absolute paths, drive letters, and symlink escapes. Uploaded `.zip` bundles are size-checked (10 MB) and scanned for path traversal.
- **Redaction Before Persistence:** `redact_text` masks API keys, tokens, passwords, connection strings, emails, phone numbers, and SSNs before SQLite storage, LLM prompts, logs, or UI display.
- **Untrusted Data Isolation:** Logs, commits, and source rows are wrapped in `<untrusted_data>` delimiters. Prompt-injection patterns are flagged (`PROMPT_INJECTION_DETECTED`) and surfaced in the UI.
- **Budgets & Replay:** Default budgets (`15` tool calls, `25` LLM calls, `60,000` tokens, `180s`). Without an API key or replay recording, the system raises a clear setup error and never fabricates reasoning.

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

- **Level 01 Boundary:** Ends at human review; no automated remediation is performed.
- **Simulated Platform:** All telemetry, GCP status, IAM events, and git diffs come from a seeded simulator (`SIMULATED` badge in UI).
- **LLM Determinism:** `LLM_TEMPERATURE=0` reduces variation but does not guarantee identical outputs across live API calls; use Replay Mode for exact reproducibility.
- **Live API Key Required:** Live investigations and live evaluation require a valid `LLM_API_KEY` in `.env`.
