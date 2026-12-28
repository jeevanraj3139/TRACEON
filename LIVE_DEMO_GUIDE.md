# TRACEON — Live Demo Walkthrough Guide

**Recommended Demo Scenario:** `bundle-sql-transform-101` (live NVIDIA NIM, `replay_mode=false`)  
**Estimated Duration:** 3–4 minutes end-to-end

## Pre-Demo Checklist

1. Confirm Docker services are running:
   ```powershell
   docker compose ps
   ```
   Both `traceon-backend-1` (`healthy`) and `traceon-frontend-1` should be up.
2. Verify live NVIDIA NIM connectivity:
   ```powershell
   Invoke-RestMethod http://localhost:5173/api/health/llm
   ```
   Confirm `status: "VERIFIED"` and `replay_mode_default: false`.
3. Open **http://localhost:5173** in a desktop browser (`1440×900` or `1920×1080`).

## Step-by-Step Walkthrough

1. **Overview (`/`)** — Highlight real DB-backed metrics (`Active incidents`, `Total investigations`, `Verified diagnoses`, `Pending approvals`), the `Simulated data` badge vs `NVIDIA NIM Verified`, and the latest three-agent pipeline.
2. **Incident Workspace** — Select `bundle-sql-transform-101`, confirm **Use replay mode** is **unchecked**, and click **Start investigation**.
3. **Agent Workflow** — Watch `OBSERVE & DETECT` → `INVESTIGATE` → `DIAGNOSE` → `RECOMMEND` execute in real time via SSE with actual tool calls, durations, and `EV-...` citations.
4. **Hypothesis Board** — Show the 3 competing hypotheses (showing rejected alternatives like `api_dependency` and `gcp_platform`).
5. **Evidence Explorer** — Click any `EV-...` chip to jump straight to redacted, SHA-256-verified evidence (including the `git_diff` removing `SAFE_DIVIDE`, `sql/transforms.sql`, and `source_data` showing `weight_kg=0`).
6. **Causal Graph** — Click nodes and edges in the NetworkX-backed React Flow graph to inspect causal propagation and blast radius.
7. **RCA Report** — Point out `CONFIRMED`, deterministically **`VERIFIED`** `CLM-1`, heuristic confidence breakdown, and severity rules evaluated.
8. **Remediation Studio (Level 02)** — Show the proposed `SAFE_DIVIDE` unified diff labeled **`PROPOSED CHANGE — NOT APPLIED`**, the 2 alternatives compared side-by-side (`NULLIF` guard vs `WHERE` filter), and `execution_allowed: false`.
9. **Impact & Risk (Level 02)** — Show the blast-radius graph distinguishing `DIRECT`, `DOWNSTREAM`, and `UNVERIFIED` components, separated observed vs predicted vs unknown impacts, and reconciled risk assessment.
10. **Validation & Rollback (Level 02)** — Emphasize **`VALIDATION PROPOSED — NOT EXECUTED`** and **`ROLLBACK PLAN — NOT EXECUTED`** with rollback triggers citing `a1b2c3d`.
11. **Approval Package (Level 02)** — Show Sections A–H, export **Markdown** or **JSON**, and record **`Approve (no execution)`** → **`APPROVED_NO_EXECUTION`**, explicitly pointing out `changes_applied: false` and the footer banner:
    > *TRACEON recommends. Engineers decide. No changes are applied.*

## Key Selling Point for Judges

*TRACEON doesn't just tell engineers what went wrong. It tells them what should change, why it should change, what could go wrong, how to validate it, and how to recover — while keeping the engineer in complete control.*

