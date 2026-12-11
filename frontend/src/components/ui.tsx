import { useEffect, useState, type ReactNode } from "react";
import { api } from "../api";
import { useOptionalAuth } from "../auth";

export function Card({ children, className = "" }: { children: ReactNode; className?: string }) {
  return <section className={`card ${className}`}>{children}</section>;
}

export function PageHeader({ title, subtitle, actions }: { title: string; subtitle?: string; actions?: ReactNode }) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-4 border-b border-line pb-5">
      <div className="min-w-0">
        <h1 className="text-xl font-semibold tracking-tight text-ink sm:text-2xl">{title}</h1>
        {subtitle && <p className="mt-1 text-sm text-ink-muted">{subtitle}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}

const STATUS_STYLES: Record<string, string> = {
  open: "border-emerald-200 bg-emerald-50 text-emerald-800",
  pending_review: "border-amber-200 bg-amber-50 text-amber-800",
  under_investigation: "border-sky-200 bg-sky-50 text-sky-800",
  investigating: "border-sky-200 bg-sky-50 text-sky-800",
  awaiting_admin_review: "border-indigo-200 bg-indigo-50 text-indigo-800",
  escalated: "border-rose-200 bg-rose-50 text-rose-800",
  approved: "border-emerald-200 bg-emerald-50 text-emerald-800",
  recovery_pending: "border-violet-200 bg-violet-50 text-violet-800",
  recovered: "border-emerald-300 bg-emerald-100/80 text-emerald-900",
  closed: "border-line bg-subtle text-ink-muted",
  rejected: "border-rose-200 bg-rose-50 text-rose-700",
  claimed: "border-violet-200 bg-violet-50 text-violet-800",
  candidate: "border-line bg-subtle text-ink-muted",
};

export function StatusBadge({ status }: { status: string }) {
  const style = STATUS_STYLES[status] ?? "border-line bg-subtle text-ink-muted";
  return <span className={`pill ${style}`}>{status.replace(/_/g, " ")}</span>;
}

export function MetricTile({ label, value, hint }: { label: string; value: string | number; hint?: string }) {
  return (
    <div className="card p-4">
      <p className="text-xs font-medium text-ink-subtle">{label}</p>
      <p className="mt-1.5 text-2xl font-semibold tracking-tight text-ink tabular-nums">{value}</p>
      {hint && <p className="mt-1 text-xs text-ink-muted">{hint}</p>}
    </div>
  );
}

export function SignalMeter({ label, value }: { label: string; value: number }) {
  const pct = Math.max(0, Math.min(100, Math.round(value * 100)));
  const cleanLabel = label.replace(/_/g, " ");
  return (
    <div className="space-y-1">
      <div className="flex items-center justify-between text-xs">
        <span className="capitalize text-ink-muted">{cleanLabel}</span>
        <span className="font-mono font-medium text-ink tabular-nums">{pct}%</span>
      </div>
      <div
        role="progressbar"
        aria-label={`${cleanLabel} similarity`}
        aria-valuenow={pct}
        aria-valuemin={0}
        aria-valuemax={100}
        className="h-1.5 w-full overflow-hidden rounded-full bg-subtle"
      >
        <div className="h-full rounded-full bg-ink/85 transition-all duration-500 ease-out" style={{ width: `${pct}%` }} />
      </div>
    </div>
  );
}

export function LoadingState({ label = "Loading…" }: { label?: string }) {
  return (
    <div role="status" aria-live="polite" className="flex items-center gap-2 py-4 text-sm text-ink-muted">
      <span className="h-3.5 w-3.5 animate-spin rounded-full border-2 border-line-strong border-t-ink" aria-hidden="true" />
      <span>{label}</span>
    </div>
  );
}

export function DemoBanner() {
  const auth = useOptionalAuth();
  const user = auth?.user ?? null;
  const [demoMode, setDemoMode] = useState(false);
  const [ephemeralDb, setEphemeralDb] = useState(false);

  useEffect(() => {
    api.get<{ demo_mode?: boolean; ephemeral_db?: boolean }>("/health")
      .then((r) => {
        setDemoMode(Boolean(r.data.demo_mode));
        setEphemeralDb(Boolean(r.data.ephemeral_db));
      })
      .catch(() => {
        setDemoMode(false);
        setEphemeralDb(false);
      });
  }, []);

  if (!demoMode && !(ephemeralDb && user?.role === "admin")) return null;
  return (
    <div className="mb-5 space-y-2">
      {demoMode && (
        <div className="flex items-center justify-between gap-3 rounded-md border border-amber-200 bg-amber-50 px-3.5 py-2 text-xs text-amber-900">
          <span>
            <strong>Demo mode active:</strong> sample accounts and items labelled [DEMO] are loaded. Similarity scores
            are triage signals, never proof of ownership.
          </span>
        </div>
      )}
      {ephemeralDb && user?.role === "admin" && (
        <div className="flex items-center justify-between gap-3 rounded-md border border-rose-200 bg-rose-50 px-3.5 py-2 text-xs text-rose-900">
          <span>
            <strong>Serverless storage warning:</strong> SQLite in <code>/tmp</code> is active on Vercel without a
            PostgreSQL <code>DATABASE_URL</code>. Connect PostgreSQL and set <code>SECRET_KEY</code> so sessions and
            college reports persist across serverless instances.
          </span>
        </div>
      )}
    </div>
  );
}

export function ErrorText({ message }: { message: string | null }) {
  if (!message) return null;
  return (
    <p role="alert" className="rounded-md border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-800">
      {message}
    </p>
  );
}

export function Empty({ children }: { children: ReactNode }) {
  return (
    <div className="rounded-lg border border-dashed border-line-strong bg-surface px-6 py-10 text-center text-sm text-ink-muted">
      {children}
    </div>
  );
}
