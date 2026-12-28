# TRACEON — Model, Prompt & Tool Usage Declaration

## 1. Models & External Services

| Service | Provider | Model ID | Temperature | Max Output Tokens | Context Window | Purpose |
|---|---|---|---|---|---|---|
| Live LLM inference | NVIDIA NIM (OpenAI-compatible API) | `nvidia/nemotron-3.5-lightning-30b-a3b` | `0.0` | `8192` | `131072` | `OBSERVE & DETECT`, `INVESTIGATE`, `DIAGNOSE`, and `RECOMMEND` CrewAI agents |
| Replay Mode (tests/offline) | Local JSON recordings (`data/recordings/`) | Recorded traces | N/A | N/A | N/A | Deterministic offline tests & demos only (disabled by default: `TRACEON_REPLAY_MODE=false`) |

No API keys or credentials are stored in source control. `.env` is excluded via `.gitignore`.

## 2. Orchestration & Prompting Configuration

- **Framework:** `crewai==1.15.54` (`Crew`, `Agent`, `Task`, `Flow`, `Process.sequential`)
- **Flow:** `IncidentInvestigationFlow` (Level 01) + `Level2RemediationService` (Level 02)
- **Thinking mode:** `extra_body={"chat_template_kwargs": {"enable_thinking": False}}` for Nemotron/Qwen OpenAI-compatible endpoints
- **Prompt version:** `crewai-v1.0`
- **Prompt files:**
  - `backend/app/tasks/observe_detect_task.py`
  - `backend/app/tasks/investigate_task.py`
  - `backend/app/tasks/diagnose_task.py`
  - `backend/app/tasks/recommend_task.py`
- **Budget configuration (active Docker runtime & code defaults):**
  - `BUDGET_MAX_TOOL_CALLS = 18`
  - `BUDGET_MAX_LLM_CALLS = 28`
  - `BUDGET_MAX_TOKENS = 300000` *(cumulative cap across all 4 agents, including conditional retries)*
  - `BUDGET_DIAGNOSE_RESERVE_TOKENS = 60000` *(reserved inside the 300k cumulative cap)*
  - `BUDGET_RECOMMEND_RESERVE_TOKENS = 40000` *(reserved inside the 300k cumulative cap)*
  - `BUDGET_MAX_SECONDS = 300`
  - **Cumulative vs. per-request limits:** `BUDGET_MAX_TOKENS=300000` bounds total tokens summed across multiple ReAct tool turns and all four agents. Each individual outbound LLM request is validated separately against `LLM_CONTEXT_WINDOW=131072` and `LLM_MAX_OUTPUT_TOKENS=8192` using compact, deduplicated handoff packets.

## 3. Read-Only Tools

All 19 allowlisted diagnostic tools live in `backend/app/tools/registry.py`. Zero write, shell, deployment, IAM mutation, or SQL execution tools exist. The Level 02 `RECOMMEND` agent has **0 tools** (`tools=[]`).

## 4. Data & Simulation

- All platform telemetry, logs, alerts, SQL files, configs, schemas, and git diffs under `data/bundles/` are **simulated** logistics incident scenarios generated deterministically with fixed seeds (mounted `:ro` in Docker).
- Evaluation ground truth is isolated under `evaluation/ground_truth/` and is never exposed to any agent.

## 5. Open-Source Libraries & Attribution

- **Backend:** FastAPI, Pydantic v2, CrewAI, LiteLLM, NetworkX, httpx, pytest
- **Frontend:** React 18, TypeScript, Vite, Tailwind CSS, Lucide Icons, React Flow (`@xyflow/react`), Recharts, Fontsource (`Inter`, `JetBrains Mono`), Vitest, Testing Library
- **Design Methodology:** **unslop** by Damir Sokolovsky (`@heydamir`, https://heydamir.design/unslop) — licensed under **CC BY 4.0** (attribution preserved).

