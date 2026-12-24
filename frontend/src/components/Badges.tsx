import React from "react";
import { AlertTriangle, CheckCircle2, HelpCircle, ShieldAlert, XCircle, Radio } from "lucide-react";

export function SeverityBadge({ severity }: { severity?: string | null }) {
  const s = severity || "NONE";
  const styles: Record<string, string> = {
    SEV1: "bg-red-500/15 text-red-400 border-red-500/30",
    SEV2: "bg-amber-500/15 text-amber-400 border-amber-500/30",
    SEV3: "bg-blue-500/15 text-blue-400 border-blue-500/30",
    SEV4: "bg-slate-500/15 text-slate-300 border-slate-500/30",
    NONE: "bg-slate-500/10 text-slate-400 border-slate-500/20",
  };
  return (
    <span className={`inline-flex items-center gap-1 px-2 py-0.5 text-xs font-mono font-medium rounded border ${styles[s] || styles.NONE}`}>
      <AlertTriangle className="w-3 h-3" />
      {s}
    </span>
  );
}

export function VerdictBadge({ verdict }: { verdict?: string | null }) {
  const v = verdict || "PENDING";
  const cfg: Record<string, { cls: string; icon: React.ReactNode }> = {
    CONFIRMED: { cls: "bg-emerald-500/15 text-emerald-400 border-emerald-500/30", icon: <CheckCircle2 className="w-3.5 h-3.5" /> },
    PROBABLE: { cls: "bg-blue-500/15 text-blue-400 border-blue-500/30", icon: <CheckCircle2 className="w-3.5 h-3.5" /> },
    UNCONFIRMED: { cls: "bg-amber-500/15 text-amber-400 border-amber-500/30", icon: <HelpCircle className="w-3.5 h-3.5" /> },
    FALSE_ALARM: { cls: "bg-slate-500/15 text-slate-300 border-slate-500/30", icon: <XCircle className="w-3.5 h-3.5" /> },
    PENDING: { cls: "bg-slate-500/10 text-slate-400 border-slate-500/20", icon: <Radio className="w-3.5 h-3.5" /> },
  };
  const item = cfg[v] || cfg.PENDING;
  return (
    <span className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 text-xs font-mono font-medium rounded border ${item.cls}`}>
      {item.icon}
      {v}
    </span>
  );
}

export function SimulatedBadge() {
  return (
    <span className="inline-flex items-center gap-1 px-2 py-0.5 text-[11px] font-mono uppercase tracking-wider rounded bg-slate-800 text-slate-300 border border-border-strong">
      SIMULATED
    </span>
  );
}

export function ReplayBadge() {
  return (
    <span className="inline-flex items-center gap-1 px-2 py-0.5 text-[11px] font-mono uppercase tracking-wider rounded bg-amber-500/15 text-amber-300 border border-amber-500/30">
      REPLAY
    </span>
  );
}

export function TrustFlagBadge({ flagType }: { flagType: string }) {
  const isInj = flagType === "PROMPT_INJECTION_DETECTED";
  return (
    <span
      className={`inline-flex items-center gap-1 px-2 py-0.5 text-[11px] font-mono rounded border ${
        isInj
          ? "bg-red-500/15 text-red-400 border-red-500/30"
          : "bg-amber-500/15 text-amber-300 border-amber-500/30"
      }`}
    >
      <ShieldAlert className="w-3 h-3" />
      {flagType}
    </span>
  );
}
