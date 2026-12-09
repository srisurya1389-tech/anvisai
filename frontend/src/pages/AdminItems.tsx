import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, errorMessage } from "../api";
import { Card, Empty, ErrorText, PageHeader, StatusBadge } from "../components/ui";
import type { AdminUser, Report } from "../types";

export default function AdminItems() {
  const [reports, setReports] = useState<Report[]>([]);
  const [users, setUsers] = useState<AdminUser[]>([]);
  const [status, setStatus] = useState("all");
  const [reportType, setReportType] = useState("all");
  const [q, setQ] = useState("");
  const [trainingMsg, setTrainingMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    try {
      const [rRes, uRes] = await Promise.all([
        api.get<Report[]>("/admin/reports", {
          params: { status, report_type: reportType, q: q || undefined },
        }),
        api.get<AdminUser[]>("/admin/users"),
      ]);
      setReports(rRes.data);
      setUsers(uRes.data);
    } catch (e) { setError(errorMessage(e)); }
  };

  useEffect(() => { load(); }, [status, reportType, q]); // eslint-disable-line react-hooks/exhaustive-deps

  const changeStatus = async (reportId: number, nextStatus: string) => {
    setError(null);
    try {
      await api.post(`/admin/reports/${reportId}/status`, { status: nextStatus, note: "Admin status update" });
      load();
    } catch (e) { setError(errorMessage(e)); }
  };

  const toggleUser = async (u: AdminUser) => {
    setError(null);
    try {
      await api.patch(`/admin/users/${u.id}`, { is_active: !u.is_active });
      load();
    } catch (e) { setError(errorMessage(e)); }
  };

  const triggerTrain = async (kind: "fusion" | "gnn") => {
    setBusy(true);
    setError(null);
    setTrainingMsg(null);
    try {
      const { data } = await api.post(`/admin/models/train-${kind}`, { epochs: 60, n_queries: 80 });
      setTrainingMsg(`${kind.toUpperCase()} checkpoint trained (${data.checkpoint_path}): ${JSON.stringify(data.metadata.validation_metrics)}`);
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <PageHeader title="Items, users &amp; models" subtitle="Manage all reported items, user accounts, and PyTorch model checkpoints." />
      {trainingMsg && <p className="mb-4 rounded-md border border-emerald-200 bg-emerald-50 px-4 py-2 font-mono text-xs text-emerald-900">{trainingMsg}</p>}
      <ErrorText message={error} />

      <Card className="mb-6">
        <h2 className="text-sm font-semibold text-ink">Model checkpoints (synthetic benchmark training)</h2>
        <p className="mt-1 mb-4 text-xs text-ink-muted">
          Trains PyTorch MultimodalFusionNet or LostFoundGNN checkpoints on reproducible synthetic benchmarks with provenance metadata.
        </p>
        <div className="flex flex-wrap gap-2">
          <button type="button" className="btn-primary" disabled={busy} onClick={() => triggerTrain("fusion")}>
            {busy ? "Training…" : "Train Fusion checkpoint"}
          </button>
          <button type="button" className="btn-ghost" disabled={busy} onClick={() => triggerTrain("gnn")}>
            {busy ? "Training…" : "Train GNN checkpoint"}
          </button>
        </div>
      </Card>

      <Card className="mb-6 p-0 overflow-hidden">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line px-5 py-3.5">
          <h2 className="text-sm font-semibold text-ink">All reported items ({reports.length})</h2>
          <div className="flex flex-wrap gap-2">
            <input aria-label="Search reports" className="input w-44 py-1.5 text-xs" placeholder="Search title/location…" value={q} onChange={(e) => setQ(e.target.value)} />
            <select className="input w-28 py-1.5 text-xs" aria-label="Report type filter" value={reportType} onChange={(e) => setReportType(e.target.value)}>
              <option value="all">All types</option>
              <option value="lost">Lost</option>
              <option value="found">Found</option>
            </select>
            <select className="input w-36 py-1.5 text-xs" aria-label="Report status filter" value={status} onChange={(e) => setStatus(e.target.value)}>
              {["all", "pending_review", "open", "under_investigation", "recovery_pending", "recovered", "closed", "rejected"].map((s) => (
                <option key={s} value={s}>{s.replace(/_/g, " ")}</option>
              ))}
            </select>
          </div>
        </div>
        {reports.length === 0 ? <div className="p-5"><Empty>No items match the current filter.</Empty></div> : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-line bg-subtle/50 text-xs uppercase text-ink-subtle">
                <tr>
                  <th className="px-5 py-2.5 font-medium">ID</th>
                  <th className="px-5 py-2.5 font-medium">Item</th>
                  <th className="px-5 py-2.5 font-medium">Type</th>
                  <th className="px-5 py-2.5 font-medium">Reporter</th>
                  <th className="px-5 py-2.5 font-medium">Status</th>
                  <th className="px-5 py-2.5 font-medium">Update status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {reports.map((r) => (
                  <tr key={r.id} className="hover:bg-subtle/30">
                    <td className="px-5 py-2.5 font-mono text-xs text-ink-subtle">#{r.id}</td>
                    <td className="px-5 py-2.5"><Link className="font-medium text-ink hover:text-accent" to={`/app/reports/${r.id}`}>{r.title}</Link></td>
                    <td className="px-5 py-2.5 capitalize text-ink-muted">{r.report_type}</td>
                    <td className="px-5 py-2.5 text-xs text-ink-muted">{r.reporter_email || "—"}</td>
                    <td className="px-5 py-2.5"><StatusBadge status={r.status} /></td>
                    <td className="px-5 py-2.5">
                      <select
                        aria-label={`Status for report ${r.id}`}
                        className="input w-36 py-1 text-xs"
                        value={r.status}
                        onChange={(e) => changeStatus(r.id, e.target.value)}
                      >
                        {["pending_review", "open", "closed", "rejected", "recovered"].map((s) => (
                          <option key={s} value={s}>{s.replace(/_/g, " ")}</option>
                        ))}
                      </select>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <Card className="p-0 overflow-hidden">
        <div className="border-b border-line px-5 py-3.5">
          <h2 className="text-sm font-semibold text-ink">Users ({users.length})</h2>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-line bg-subtle/50 text-xs uppercase text-ink-subtle">
              <tr>
                <th className="px-5 py-2.5 font-medium">Name</th>
                <th className="px-5 py-2.5 font-medium">Email</th>
                <th className="px-5 py-2.5 font-medium">Role</th>
                <th className="px-5 py-2.5 font-medium">Status</th>
                <th className="px-5 py-2.5 font-medium">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {users.map((u) => (
                <tr key={u.id} className="hover:bg-subtle/30">
                  <td className="px-5 py-2.5 font-medium text-ink">{u.full_name}</td>
                  <td className="px-5 py-2.5 text-ink-muted">{u.email}</td>
                  <td className="px-5 py-2.5 capitalize text-ink-muted">{u.role}</td>
                  <td className="px-5 py-2.5 text-xs">{u.is_active ? "Active" : "Disabled"}</td>
                  <td className="px-5 py-2.5">
                    <button type="button" className="btn-ghost py-1 text-xs" onClick={() => toggleUser(u)}>
                      {u.is_active ? "Disable" : "Enable"}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </>
  );
}
