import React from "react";
import { AlertCircle } from "lucide-react";

export function SectionLabel({ children, className = "" }: { children: React.ReactNode; className?: string }) {
  return (
    <div className={`text-[10px] font-mono uppercase tracking-[0.14em] text-text-muted ${className}`}>
      {children}
    </div>
  );
}

export function PageHeader({
  eyebrow,
  title,
  subtitle,
  actions,
}: {
  eyebrow: string;
  title: string;
  subtitle?: string;
  actions?: React.ReactNode;
}) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-4 pb-5 border-b border-border-subtle">
      <div className="space-y-1">
        <div className="flex items-center gap-2">
          <span className="w-1.5 h-1.5 bg-accent inline-block" />
          <SectionLabel>{eyebrow}</SectionLabel>
        </div>
        <h1 className="text-2xl font-semibold tracking-tight text-text-primary">{title}</h1>
        {subtitle && <p className="text-sm text-text-secondary max-w-2xl leading-relaxed">{subtitle}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}

export function Panel({
  children,
  className = "",
  elevated = false,
  hoverable = false,
}: {
  children: React.ReactNode;
  className?: string;
  elevated?: boolean;
  hoverable?: boolean;
}) {
  return (
    <div
      className={`border border-border-subtle rounded ${
        elevated ? "bg-bg-elevated" : "bg-bg-panel"
      } ${hoverable ? "transition-all duration-150 hover:border-border-strong hover:-translate-y-0.5" : ""} ${className}`}
    >
      {children}
    </div>
  );
}

export function MetricCard({
  label,
  value,
  hint,
  icon,
  accent = false,
}: {
  label: string;
  value: string | number;
  hint?: string;
  icon?: React.ReactNode;
  accent?: boolean;
}) {
  return (
    <Panel hoverable className="p-4 relative overflow-hidden">
      <div className="flex items-center justify-between">
        <SectionLabel>{label}</SectionLabel>
        {icon && <span className={accent ? "text-accent" : "text-text-secondary"}>{icon}</span>}
      </div>
      <div className={`mt-2.5 text-2xl font-semibold font-mono tabular-nums ${accent ? "text-accent" : "text-text-primary"}`}>
        {value}
      </div>
      {hint && <div className="mt-1 text-[11px] font-mono text-text-muted">{hint}</div>}
    </Panel>
  );
}

export function EmptyState({
  icon,
  title,
  description,
  action,
}: {
  icon?: React.ReactNode;
  title: string;
  description?: string;
  action?: React.ReactNode;
}) {
  return (
    <Panel className="p-10 text-center flex flex-col items-center justify-center gap-2">
      {icon && <div className="text-text-muted mb-1">{icon}</div>}
      <div className="text-sm font-medium text-text-primary">{title}</div>
      {description && <div className="text-xs text-text-secondary max-w-md">{description}</div>}
      {action && <div className="mt-3">{action}</div>}
    </Panel>
  );
}

export function ErrorBanner({ message }: { message: string }) {
  return (
    <div className="p-3.5 bg-red-500/10 border border-red-500/30 rounded text-xs font-mono text-red-300 flex items-center gap-2">
      <AlertCircle className="w-4 h-4 shrink-0 text-status-critical" />
      <span>{message}</span>
    </div>
  );
}

export function LoadingSkeleton({ rows = 3 }: { rows?: number }) {
  return (
    <div className="space-y-3 animate-pulse">
      {Array.from({ length: rows }).map((_, i) => (
        <div key={i} className="h-20 rounded bg-bg-panel border border-border-subtle" />
      ))}
    </div>
  );
}
