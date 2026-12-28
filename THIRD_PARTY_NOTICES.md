# Third-Party Notices & Open-Source Attribution

TRACEON uses the following open-source libraries, public models, fonts, icons, and design methodologies. All versions below were verified directly from the installed Docker backend image (`python:3.11-slim`) and `frontend/package.json`.

## Backend Dependencies (Python 3.11.18)

| Library | Installed Version | License | Purpose in TRACEON | Source |
|---|---|---|---|---|
| `crewai` | `1.15.54` | MIT | Multi-agent Flow orchestration (`OBSERVE & DETECT`, `INVESTIGATE`, `DIAGNOSE`, `RECOMMEND`) | https://github.com/crewAIInc/crewAI |
| `fastapi` | `0.168.4` | MIT | REST & SSE API framework | https://github.com/fastapi/fastapi |
| `pydantic` | `2.14.4` | MIT | Strict request/response contracts & safety invariants (`execution_allowed=False`) | https://github.com/pydantic/pydantic |
| `pydantic-settings` | `2.16.4` | MIT | Environment configuration loading (`.env` supported) | https://github.com/pydantic/pydantic-settings |
| `networkx` | `3.6.1` | BSD-3-Clause | Causal dependency graph & blast-radius traversal | https://github.com/networkx/networkx |
| `httpx` | `0.28.1` | BSD-3-Clause | HTTP client for NVIDIA NIM health checks & LLM calls | https://github.com/encode/httpx |
| `uvicorn` | `0.58.0` | BSD-3-Clause | ASGI server | https://github.com/encode/uvicorn |
| `pytest` | `8.4.2` (dev) | MIT | Automated backend regression & safety test suite | https://github.com/pytest-dev/pytest |

## Frontend Dependencies (`frontend/package.json`)

| Library | Version Spec | License | Purpose in TRACEON | Source |
|---|---|---|---|---|
| `react` / `react-dom` | `^18.3.1` | MIT | UI component runtime | https://github.com/facebook/react |
| `typescript` | `~5.6.2` (dev) | Apache-2.0 | Static typing | https://github.com/microsoft/TypeScript |
| `vite` | `^6.0.1` (dev) | MIT | Build tool & dev server | https://github.com/vitejs/vite |
| `tailwindcss` | `^3.4.15` (dev) | MIT | Utility CSS framework | https://github.com/tailwindlabs/tailwindcss |
| `@xyflow/react` | `^12.3.5` | MIT | Interactive Causal Graph & Blast Radius visualization | https://github.com/xyflow/xyflow |
| `recharts` | `^2.13.3` | MIT | Overview & Evaluation charts | https://github.com/recharts/recharts |
| `lucide-react` | `^0.460.0` | ISC | Line icon set | https://github.com/lucide-icons/lucide |
| `@fontsource/inter` | `^5.1.1` | OFL-1.1 | Bundled UI typeface | https://github.com/fontsource/fontsource |
| `@fontsource/jetbrains-mono` | `^5.1.1` | OFL-1.1 | Bundled monospace typeface | https://github.com/fontsource/fontsource |
| `vitest` | `^2.1.6` (dev) | MIT | Frontend unit test runner | https://github.com/vitest-dev/vitest |

## Public AI Model & External Inference Service

| Service / Model | Identifier | Provider / Terms | Purpose |
|---|---|---|---|
| NVIDIA NIM | `nvidia/nemotron-3.5-lightning-30b-a3b` | NVIDIA NIM API (`https://integrate.api.nvidia.com/v1`), governed by NVIDIA API / model license terms | Live multi-agent reasoning & recommendation generation |

## Design Skill Attribution

- **unslop** by **Damir Sokolovsky** (`@heydamir`, https://heydamir.design/unslop) — licensed under **Creative Commons Attribution 4.0 International (CC BY 4.0)**. Used as the audit and visual refinement methodology for the TRACEON interface. Attribution preserved in accordance with CC BY 4.0.

## License Compatibility Note

All bundled runtime dependencies use permissive open-source licenses (MIT, BSD-3-Clause, Apache-2.0, ISC, OFL-1.1, CC BY 4.0 with attribution), compatible with hackathon evaluation and demonstration.
