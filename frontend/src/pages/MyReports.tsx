import { useEffect, useState, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api, errorMessage } from "../api";
import { useAuth } from "../auth";
import { Card, Empty, ErrorText, PageHeader, StatusBadge } from "../components/ui";
import type { Report } from "../types";

function AddQuestion({ report, onDone }: { report: Report; onDone: () => void }) {
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState("");
  const [error, setError] = useState<string | null>(null);
  const atLimit = (report.private_evidence_count ?? 0) >= 5;
  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await api.post(`/reports/${report.id}/private-evidence`, { question, answer });
      setQuestion(""); setAnswer(""); onDone();
    } catch (err) { setError(errorMessage(err)); }
  };
  return (
    <form onSubmit={submit} className="mt-4 grid gap-2 border-t border-line pt-4 md:grid-cols-2">
      <input className="input" aria-label="New private question" placeholder="Private question" value={question} onChange={(e) => setQuestion(e.target.value)} disabled={atLimit} />
      <input className="input" aria-label="New private answer" placeholder="Private answer" value={answer} onChange={(e) => setAnswer(e.target.value)} disabled={atLimit} />
      <div className="md:col-span-2 flex items-center gap-3">
        <button className="btn-ghost" type="submit" disabled={atLimit}>
          {atLimit ? "Maximum 5 questions reached" : "Save private question"}
        </button>
        <ErrorText message={error} />
      </div>
    </form>
  );
}

export default function MyReports() {
  const { user } = useAuth();
  const [params] = useSearchParams();
  const [reports, setReports] = useState<Report[]>([]);
  const [openForm, setOpenForm] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const load = () => api.get<Report[]>("/reports/mine").then((r) => setReports(r.data)).catch((e) => setError(errorMessage(e)));
  useEffect(() => { load(); }, []);
  useEffect(() => {
    if (params.get("created")) setNotice("Report submitted. Staff will review it before it becomes visible.");
  }, [params]);

  const toggleStatus = async (r: Report) => {
    setError(null);
    try {
      const next = r.status === "closed" ? "open" : "closed";
      await api.patch(`/reports/${r.id}`, { status: next });
      load();
      setNotice(`Report #${r.id} marked ${next}.`);
    } catch (e) { setError(errorMessage(e)); }
  };

  return (
    <>
      <PageHeader title="My reports" subtitle="Approved lost reports can be matched against open found items." />
      {notice && <p className="mb-4 rounded-md border border-emerald-200 bg-emerald-50 px-4 py-2 text-sm text-emerald-800">{notice}</p>}
      <ErrorText message={error} />
      {reports.length === 0 ? <Empty>You have not created any reports yet.</Empty> : (
        <div className="grid gap-4">
          {reports.map((r) => (
            <Card key={r.id}>
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <p className="text-xs font-medium uppercase tracking-wider text-ink-subtle">
                    {r.report_type} · {r.category.replace(/_/g, " ")}
                  </p>
                  <h2 className="mt-0.5 text-base font-semibold text-ink">
                    <Link to={`/app/reports/${r.id}`} className="hover:text-accent">{r.title}</Link>
                  </h2>
                  <p className="mt-0.5 text-xs text-ink-muted">{r.location} · {new Date(r.occurred_at).toLocaleString()}</p>
                  {r.review_note && r.status === "rejected" && <p className="mt-2 text-sm text-rose-700">Reason: {r.review_note}</p>}
                </div>
                <StatusBadge status={r.status} />
              </div>
              <div className="mt-4 flex flex-wrap gap-2">
                <Link className="btn-ghost" to={`/app/reports/${r.id}`}>Item details</Link>
                {r.report_type === "lost" && user?.role === "owner" && r.status === "open" && (
                  <Link className="btn-primary" to={`/app/reports/${r.id}/matches`}>Find matches</Link>
                )}
                {r.report_type === "found" && (
                  <button className="btn-ghost" onClick={() => setOpenForm(openForm === r.id ? null : r.id)}>
                    Private questions ({r.private_evidence_count ?? 0})
                  </button>
                )}
                {r.active_claim_id && (
                  <Link className="btn-primary" to={r.active_claim_status === "approved" ? `/app/claims/${r.active_claim_id}/recovery` : `/app/claims/${r.active_claim_id}`}>
                    {r.active_claim_status === "approved" ? "Confirm recovery" : "View active claim"}
                  </Link>
                )}
                {(r.status === "open" || r.status === "closed") && (
                  <button className="btn-ghost" onClick={() => toggleStatus(r)}>
                    {r.status === "closed" ? "Reopen" : "Close report"}
                  </button>
                )}
              </div>
              {r.report_type === "found" && openForm === r.id && (
                <AddQuestion report={r} onDone={() => { load(); setNotice("Private question saved. Visible only to you and staff."); }} />
              )}
            </Card>
          ))}
        </div>
      )}
    </>
  );
}
