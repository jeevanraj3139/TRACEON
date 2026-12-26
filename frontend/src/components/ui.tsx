import React from "react";
import { AlertCircle } from "lucide-react";

export function SectionLabel({ children, className = "" }: { children: React.ReactNode; className?: string }) {
  return (
    <div className={`text-xs font-medium text-text-muted tracking-[0.01em] ${className}`}>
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
  eyebrow?: string;
  title: string;
  subtitle?: string;
  actions?: React.ReactNode;
}) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-4 pb-6 border-b border-border-subtle">
      <div className="space-y-1.5 min-w-0">
        {eyebrow && (
          <div className="text-xs text-text-muted font-mono tracking-[0.01em]">{eyebrow}</div>
        )}
        <h1 className="text-[28px] leading-[1.15] font-medium tracking-[-0.015em] text-text-primary">
          {title}
        </h1>
        {subtitle && (
          <p className="text-sm text-text-secondary max-w-2xl leading-relaxed">{subtitle}</p>
        )}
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
      className={`border border-border-subtle rounded-xl ${
        elevated ? "bg-bg-elevated" : "bg-bg-panel"
      } ${hoverable ? "transition-colors duration-150 hover:border-border-strong" : ""} ${className}`}
    >
      {children}
    </div>
  );
}

export function MetricCard({
  label,
  value,
  hint,
  accent = false,
}: {
  label: string;
  value: string | number;
  hint?: string;
  icon?: React.ReactNode;
  accent?: boolean;
}) {
  return (
    <Panel className="p-5 flex flex-col justify-between gap-3">
      <div className="text-xs text-text-muted font-medium">{label}</div>
      <div
        className={`text-[30px] leading-none font-medium tabular-nums tracking-[-0.02em] ${
          accent ? "text-accent" : "text-text-primary"
        }`}
      >
        {value}
      </div>
      {hint && <div className="text-xs text-text-muted">{hint}</div>}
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
    <Panel className="p-12 text-center flex flex-col items-center justify-center gap-2">
      {icon && <div className="text-text-muted mb-1">{icon}</div>}
      <div className="text-sm font-medium text-text-primary">{title}</div>
      {description && <div className="text-xs text-text-secondary max-w-md leading-relaxed">{description}</div>}
      {action && <div className="mt-4">{action}</div>}
    </Panel>
  );
}

export function ErrorBanner({ message }: { message: string }) {
  return (
    <div className="px-4 py-3 bg-[#e5484d]/10 border border-[#e5484d]/25 rounded-lg text-xs text-[#f29b9e] flex items-center gap-2.5">
      <AlertCircle className="w-4 h-4 shrink-0 text-status-critical" />
      <span className="leading-relaxed">{message}</span>
    </div>
  );
}

export function LoadingSkeleton({ rows = 3 }: { rows?: number }) {
  return (
    <div className="space-y-3">
      {Array.from({ length: rows }).map((_, i) => (
        <div key={i} className="h-20 rounded-xl bg-bg-panel border border-border-subtle opacity-60" />
      ))}
    </div>
  );
}

export function PrimaryButton({
  children,
  className = "",
  ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement>) {
  return (
    <button
      {...props}
      className={`inline-flex items-center justify-center gap-2 h-9 px-4 text-[13px] font-medium rounded-lg bg-text-primary hover:bg-white disabled:opacity-45 text-bg-canvas transition-colors duration-150 ${className}`}
    >
      {children}
    </button>
  );
}

export function SecondaryButton({
  children,
  className = "",
  ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement>) {
  return (
    <button
      {...props}
      className={`inline-flex items-center justify-center gap-2 h-9 px-3.5 text-[13px] font-medium rounded-lg bg-bg-elevated hover:bg-bg-hover border border-border-strong disabled:opacity-45 text-text-primary transition-colors duration-150 ${className}`}
    >
      {children}
    </button>
  );
}
