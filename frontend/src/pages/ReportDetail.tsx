import { useEffect, useState, type FormEvent } from "react";
import { Link, useParams } from "react-router-dom";
import { Trash2 } from "lucide-react";
import { api, errorMessage } from "../api";
import { useAuth } from "../auth";
import { AuthImage } from "../components/AuthImage";
import { Card, ErrorText, PageHeader, StatusBadge } from "../components/ui";
import type { Report } from "../types";

interface PrivateQ { id: number; question: string }

export default function ReportDetail() {
  const { id } = useParams<{ id: string }>();
  const { user } = useAuth();
  const [report, setReport] = useState<Report | null>(null);
  const [questions, setQuestions] = useState<PrivateQ[]>([]);
  const [newQ, setNewQ] = useState("");
  const [newA, setNewA] = useState("");
  const [editing, setEditing] = useState(false);
  const [editForm, setEditForm] = useState({ title: "", description: "", color: "", brand: "", distinctive_marks: "", location_name: "", zone: "" });
  const [files, setFiles] = useState<FileList | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    try {
      const { data } = await api.get<Report>(`/reports/${id}`);
      setReport(data);
      setEditForm({
        title: data.title,
        description: data.description,
        color: data.color,
        brand: data.brand,
        distinctive_marks: data.distinctive_marks,
        location_name: data.location,
        zone: data.zone,
      });
      if (data.report_type === "found" && (data.is_owner || user?.role === "admin")) {
        const qRes = await api.get<PrivateQ[]>(`/reports/${id}/private-evidence`).catch(() => ({ data: [] }));
        setQuestions(qRes.data);
      }
    } catch (e) { setError(errorMessage(e)); }
  };

  useEffect(() => { load(); }, [id]); // eslint-disable-line react-hooks/exhaustive-deps

  const saveEdit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await api.patch(`/reports/${id}`, editForm);
      setEditing(false);
      setNotice("Report details updated.");
      load();
    } catch (err) { setError(errorMessage(err)); }
  };

  const toggleClose = async () => {
    if (!report) return;
    setError(null);
    try {
      const next = report.status === "closed" ? "open" : "closed";
      await api.patch(`/reports/${id}`, { status: next });
      setNotice(`Report marked ${next}.`);
      load();
    } catch (err) { setError(errorMessage(err)); }
  };

  const uploadMore = async (e: FormEvent) => {
    e.preventDefault();
    if (!files || files.length === 0) return;
    setError(null);
    const data = new FormData();
    Array.from(files).forEach((f) => data.append("files", f));
    try {
      await api.post(`/reports/${id}/media`, data);
      setFiles(null);
      setNotice("Photo(s) uploaded.");
      load();
    } catch (err) { setError(errorMessage(err)); }
  };

  const removeMedia = async (mediaId: number) => {
    setError(null);
    try {
      await api.delete(`/reports/${id}/media/${mediaId}`);
      setNotice("Photo deleted.");
      load();
    } catch (err) { setError(errorMessage(err)); }
  };

  const addQuestion = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await api.post(`/reports/${id}/private-evidence`, { question: newQ, answer: newA });
      setNewQ(""); setNewA("");
      setNotice("Private verification question saved.");
      load();
    } catch (err) { setError(errorMessage(err)); }
  };

  const deleteQuestion = async (evId: number) => {
    setError(null);
    try {
      await api.delete(`/reports/${id}/private-evidence/${evId}`);
      setNotice("Private verification question deleted.");
      load();
    } catch (err) { setError(errorMessage(err)); }
  };

  if (error && !report) return <ErrorText message={error} />;
  if (!report) return <p className="text-sm text-ink-muted">Loading item…</p>;

  const canModify = (report.is_owner || user?.role === "admin") && !["under_investigation", "recovery_pending", "recovered"].includes(report.status);
  const canSeePrivate = report.report_type === "found" && (report.is_owner || user?.role === "admin");

  return (
    <>
      <PageHeader
        title={report.title}
        subtitle={`${report.report_type.toUpperCase()} · ${report.category.replace(/_/g, " ")} · ${report.location}`}
        actions={
          <>
            <StatusBadge status={report.status} />
            {report.report_type === "lost" && report.is_owner && report.status === "open" && (
              <Link className="btn-primary" to={`/app/reports/${report.id}/matches`}>Find matches</Link>
            )}
            {report.active_claim_id && (
              <Link className="btn-primary" to={report.active_claim_status === "approved" ? `/app/claims/${report.active_claim_id}/recovery` : `/app/claims/${report.active_claim_id}`}>
                {report.active_claim_status === "approved" ? "Confirm recovery" : "Active claim"}
              </Link>
            )}
          </>
        }
      />
      {notice && <p className="mb-4 rounded-md border border-emerald-200 bg-emerald-50 px-4 py-2 text-sm text-emerald-800">{notice}</p>}
      <ErrorText message={error} />

      <div className="grid gap-6 lg:grid-cols-[2fr_1fr]">
        <div className="space-y-6">
          <Card className="space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold text-ink">Item description</h2>
              {canModify && (
                <div className="flex gap-2">
                  <button type="button" className="btn-ghost py-1.5 text-xs" onClick={() => setEditing(!editing)}>
                    {editing ? "Cancel edit" : "Edit item"}
                  </button>
                  {(report.status === "open" || report.status === "closed") && (
                    <button type="button" className="btn-ghost py-1.5 text-xs" onClick={toggleClose}>
                      {report.status === "closed" ? "Reopen" : "Close report"}
                    </button>
                  )}
                </div>
              )}
            </div>
            {editing ? (
              <form onSubmit={saveEdit} className="grid gap-3 md:grid-cols-2">
                <div className="md:col-span-2">
                  <label className="label" htmlFor="edit-title">Item title</label>
                  <input id="edit-title" className="input" value={editForm.title} onChange={(e) => setEditForm({ ...editForm, title: e.target.value })} required minLength={3} />
                </div>
                <div className="md:col-span-2">
                  <label className="label" htmlFor="edit-desc">Description</label>
                  <textarea id="edit-desc" className="input min-h-24" value={editForm.description} onChange={(e) => setEditForm({ ...editForm, description: e.target.value })} required minLength={10} />
                </div>
                <div>
                  <label className="label" htmlFor="edit-color">Colour</label>
                  <input id="edit-color" className="input" placeholder="Colour" value={editForm.color} onChange={(e) => setEditForm({ ...editForm, color: e.target.value })} />
                </div>
                <div>
                  <label className="label" htmlFor="edit-brand">Brand</label>
                  <input id="edit-brand" className="input" placeholder="Brand" value={editForm.brand} onChange={(e) => setEditForm({ ...editForm, brand: e.target.value })} />
                </div>
                <div>
                  <label className="label" htmlFor="edit-loc">Location</label>
                  <input id="edit-loc" className="input" placeholder="Location" value={editForm.location_name} onChange={(e) => setEditForm({ ...editForm, location_name: e.target.value })} required />
                </div>
                <div>
                  <label className="label" htmlFor="edit-zone">Zone</label>
                  <input id="edit-zone" className="input" placeholder="Zone" value={editForm.zone} onChange={(e) => setEditForm({ ...editForm, zone: e.target.value })} />
                </div>
                <div className="md:col-span-2">
                  <label className="label" htmlFor="edit-marks">Distinctive marks</label>
                  <input id="edit-marks" className="input" placeholder="Distinctive marks" value={editForm.distinctive_marks} onChange={(e) => setEditForm({ ...editForm, distinctive_marks: e.target.value })} />
                </div>
                <button className="btn-primary w-fit" type="submit">Save changes</button>
              </form>
            ) : (
              <>
                <p className="text-sm leading-relaxed text-ink-muted">{report.description}</p>
                <dl className="grid gap-3 border-t border-line pt-4 text-sm sm:grid-cols-2">
                  <div><dt className="text-xs text-ink-subtle">Colour</dt><dd className="mt-0.5 font-medium">{report.color || "—"}</dd></div>
                  <div><dt className="text-xs text-ink-subtle">Brand</dt><dd className="mt-0.5 font-medium">{report.brand || "—"}</dd></div>
                  <div><dt className="text-xs text-ink-subtle">Location / zone</dt><dd className="mt-0.5 font-medium">{report.location}{report.zone ? ` (${report.zone})` : ""}</dd></div>
                  <div><dt className="text-xs text-ink-subtle">Occurred at</dt><dd className="mt-0.5 font-medium">{new Date(report.occurred_at).toLocaleString()}</dd></div>
                  <div className="sm:col-span-2"><dt className="text-xs text-ink-subtle">Distinctive marks</dt><dd className="mt-0.5 font-medium">{report.distinctive_marks || "—"}</dd></div>
                </dl>
                {report.features && report.features.length > 0 && (
                  <div className="flex flex-wrap gap-1.5 pt-2">
                    {report.features.map((f, idx) => (
                      <span key={`${f.key}-${f.value}-${idx}`} className="pill border-line bg-subtle text-ink-muted">
                        {f.key}: {f.value}
                      </span>
                    ))}
                  </div>
                )}
              </>
            )}
          </Card>

          <Card className="space-y-4">
            <h2 className="text-sm font-semibold text-ink">Photographs ({report.media_urls.length}/4)</h2>
            {report.media && report.media.length > 0 ? (
              <div className="grid gap-4 sm:grid-cols-2">
                {report.media.map((m) => (
                  <div key={m.id} className="overflow-hidden rounded-md border border-line bg-subtle">
                    <AuthImage url={m.url} alt={`Photo of ${report.title}`} className="h-48 w-full object-cover" />
                    <div className="flex items-center justify-between border-t border-line bg-surface px-3 py-1.5 text-xs text-ink-subtle">
                      <span className="font-mono">{m.storage_backend.toUpperCase()} · {(m.size_bytes / 1024).toFixed(0)} KB</span>
                      {canModify && (
                        <button type="button" className="text-rose-600 hover:text-rose-800" onClick={() => removeMedia(m.id)} aria-label={`Delete photo ${m.id}`}>
                          <Trash2 size={14} />
                        </button>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            ) : <p className="text-sm text-ink-subtle">No photos uploaded.</p>}
            {canModify && report.media_urls.length < 4 && (
              <form onSubmit={uploadMore} className="flex flex-wrap items-center gap-3 border-t border-line pt-4">
                <label htmlFor="add-photos" className="sr-only">Upload additional photographs</label>
                <input id="add-photos" type="file" accept="image/jpeg,image/png,image/webp" multiple onChange={(e) => setFiles(e.target.files)} className="text-xs text-ink-muted" />
                <button className="btn-ghost" type="submit">Upload photo</button>
              </form>
            )}
          </Card>
        </div>

        <div className="space-y-6">
          {canSeePrivate && (
            <Card className="space-y-4">
              <h2 className="text-sm font-semibold text-ink">Private verification questions ({questions.length}/5)</h2>
              <p className="text-xs text-ink-muted">Only question prompts are listed. Answers remain salted HMAC digests.</p>
              {questions.length === 0 ? <p className="text-sm text-ink-subtle">No questions added yet.</p> : (
                <ul className="space-y-2 text-sm">
                  {questions.map((q) => (
                    <li key={q.id} className="flex items-center justify-between gap-2 rounded-md border border-line bg-subtle/40 px-3 py-2">
                      <span>{q.question}</span>
                      {canModify && (
                        <button type="button" className="text-rose-600 hover:text-rose-800" onClick={() => deleteQuestion(q.id)} aria-label={`Delete question ${q.id}`}>
                          <Trash2 size={14} />
                        </button>
                      )}
                    </li>
                  ))}
                </ul>
              )}
              {canModify && report.is_owner && questions.length < 5 && (
                <form onSubmit={addQuestion} className="space-y-2 border-t border-line pt-3">
                  <div>
                    <label className="label" htmlFor="new-private-q">New question</label>
                    <input id="new-private-q" className="input" placeholder="Question" value={newQ} onChange={(e) => setNewQ(e.target.value)} required minLength={8} />
                  </div>
                  <div>
                    <label className="label" htmlFor="new-private-a">Private answer</label>
                    <input id="new-private-a" className="input" placeholder="Private answer" value={newA} onChange={(e) => setNewA(e.target.value)} required minLength={2} />
                  </div>
                  <button className="btn-primary w-full" type="submit">Add private question</button>
                </form>
              )}
            </Card>
          )}
          <Card className="space-y-2 text-xs text-ink-muted">
            <h2 className="text-sm font-semibold text-ink">Record metadata</h2>
            <p className="font-mono">Report #{report.id}</p>
            <p>Created: {new Date(report.created_at).toLocaleString()}</p>
            {report.review_note && <p>Reviewer note: {report.review_note}</p>}
          </Card>
        </div>
      </div>
    </>
  );
}
