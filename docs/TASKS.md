# TRACEON Build Checklist

## Phase 1: Schemas, Storage, Simulator & Three Scenarios
- [ ] `backend/requirements.txt` & Python environment setup
- [ ] `backend/app/models/` Pydantic schemas (Incident, Evidence, Hypothesis, ToolCall, TraceEvent, Report, Investigation, Scenario, Evaluation)
- [ ] `backend/app/storage/` SQLite schema & repositories
- [ ] `simulator/` Logistics platform generator (DAG, noise, fault injectors)
- [ ] Generate initial 3 scenarios (e.g., SQL transform error, schema contract break, false alarm)
- [ ] Unit tests for schemas, storage, and simulator

## Phase 2: Tools, Safety Layer & Tests
- [ ] `backend/app/safety/` (redaction, injection detection & isolation, path safety, budgets)
- [ ] `backend/app/tools/` registry + all 19 read-only tools
- [ ] Unit tests for redaction, injection isolation, path traversal, budgets, and all 19 tools

## Phase 3: LLM Client, Orchestrator, Hypotheses, Verifier & Report
- [ ] `backend/app/llm/` client (NIM + JSON fallback + replay recorder/player + versioned prompts)
- [ ] `backend/app/playbooks/` 9 failure-class YAMLs + `generic.yaml`
- [ ] `backend/app/agent/` state machine, triage, severity rules, hypothesis manager, adaptive planner, challenge step, deterministic verifier, heuristic confidence, report builder
- [ ] CLI runner to execute a full investigation end-to-end
- [ ] Unit & integration tests (mock LLM) for state machine, reopening, verifier, budgets

## Phase 4: API & SSE
- [ ] `backend/app/api/` FastAPI app, REST endpoints, SSE streaming with `Last-Event-ID` resume
- [ ] Bundle upload with schema/size validation and path-traversal rejection
- [ ] API integration tests

## Phase 5: Frontend Connected to Real Backend
- [ ] `frontend/` Vite + React + TypeScript + Tailwind dark enterprise design system + local fonts
- [ ] All 9 screens: Overview, Incident Workspace, Live Investigation, Hypothesis Board, Evidence Explorer, Causal Graph (React Flow), RCA Report, Reasoning Trace, Evaluation
- [ ] Frontend component tests (Vitest)

## Phase 6: All Scenarios, Playbooks, Baseline & Evaluation
- [ ] Complete all 9 failure classes + false alarm + insufficient evidence + misleading change + cascading failure + prompt injection + secret/PII + 2 held-out unfamiliar scenarios
- [ ] `evaluation/` fixed-sequence baseline, evaluation runner (3x repeat runs), metrics (accuracy, held-out, FPR, evidence coverage, abstention, latency/tokens, consistency)
- [ ] Run evaluation and verify results

## Phase 7: Docker Compose, README, Verification & Polish
- [ ] `Dockerfile.backend`, `Dockerfile.frontend`, `docker-compose.yml` (with RO bundle mount)
- [ ] Playwright smoke test & end-to-end verification
- [ ] `README.md` with architecture, setup, agent decision logic, safety, tests/eval, 5-min demo script, limitations
- [ ] Final clean-machine verification & test run
