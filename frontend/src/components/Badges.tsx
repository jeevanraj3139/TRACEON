import React from "react";

export function SeverityBadge({ severity }: { severity?: string | null }) {
  const s = severity || "NONE";
  const dotColor: Record<string, string> = {
    SEV1: "bg-status-critical",
    SEV2: "bg-status-warning",
    SEV3: "bg-accent",
    SEV4: "bg-text-secondary",
    NONE: "bg-text-muted",
  };
  const textColor: Record<string, string> = {
    SEV1: "text-[#f29b9e]",
    SEV2: "text-[#ecc573]",
    SEV3: "text-text-primary",
    SEV4: "text-text-secondary",
    NONE: "text-text-muted",
  };
  return (
    <span className={`inline-flex items-center gap-1.5 text-xs font-mono ${textColor[s] || textColor.NONE}`}>
      <span className={`w-1.5 h-1.5 rounded-full shrink-0 ${dotColor[s] || dotColor.NONE}`} />
      {s}
    </span>
  );
}

export function VerdictBadge({ verdict }: { verdict?: string | null }) {
  const v = verdict || "PENDING";
  const cfg: Record<string, { dot: string; cls: string }> = {
    CONFIRMED: { dot: "bg-status-confirmed", cls: "text-status-confirmed border-status-confirmed/25 bg-status-confirmed/10" },
    PROBABLE: { dot: "bg-accent", cls: "text-accent border-accent/25 bg-accent/10" },
    UNCONFIRMED: { dot: "bg-status-warning", cls: "text-[#ecc573] border-status-warning/25 bg-status-warning/10" },
    INCONCLUSIVE: { dot: "bg-status-warning", cls: "text-[#ecc573] border-status-warning/25 bg-status-warning/10" },
    FALSE_ALARM: { dot: "bg-text-secondary", cls: "text-text-secondary border-border-strong bg-bg-elevated" },
    PENDING: { dot: "bg-text-muted", cls: "text-text-muted border-border-subtle bg-bg-elevated" },
  };
  const item = cfg[v] || cfg.PENDING;
  const label = v === "PENDING" ? "Pending" : v.charAt(0) + v.slice(1).toLowerCase().replace("_", " ");
  return (
    <span className={`inline-flex items-center gap-1.5 px-2 py-0.5 text-xs font-medium rounded-md border ${item.cls}`}>
      <span className={`w-1.5 h-1.5 rounded-full shrink-0 ${item.dot}`} />
      {label}
    </span>
  );
}

export function SimulatedBadge() {
  return (
    <span className="inline-flex items-center px-2 py-0.5 text-[11px] font-mono rounded-md bg-bg-elevated text-text-secondary border border-border-subtle">
      Simulated data
    </span>
  );
}

export function ReplayBadge() {
  return (
    <span className="inline-flex items-center px-2 py-0.5 text-[11px] font-mono rounded-md bg-status-warning/10 text-[#ecc573] border border-status-warning/25">
      Replay mode
    </span>
  );
}

export function TrustFlagBadge({ flagType }: { flagType: string }) {
  const isInj = flagType === "PROMPT_INJECTION_DETECTED";
  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2 py-0.5 text-[11px] font-mono rounded-md border ${
        isInj
          ? "bg-status-critical/10 text-[#f29b9e] border-status-critical/25"
          : "bg-status-warning/10 text-[#ecc573] border-status-warning/25"
      }`}
    >
      <span className={`w-1.5 h-1.5 rounded-full ${isInj ? "bg-status-critical" : "bg-status-warning"}`} />
      {flagType}
    </span>
  );
}
