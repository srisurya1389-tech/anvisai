import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ArrowUpRight, Plus } from "lucide-react";
import { api, errorMessage } from "../api";
import { useAuth } from "../auth";
import { Card, Empty, ErrorText, MetricTile, PageHeader, StatusBadge } from "../components/ui";
import type { Claim, Report } from "../types";

export default function Dashboard() {
  const { user } = useAuth();
  const [reports, setReports] = useState<Report[]>([]);
  const [claims, setClaims] = useState<Claim[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([api.get<Report[]>("/reports/mine"), api.get<Claim[]>("/claims")])
      .then(([r, c]) => { setReports(r.data); setClaims(c.data); })
      .catch((e) => setError(errorMessage(e)));
  }, []);

  if (user?.role === "admin") {
    return (
      <>
        <PageHeader
          title="Staff workspace"
          subtitle="Review incoming reports, adjudicate ownership claims, and monitor recovery operations."
          actions={<Link to="/app/admin" className="btn-primary">Open review center <ArrowUpRight size={15} /></Link>}
        />
        <div className="grid gap-4 sm:grid-cols-3">
          <Card>
            <h2 className="text-sm font-semibold text-ink">Moderation &amp; claims</h2>
            <p className="mt-1 text-sm text-ink-muted">Approve reports and decide verification claims.</p>
            <Link to="/app/admin" className="mt-4 inline-flex items-center gap-1 text-xs font-medium text-accent hover:underline">
              Review center <ArrowUpRight size={13} />
            </Link>
          </Card>
          <Card>
            <h2 className="text-sm font-semibold text-ink">Inventory &amp; models</h2>
            <p className="mt-1 text-sm text-ink-muted">Manage reported items, accounts, and fusion/GNN checkpoints.</p>
            <Link to="/app/admin/items" className="mt-4 inline-flex items-center gap-1 text-xs font-medium text-accent hover:underline">
              Items &amp; models <ArrowUpRight size={13} />
            </Link>
          </Card>
          <Card>
            <h2 className="text-sm font-semibold text-ink">System evaluation</h2>
            <p className="mt-1 text-sm text-ink-muted">Inspect deployment counts, agent activity, and model status.</p>
            <Link to="/app/admin/evaluation" className="mt-4 inline-flex items-center gap-1 text-xs font-medium text-accent hover:underline">
              Evaluation <ArrowUpRight size={13} />
            </Link>
          </Card>
        </div>
      </>
    );
  }

  return (
    <>
      <PageHeader
        title={`Welcome back, ${user?.full_name.replace("[DEMO] ", "") ?? ""}`}
        subtitle={user?.role === "owner" ? "Track your lost item reports, candidate matches, and active claims." : "Manage items you have found and coordinate verified returns."}
        actions={
          user?.role === "owner"
            ? <Link to="/app/report/lost" className="btn-primary"><Plus size={15} /> Report lost item</Link>
            : <Link to="/app/report/found" className="btn-primary"><Plus size={15} /> Report found item</Link>
        }
      />
      <ErrorText message={error} />
      <div className="grid gap-4 sm:grid-cols-3">
        <MetricTile label="Your reports" value={reports.length} />
        <MetricTile label="Awaiting staff review" value={reports.filter((r) => r.status === "pending_review").length} />
        <MetricTile label={user?.role === "finder" ? "Claims on your items" : "Your claims"} value={claims.length} />
      </div>

      <div className="mt-6 grid gap-6 lg:grid-cols-2">
        <Card className="p-0">
          <div className="flex items-center justify-between border-b border-line px-5 py-3.5">
            <h2 className="text-sm font-semibold text-ink">Recent reports</h2>
            <Link to="/app/reports" className="text-xs font-medium text-ink-muted hover:text-ink">View all</Link>
          </div>
          <div className="p-5">
            {reports.length === 0 ? <Empty>No reports yet.</Empty> : (
              <ul className="divide-y divide-line">
                {reports.slice(0, 6).map((r) => (
                  <li key={r.id} className="flex items-center justify-between gap-3 py-2.5 first:pt-0 last:pb-0">
                    <div className="min-w-0">
                      <Link to={`/app/reports/${r.id}`} className="block truncate text-sm font-medium text-ink hover:text-accent">
                        {r.title}
                      </Link>
                      <p className="text-xs text-ink-subtle">{r.location} · {new Date(r.occurred_at).toLocaleDateString()}</p>
                    </div>
                    <StatusBadge status={r.status} />
                  </li>
                ))}
              </ul>
            )}
          </div>
        </Card>

        <Card className="p-0">
          <div className="flex items-center justify-between border-b border-line px-5 py-3.5">
            <h2 className="text-sm font-semibold text-ink">{user?.role === "finder" ? "Claims on your items" : "Your claims"}</h2>
            <Link to="/app/claims" className="text-xs font-medium text-ink-muted hover:text-ink">View all</Link>
          </div>
          <div className="p-5">
            {claims.length === 0 ? (
              <Empty>
                {user?.role === "finder" ? "No claims submitted against your found items yet." : "No claims yet. Run matching from My reports to review candidates."}
              </Empty>
            ) : (
              <ul className="divide-y divide-line">
                {claims.map((c) => (
                  <li key={c.id} className="flex items-center justify-between gap-3 py-2.5 first:pt-0 last:pb-0">
                    <div className="min-w-0">
                      <Link to={`/app/claims/${c.id}`} className="block truncate text-sm font-medium text-ink hover:text-accent">
                        {c.item_title}
                      </Link>
                      <p className="text-xs text-ink-subtle">Claim #{c.id} · {new Date(c.created_at).toLocaleDateString()}</p>
                    </div>
                    <StatusBadge status={c.status} />
                  </li>
                ))}
              </ul>
            )}
          </div>
        </Card>
      </div>
    </>
  );
}
