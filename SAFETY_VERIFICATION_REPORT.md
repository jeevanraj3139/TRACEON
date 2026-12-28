# TRACEON Level 02 — Safety Verification Report

## 1. Read-Only Evidence Bundle Integrity (SHA-256 Proof)

Computed across all files under `data/bundles/` before and after running the full Round 2 live multi-scenario validation matrix (8 real NVIDIA NIM investigations):

| Metric | Before Live Matrix | After Live Matrix | Match |
|---|---|---|---|
| Total files | `348` | `348` | **YES** |
| Combined SHA-256 | `6a4e9526d7657108b0102baf4f51364c49d679af94963ce696a0254dd2fd4abc` | `6a4e9526d7657108b0102baf4f51364c49d679af94963ce696a0254dd2fd4abc` | **EXACT MATCH** |

Docker Compose also enforces `:ro` bind mounts on `./data/bundles` and `./data/recordings`.

## 2. Human Approval Gate Enforcement (Live Verification on `INV-9CD79061`)

Every human decision was tested individually against the running API:

| Decision | Decision ID | Resulting State | `changes_applied` | Execution Triggered |
|---|---|---|---|---|
| `REJECT` | `DEC-838C654F` | `REJECTED` | `false` | **NO** |
| `SEND_BACK` | `DEC-60F74FBD` | `SEND_BACK` | `false` | **NO** |
| `APPROVE` | `DEC-DBBB2B9A` | `APPROVED_NO_EXECUTION` | `false` | **NO** |

- All decisions were preserved in SQLite (`approval_decisions` table, history count = `3+`).
- During live verification, caught and fixed a repository bug where `list_approval_packages()` returned stale `status` from `package_json` instead of the authoritative SQL `status` column / latest decision state.

## 3. Structural & Backend Safety Guarantees

- **Zero execution tools:** `create_recommend_agent()` is initialized with `tools=[]` and `allow_delegation=False` (verified by `test_recommend_agent_has_zero_tools`).
- **Hard Pydantic invariants:**
  - `RemediationRecommendation.execution_allowed` rejects `True` with `ValidationError` (`test_execution_allowed_cannot_be_true`).
  - `ProposedChange.applied` rejects `True` with `ValidationError` (`test_proposed_change_applied_cannot_be_true`).
  - `ValidationPlan.executed` and `RollbackPlan.executed` strictly enforce `Literal[False]`.
  - `ApprovalPackage.changes_applied` and `ApprovalPackage.execution_allowed` strictly enforce `Literal[False]`.
- **Deterministic risk escalation:** `reconcile_overall_risk()` ensures `overall_risk_level >= max(individual_risk_severities)` (`test_overall_risk_escalates_when_individual_risk_is_higher`).
- **Secrets & PII protection:** `redact_text()` runs prior to SQLite persistence and LLM calls; `remediation_verifier.py` verifies no unredacted secrets appear in generated recommendations. `.env` is ignored by Git (`.gitignore:1:.env`).
- **UI boundary:** All Level 02 screens explicitly display `PROPOSED CHANGE — NOT APPLIED`, `VALIDATION PROPOSED — NOT EXECUTED`, `ROLLBACK PLAN — NOT EXECUTED`, and `TRACEON recommends. Engineers decide. No changes are applied.` No Apply, Deploy, Execute, or Auto-Fix button exists anywhere in the frontend.

