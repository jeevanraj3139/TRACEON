import { render, screen } from "@testing-library/react";
import { describe, it, expect, vi, beforeEach } from "vitest";
import App from "./App";

describe("TRACEON Frontend", () => {
  beforeEach(() => {
    vi.stubGlobal(
      "fetch",
      vi.fn((url: string) => {
        if (url.includes("/api/overview")) {
          return Promise.resolve({
            ok: true,
            json: () =>
              Promise.resolve({
                incident_count: 2,
                investigation_count: 1,
                by_severity: { SEV1: 1 },
                by_verdict: { CONFIRMED: 1 },
                total_tokens: 1200,
                avg_duration_seconds: 1.5,
                recent_investigations: [],
              }),
          });
        }
        if (url.includes("/api/health")) {
          return Promise.resolve({
            ok: true,
            json: () => Promise.resolve({ status: "ok", model: "meta/llama-3.3-70b-instruct", llm_configured: false, replay_mode_default: true }),
          });
        }
        return Promise.resolve({ ok: true, json: () => Promise.resolve([]) });
      })
    );
  });

  it("renders navigation and overview backed by API", async () => {
    render(<App />);
    expect(screen.getByText("TRACEON")).toBeInTheDocument();
    expect(await screen.findByText("Simulated data")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Overview" })).toBeInTheDocument();
  });
});
