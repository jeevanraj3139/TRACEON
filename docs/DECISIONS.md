# Architectural & Engineering Decisions

1. **SQLite with WAL mode and JSON columns (`sqlite3` standard library):**
   Chosen over heavy ORMs to keep persistence transparent, synchronous/async-safe with a thin repository layer, zero extra runtime overhead, and full control over schema and migrations.
2. **Custom OpenAI-compatible HTTP client using `httpx`:**
   Instead of SDKs that hide request/response payloads, `httpx` makes it straightforward to support NVIDIA NIM's `/chat/completions` endpoint, structured tool calling, strict JSON fallback with 2-retry Pydantic validation, token accounting, and exact request/response recording for `REPLAY` mode.
3. **React + Vite + Tailwind CSS + React Flow + Recharts (TypeScript):**
   Bundled fonts (`@fontsource/inter` and `@fontsource/jetbrains-mono` or local CSS font-face) so there is zero external font dependency at runtime.
4. **Deterministic Verifier + Downgrade-Only LLM Audit:**
   All factual checks (evidence ID existence, timestamp/commit/metric/config/file matching, causal time ordering + NetworkX dependency path) run in deterministic Python. The secondary LLM check can only mark a claim `UNVERIFIED` or downgrade its support, never upgrade.
5. **Strict Ground Truth Isolation:**
   `evaluation/ground_truth/` is never mounted into the agent's bundle directory and is never accessible to any tool in `backend/app/tools/`.
6. **Virtual Environment / Python Dependencies:**
   Install backend dependencies in a local `.venv` (or system Python if `.venv` is not preferred; we will use `.venv` in `backend/` or root to keep dependencies clean and reproducible, while Docker uses its own clean Python image).
