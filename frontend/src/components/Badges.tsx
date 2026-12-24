import React from "react";
import { AlertTriangle, CheckCircle2, HelpCircle, ShieldAlert, XCircle, Radio } from "lucide-react";

export function SeverityBadge({ severity }: { severity?: string | null }) {
  const s = severity || "NONE";
  const styles: Record<string, string> = {
    SEV1: "bg-red-500/12 text-red-400 border-red-500/35",
    SEV2: "bg-amber-500/12 text-amber-400 border-amber-500/35",
    SEV3: "bg-accent/10 text-accent border-accent/35",
    SEV4: "bg-bg-elevated text-text-secondary border-border-strong",
    NONE: "bg-bg-elevated text-text-muted border-border-subtle",
  };
  return (
    <span className={`inline-flex items-center gap-1 px-2 py-0.5 text-[11px] font-mono font-medium rounded border ${styles[s] || styles.NONE}`}>
      <AlertTriangle className="w-3 h-3" />
      {s}
    </span>
  );
}

export function VerdictBadge({ verdict }: { verdict?: string | null }) {
  const v = verdict || "PENDING";
  const cfg: Record<string, { cls: string; icon: React.ReactNode }> = {
    CONFIRMED: { cls: "bg-emerald-500/12 text-emerald-400 border-emerald-500/35", icon: <CheckCircle2 className="w-3 h-3" /> },
    PROBABLE: { cls: "bg-accent/12 text-accent border-accent/35", icon: <CheckCircle2 className="w-3 h-3" /> },
    UNCONFIRMED: { cls: "bg-amber-500/12 text-amber-400 border-amber-500/35", icon: <HelpCircle className="w-3 h-3" /> },
    INCONCLUSIVE: { cls: "bg-amber-500/12 text-amber-400 border-amber-500/35", icon: <HelpCircle className="w-3 h-3" /> },
    FALSE_ALARM: { cls: "bg-bg-elevated text-text-secondary border-border-strong", icon: <XCircle className="w-3 h-3" /> },
    PENDING: { cls: "bg-bg-elevated text-text-muted border-border-subtle", icon: <Radio className="w-3 h-3" /> },
  };
  const item = cfg[v] || cfg.PENDING;
  return (
    <span className={`inline-flex items-center gap-1.5 px-2 py-0.5 text-[11px] font-mono font-medium rounded border ${item.cls}`}>
      {item.icon}
      {v}
    </span>
  );
}

export function SimulatedBadge() {
  return (
    <span className="inline-flex items-center gap-1 px-2 py-0.5 text-[10px] font-mono uppercase tracking-[0.12em] rounded bg-bg-elevated text-text-secondary border border-border-strong">
      SIMULATED
    </span>
  );
}

export function ReplayBadge() {
  return (
    <span className="inline-flex items-center gap-1 px-2 py-0.5 text-[10px] font-mono uppercase tracking-[0.12em] rounded bg-amber-500/12 text-amber-300 border border-amber-500/35">
      REPLAY
    </span>
  );
}

export function TrustFlagBadge({ flagType }: { flagType: string }) {
  const isInj = flagType === "PROMPT_INJECTION_DETECTED";
  return (
    <span
      className={`inline-flex items-center gap-1 px-2 py-0.5 text-[10px] font-mono rounded border ${
        isInj
          ? "bg-red-500/12 text-red-400 border-red-500/35"
          : "bg-amber-500/12 text-amber-300 border-amber-500/35"
      }`}
    >
      <ShieldAlert className="w-3 h-3" />
      {flagType}
    </span>
  );
}
