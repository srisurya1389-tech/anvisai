import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, errorMessage } from "../api";
import { AuthImage } from "../components/AuthImage";
import { Card, Empty, ErrorText, MetricTile, PageHeader, StatusBadge } from "../components/ui";
import type { Claim, Report } from "../types";

interface Stats {
  pending_report_reviews: number; open_found_items: number; claims_awaiting_decision: number;
  escalated_claims: number; claims_investigating: number; recovered_items: number; scoring_mode: string;
}
interface AuditRow { id: number; action: string; entity: string; entity_id: string | null; created_at: string }

export default function Admin() {
  const [stats, setStats] = useState<Stats | null>(null);
  const [queue, setQueue] = useState<Report[]>([]);
  const [claims, setClaims] = useState<Claim[]>([]);
  const [claimFilter, setClaimFilter] = useState("all");
  const [audit, setAudit] = useState<AuditRow[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [notes, setNotes] = useState<Record<number, string>>({});

  const load = async (statusFilter = claimFilter) => {
    try {
      const [s, q, c, a] = await Promise.all([
        api.get<Stats>("/admin/dashboard"),
        api.get<Report[]>("/admin/reports", { params: { status: "pending_review" } }),
        api.get<Claim[]>("/admin/claims", { params: { status: statusFilter === "all" ? undefined : statusFilter } }),
        api.get<AuditRow[]>("/admin/audit", { params: { limit: 25 } }),
      ]);
      setStats(s.data); setQueue(q.data); setClaims(c.data); setAudit(a.data);
    } catch (e) { setError(errorMessage(e)); }
  };
  useEffect(() => { load(claimFilter); }, [claimFilter]); // eslint-disable-line react-hooks/exhaustive-deps

  const review = async (id: number, decision: "approve" | "reject") => {
    setError(null);
    try {
      await api.post(`/admin/reports/${id}/review`, { decision, note: notes[id] ?? "" });
      load(claimFilter);
    } catch (e) { setError(errorMessage(e)); }
  };

  const cards: [string, number | undefined][] = [
    ["Awaiting review", stats?.pending_report_reviews],
    ["Open found items", stats?.open_found_items],
    ["Claims to decide", stats?.claims_awaiting_decision],
    ["Escalated", stats?.escalated_claims],
    ["Investigating", stats?.claims_investigating],
    ["Recovered", stats?.recovered_items],
  ];

  return (
    <>
      <PageHeader
        title="Review center"
        subtitle={`Scoring mode: ${stats?.scoring_mode ?? "…"}`}
        actions={
          <>
            <Link className="btn-ghost" to="/app/admin/items">Items &amp; models</Link>
            <Link className="btn-ghost" to="/app/admin/agents">Agent log</Link>
            <Link className="btn-ghost" to="/app/admin/evaluation">Evaluation</Link>
          </>
        }
      />
      <ErrorText message={error} />
      <div className="grid gap-3 sm:grid-cols-3 xl:grid-cols-6">
        {cards.map(([label, value]) => (
          <MetricTile key={label} label={label} value={value ?? "–"} />
        ))}
      </div>

      <div className="mt-6 grid gap-6 xl:grid-cols-2">
        <Card className="p-0 overflow-hidden">
          <div className="border-b border-line px-5 py-3.5">
            <h2 className="text-sm font-semibold text-ink">Report review queue ({queue.length})</h2>
          </div>
          <div className="p-5">
            {queue.length === 0 ? <Empty>Nothing waiting for review.</Empty> : (
              <ul className="space-y-4">
                {queue.map((r) => (
                  <li key={r.id} className="rounded-md border border-line bg-canvas p-4">
                    <div className="flex justify-between gap-2">
                      <Link to={`/app/reports/${r.id}`} className="text-sm font-semibold text-ink hover:text-accent">{r.title}</Link>
                      <StatusBadge status={r.status} />
                    </div>
                    <p className="mt-0.5 text-xs text-ink-subtle">
                      {r.report_type} · {r.category.replace(/_/g, " ")} · {r.location}
                      {r.color ? ` · ${r.color}` : ""}{r.brand ? ` · ${r.brand}` : ""}
                    </p>
                    <p className="mt-2 text-sm text-ink-muted">{r.description}</p>
                    {r.distinctive_marks && <p className="mt-1 text-xs text-ink-subtle">Marks: {r.distinctive_marks}</p>}
                    {r.media_urls[0] && (
                      <AuthImage url={r.media_urls[0]} alt={`Preview of ${r.title}`} className="mt-3 h-28 w-44 rounded-md border border-line object-cover" />
                    )}
                    <input className="input mt-3" aria-label={`Note for report ${r.id}`} placeholder="Reason (required to reject)"
                           value={notes[r.id] ?? ""} onChange={(e) => setNotes({ ...notes, [r.id]: e.target.value })} />
                    <div className="mt-2.5 flex gap-2">
                      <button className="btn-primary py-1.5 text-xs" onClick={() => review(r.id, "approve")}>Approve</button>
                      <button className="btn-danger py-1.5 text-xs" onClick={() => review(r.id, "reject")}>Reject</button>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </Card>

        <Card className="p-0 overflow-hidden">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line px-5 py-3">
            <h2 className="text-sm font-semibold text-ink">Claims ({claims.length})</h2>
            <select className="input w-auto py-1 text-xs" aria-label="Filter claims" value={claimFilter} onChange={(e) => setClaimFilter(e.target.value)}>
              {["all", "investigating", "awaiting_admin_review", "escalated", "approved", "recovered", "rejected"].map((s) => (
                <option key={s} value={s}>{s.replace(/_/g, " ")}</option>
              ))}
            </select>
          </div>
          <div className="p-5">
            {claims.length === 0 ? <Empty>No claims in this state.</Empty> : (
              <ul className="divide-y divide-line">
                {claims.map((c) => (
                  <li key={c.id} className="flex items-center justify-between gap-3 py-2.5 first:pt-0 last:pb-0">
                    <Link className="truncate text-sm font-medium text-ink hover:text-accent" to={`/app/admin/claims/${c.id}`}>
                      #{c.id} {c.item_title}
                    </Link>
                    <StatusBadge status={c.status} />
                  </li>
                ))}
              </ul>
            )}
          </div>
        </Card>
      </div>

      <Card className="mt-6 p-0 overflow-hidden">
        <div className="border-b border-line px-5 py-3.5">
          <h2 className="text-sm font-semibold text-ink">Audit log (latest)</h2>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-line bg-subtle/50 text-xs uppercase text-ink-subtle">
              <tr><th className="px-5 py-2.5 font-medium">Time</th><th className="px-5 py-2.5 font-medium">Action</th><th className="px-5 py-2.5 font-medium">Entity</th></tr>
            </thead>
            <tbody className="divide-y divide-line">
              {audit.map((a) => (
                <tr key={a.id} className="hover:bg-subtle/30">
                  <td className="px-5 py-2.5 font-mono text-xs text-ink-subtle">{new Date(a.created_at).toLocaleString()}</td>
                  <td className="px-5 py-2.5 font-medium text-ink">{a.action}</td>
                  <td className="px-5 py-2.5 font-mono text-xs text-ink-muted">{a.entity} {a.entity_id}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </>
  );
}
