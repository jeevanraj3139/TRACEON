# TRACEON — Known Limitations & Future Improvements

1. **False-Alarm Over-Triggering on App/API-Only Faults & Rotated Logs:**
   - In live evaluation, `OBSERVE & DETECT` classified `bundle-api-dependency-107`, `bundle-app-code-109`, and `bundle-insufficient-evidence-111` as `FALSE_ALARM` because `runs.json` showed `SUCCESS` runs and `pipeline.log` had no errors.
   - **Improvement:** Require `OBSERVE & DETECT` to check `search_application_logs` and `tracking_api_error_rate` before concluding `FALSE_ALARM`, and route rotated/missing-log cases to `UNCERTAIN` → `INVESTIGATE`.

2. **Tool-Call Budget Sensitivity in Multi-Agent Loop:**
   - On `bundle-data-pipeline-101` and `bundle-data-quality-108`, `INVESTIGATE` + `OBSERVE & DETECT` consumed all `20` tool calls before `DIAGNOSE` could complete verification, resulting in `UNCONFIRMED`.
   - **Improvement:** Deduplicate identical tool calls at the `SharedToolRuntime` level (blocking redundant `query_metrics` / `search_pipeline_logs` calls) so budget is spent only on new information.

3. **Token & Latency Overhead of Multi-Turn CrewAI ReAct:**
   - Live CrewAI 3-agent runs averaged `~146s` and `~144k` tokens with `nvidia/nemotron-3.5-lightning-30b-a3b`, compared to `~24s` and `~5.5k` tokens for `fixed_baseline`.
   - **Improvement:** Compact evidence summaries passed between `INVESTIGATE` and `DIAGNOSE` and cap `max_iter` / context window pruning.

4. **Simulated Platform & Level 01 Boundary:**
   - All telemetry, GCP status, IAM events, and Git diffs are simulated (`SIMULATED` badge in UI). Level 01 ends at `AWAITING_HUMAN_REVIEW`; no remediation is executed.

5. **Playwright Browser Automation:**
   - Playwright browser binaries are not installed in this environment; UI verification was performed via Vitest (`App.test.tsx`), Vite production build, and live HTTP/API + Nginx proxy checks.
