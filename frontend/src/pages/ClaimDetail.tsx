import { useEffect, useState, type FormEvent } from "react";
import { Link, useParams } from "react-router-dom";
import { api, errorMessage } from "../api";
import { useAuth } from "../auth";
import { Card, ErrorText, LoadingState, PageHeader, StatusBadge } from "../components/ui";
import type { Claim, TimelineEvent } from "../types";

function Section({ title, items }: { title: string; items?: string[] }) {
  return (
    <div>
      <h3 className="text-xs font-semibold uppercase tracking-wider text-ink-subtle">{title}</h3>
      {items && items.length ? (
        <ul className="mt-1.5 list-disc space-y-1 pl-4 text-sm text-ink-muted">{items.map((i) => <li key={i}>{i}</li>)}</ul>
      ) : <p className="mt-1 text-sm text-ink-subtle">None</p>}
    </div>
  );
}

function Decision({ claim, onDone }: { claim: Claim; onDone: (c: Claim) => void }) {
  const [decision, setDecision] = useState<"approve" | "reject">("approve");
  const [note, setNote] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [code, setCode] = useState<string | null>(null);
  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      const { data } = await api.post<Claim>(`/admin/claims/${claim.id}/decision`, { decision, note });
      setCode(data.recovery_code ?? null);
      onDone(data);
    } catch (err) { setError(errorMessage(err)); }
  };
  return (
    <Card>
      <h2 className="text-sm font-semibold text-ink">Staff decision</h2>
      <p className="mt-1 mb-4 text-xs leading-relaxed text-ink-muted">
        Only staff can approve ownership. A note is required for rejections and escalated claims.
      </p>
      <form onSubmit={submit} className="space-y-3">
        <fieldset className="flex gap-4 text-sm">
          <legend className="sr-only">Decision</legend>
          <label className="flex items-center gap-2 font-medium text-ink">
            <input type="radio" checked={decision === "approve"} onChange={() => setDecision("approve")} /> Approve
          </label>
          <label className="flex items-center gap-2 font-medium text-ink">
            <input type="radio" checked={decision === "reject"} onChange={() => setDecision("reject")} /> Reject
          </label>
        </fieldset>
        <textarea className="input" aria-label="Reviewer note" placeholder="Reviewer note (e.g. identity checked in person)" value={note} onChange={(e) => setNote(e.target.value)} />
        <button className="btn-primary w-full" type="submit">Record decision</button>
        <ErrorText message={error} />
      </form>
      {code && (
        <div className="mt-4 rounded-md border border-emerald-200 bg-emerald-50 p-4">
          <p className="text-xs font-semibold uppercase tracking-wider text-emerald-800">One-time recovery code</p>
          <p className="mt-1 font-mono text-2xl font-semibold tracking-widest text-emerald-950" data-testid="recovery-code">{code}</p>
          <p className="mt-2 text-xs text-emerald-800">Shown once. Give it to the claimant at the desk. Only a keyed hash is stored.</p>
        </div>
      )}
    </Card>
  );
}

