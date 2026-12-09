import { lazy, Suspense, useEffect, useState } from "react";
import { api, errorMessage } from "../api";
import { Card, ErrorText, PageHeader } from "../components/ui";

const NetworkScene3D = lazy(() =>
  import("../components/NetworkScene3D").then((m) => ({ default: m.NetworkScene3D })),
);

interface Evaluation {
  note: string;
  reports_by_status: Record<string, number>;
  matches_by_scoring_source: Record<string, number>;
  claims_by_status: Record<string, number>;
  verification_checks_graded: number;
  verification_pass_fraction_observed: number | null;
  recovery_codes_issued: number;
  recovery_codes_used: number;
  agent_events_by_agent: Record<string, number>;
  model_status: Record<string, unknown>;
}

function Breakdown({ title, data }: { title: string; data: Record<string, number> }) {
  return (
    <Card>
      <h2 className="mb-3 text-sm font-semibold text-ink">{title}</h2>
      {Object.keys(data).length === 0 ? <p className="text-sm text-ink-subtle">No data yet.</p> : (
        <ul className="space-y-1.5 text-sm">
          {Object.entries(data).map(([k, v]) => (
            <li key={k} className="flex justify-between gap-2">
              <span className="text-ink-muted">{k.replace(/_/g, " ")}</span>
              <span className="font-mono font-medium text-ink tabular-nums">{v}</span>
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}

export default function Evaluation() {
  const [data, setData] = useState<Evaluation | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => { api.get<Evaluation>("/admin/evaluation").then((r) => setData(r.data)).catch((e) => setError(errorMessage(e))); }, []);
  if (!data) return <ErrorText message={error} />;
  return (
    <>
      <PageHeader title="Evaluation &amp; observability" subtitle={data.note} />
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        <Breakdown title="Reports by status" data={data.reports_by_status} />
        <Breakdown title="Matches by scoring source" data={data.matches_by_scoring_source} />
        <Breakdown title="Claims by status" data={data.claims_by_status} />
        <Breakdown title="Agent events by agent" data={data.agent_events_by_agent} />
        <Card>
          <h2 className="mb-3 text-sm font-semibold text-ink">Verification &amp; recovery (observed)</h2>
          <ul className="space-y-1.5 text-sm text-ink-muted">
            <li className="flex justify-between"><span>Checks graded</span><span className="font-mono text-ink tabular-nums">{data.verification_checks_graded}</span></li>
            <li className="flex justify-between"><span>Pass fraction observed</span><span className="font-mono text-ink tabular-nums">{data.verification_pass_fraction_observed ?? "n/a"}</span></li>
            <li className="flex justify-between"><span>Recovery codes issued</span><span className="font-mono text-ink tabular-nums">{data.recovery_codes_issued}</span></li>
            <li className="flex justify-between"><span>Recovery codes used</span><span className="font-mono text-ink tabular-nums">{data.recovery_codes_used}</span></li>
          </ul>
          <p className="mt-3 text-xs text-ink-subtle">Observed operational counts only, not model accuracy.</p>
        </Card>
        <Card className="md:col-span-2 xl:col-span-1">
          <Suspense fallback={<div className="h-60 rounded-lg border border-line bg-surface bg-dot-grid" />}>
            <NetworkScene3D compact />
          </Suspense>
        </Card>
        <Card className="md:col-span-2 xl:col-span-2">
          <h2 className="mb-3 text-sm font-semibold text-ink">Model &amp; checkpoint status</h2>
          <pre className="overflow-x-auto rounded-md border border-line bg-subtle/60 p-3 font-mono text-xs text-ink-muted">
            {JSON.stringify(data.model_status, null, 2)}
          </pre>
        </Card>
      </div>
    </>
  );
}