export default function ClaimDetail({ adminView = false }: { adminView?: boolean }) {
  const { id } = useParams<{ id: string }>();
  const { user } = useAuth();
  const [claim, setClaim] = useState<Claim | null>(null);
  const [timeline, setTimeline] = useState<TimelineEvent[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const base = adminView ? "/admin/claims" : "/claims";
    api.get<Claim>(`${base}/${id}`).then((r) => setClaim(r.data)).catch((e) => setError(errorMessage(e)));
    api.get<TimelineEvent[]>(`/claims/${id}/timeline`).then((r) => setTimeline(r.data)).catch(() => undefined);
  }, [id, adminView]);

  if (error) return <ErrorText message={error} />;
  if (!claim) return <LoadingState label="Loading claim…" />;
  const isClaimant = !adminView && !claim.is_finder_view && user?.role !== "admin";
  const canDecide = adminView && ["investigating", "awaiting_admin_review", "escalated"].includes(claim.status);

  return (
    <>
      <PageHeader
        title={claim.item_title}
        subtitle={`Claim #${claim.id} · Opened ${new Date(claim.created_at).toLocaleString()}`}
        actions={
          <>
            <StatusBadge status={claim.status} />
            {(claim.status === "approved" || claim.status === "recovered") && (
              <Link to={`/app/claims/${claim.id}/recovery`} className="btn-primary">Recovery tracking</Link>
            )}
          </>
        }
      />
      <div className="grid gap-6 lg:grid-cols-[2fr_1fr]">
        <div className="space-y-6">
          {claim.is_finder_view ? (
            <Card className="space-y-4">
              <h2 className="text-sm font-semibold text-ink">Claim on an item you found</h2>
              <p className="text-sm text-ink-muted">
                Staff are verifying ownership with the claimant. Claimant private details remain confidential.
              </p>
              {claim.status === "approved" && (
                <Link to={`/app/claims/${claim.id}/recovery`} className="btn-primary w-fit">
                  Confirm handover with recovery code
                </Link>
              )}
            </Card>
          ) : (
            <Card className="space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="text-sm font-semibold text-ink">Verification &amp; Evidence Discovery</h2>
                <span className="pill border-line bg-subtle text-ink-muted">Guided triage</span>
              </div>
              <Section title="Identified evidence gaps to clarify" items={claim.prompts} />
              <div>
                <h3 className="text-xs font-semibold uppercase tracking-wider text-ink-subtle">Ownership verification questions</h3>
                {claim.questions.length === 0 ? <p className="mt-1 text-sm text-ink-subtle">No private questions for this item.</p> : (
                  <ul className="mt-2 space-y-2 text-sm">
                    {claim.questions.map((q, i) => (
                      <li key={q.check_id} className="flex items-center justify-between gap-3 rounded-md border border-line bg-subtle/40 px-3 py-2">
                        <span className="text-ink">{i + 1}. {q.question}</span>
                        <span className={`text-xs font-medium ${q.answered ? "text-emerald-700" : "text-amber-700"}`}>
                          {q.answered ? "Answered" : "Pending"}
                        </span>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
              {isClaimant && claim.status === "investigating" && (
                <Link to={`/app/claims/${claim.id}/verify`} className="btn-primary">
                  {claim.questions.length === 0 ? "Continue to staff review" : "Answer verification questions"}
                </Link>
              )}
              {isClaimant && (claim.status === "approved" || claim.status === "recovered") && (
                <Link to={`/app/claims/${claim.id}/recovery`} className="btn-ghost">Recovery tracking</Link>
              )}
            </Card>
          )}

          {adminView && (
            <Card className="space-y-4">
              <h2 className="text-sm font-semibold text-ink">Evidence summary (staff only)</h2>
              <p className="rounded-md border border-line bg-subtle/40 p-3 text-sm text-ink">
                <span className="block text-xs font-medium text-ink-subtle mb-1">Claimant statement</span>
                {claim.statement}
              </p>
              <div className="grid gap-4 sm:grid-cols-2">
                <Section title="Matching attributes" items={claim.matching_attributes} />
                <Section title="Missing evidence" items={claim.missing_evidence} />
                <Section title="Contradictions" items={claim.contradictions} />
                <Section title="Critic flags" items={claim.critic_flags} />
              </div>
              <p className="text-xs text-ink-muted">
                Triage priority: <span className="font-mono font-semibold text-ink">{claim.triage_confidence?.toFixed(2) ?? "n/a"}</span> (heuristic only, not accuracy).
              </p>
              <div className="border-t border-line pt-3">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-ink-subtle">Verification results</h3>
                <ul className="mt-1.5 space-y-1 text-sm text-ink-muted">{claim.checks?.map((c) => (
                  <li key={c.check_id}>
                    Question #{c.check_id}: <strong className="text-ink">{c.result ?? "unanswered"}</strong>
                    {c.score !== null && c.score !== undefined ? ` (token F1 ${c.score.toFixed(2)})` : ""}
                  </li>
                ))}</ul>
              </div>
              <Link className="inline-block text-xs font-medium text-accent hover:underline" to="/app/admin/agents">View full agent log →</Link>
            </Card>
          )}
        </div>

        <div className="space-y-6">
          {canDecide && <Decision claim={claim} onDone={setClaim} />}
          {adminView && claim.status === "approved" && (
            <Card className="space-y-3">
              <h2 className="text-sm font-semibold text-ink">Pickup &amp; recovery</h2>
              <p className="text-xs leading-relaxed text-ink-muted">
                This claim is approved. Confirm pickup once the claimant presents their recovery code.
              </p>
              <Link className="btn-primary w-full" to={`/app/claims/${claim.id}/recovery`}>
                Confirm recovery code
              </Link>
            </Card>
          )}
          <Card>
            <h2 className="mb-3 text-sm font-semibold text-ink">Activity</h2>
            {timeline.length === 0 ? <p className="text-sm text-ink-subtle">No activity yet.</p> : (
              <ol className="space-y-3 text-sm">
                {timeline.map((e) => (
                  <li key={e.id} className="border-l-2 border-line-strong pl-3">
                    <p className="text-[11px] text-ink-subtle">{new Date(e.created_at).toLocaleString()} · {e.agent}</p>
                    <p className="text-ink">{e.action}{typeof e.detail.message === "string" ? `: ${e.detail.message}` : ""}</p>
                  </li>
                ))}
              </ol>
            )}
          </Card>
        </div>
      </div>
    </>
  );
}
