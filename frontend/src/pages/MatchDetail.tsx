import { useEffect, useState, type FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { AlertTriangle } from "lucide-react";
import { api, errorMessage } from "../api";
import { AuthImage } from "../components/AuthImage";
import { Card, ErrorText, PageHeader, SignalMeter, StatusBadge } from "../components/ui";
import type { Match } from "../types";

export default function MatchDetail() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const [match, setMatch] = useState<Match | null>(null);
  const [statement, setStatement] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api.get<Match>(`/matches/${id}`)
      .then((r) => setMatch(r.data))
      .catch((e) => setError(errorMessage(e)));
  }, [id]);

  const claim = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const { data } = await api.post<{ id: number }>(`/matches/${id}/claims`, { statement });
      navigate(`/app/claims/${data.id}`);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  if (error && !match) return <ErrorText message={error} />;
  if (!match) return <p className="text-sm text-ink-muted">Loading match…</p>;

  const f = match.found_item;
  return (
    <>
      <PageHeader
        title={f.title}
        subtitle={`Match #${match.id} · Scoring: ${match.scoring_source} · Visual: ${match.visual_source}`}
        actions={<StatusBadge status={match.claim_status ?? match.status} />}
      />
      <ErrorText message={error} />
      <div className="grid gap-6 lg:grid-cols-[1.6fr_1fr]">
        <div className="space-y-6">
          <Card className="space-y-4">
            <h2 className="text-sm font-semibold text-ink">Found item evidence</h2>
            {f.media_urls.length > 0 ? (
              <div className="grid gap-3 sm:grid-cols-2">
                {f.media_urls.map((u, i) => (
                  <div key={u} className="aspect-[4/3] overflow-hidden rounded-md border border-line bg-subtle">
                    <AuthImage url={u} alt={`Found item photo ${i + 1}`} className="h-full w-full object-cover" />
                  </div>
                ))}
              </div>
            ) : <p className="text-sm text-ink-subtle">No photographs uploaded for this found item.</p>}
            {f.description && <p className="text-sm leading-relaxed text-ink-muted">{f.description}</p>}
            <dl className="grid gap-3 border-t border-line pt-4 text-sm sm:grid-cols-2">
              <div><dt className="text-xs text-ink-subtle">Category</dt><dd className="mt-0.5 font-medium capitalize">{f.category.replace(/_/g, " ")}</dd></div>
              <div><dt className="text-xs text-ink-subtle">Location</dt><dd className="mt-0.5 font-medium">{f.location}</dd></div>
              <div><dt className="text-xs text-ink-subtle">Colour</dt><dd className="mt-0.5 font-medium">{f.color || "—"}</dd></div>
              <div><dt className="text-xs text-ink-subtle">Brand</dt><dd className="mt-0.5 font-medium">{f.brand || "—"}</dd></div>
              <div><dt className="text-xs text-ink-subtle">Found at</dt><dd className="mt-0.5 font-medium">{new Date(f.found_at).toLocaleString()}</dd></div>
              <div><dt className="text-xs text-ink-subtle">Distinctive marks</dt><dd className="mt-0.5 font-medium">{f.distinctive_marks || "—"}</dd></div>
            </dl>
          </Card>

          <Card className="space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold text-ink">Similarity signal breakdown</h2>
              <span className="font-mono text-base font-semibold text-ink tabular-nums">Score {match.score.toFixed(2)}</span>
            </div>
            <div className="grid gap-3 sm:grid-cols-2">
              {Object.entries(match.components).map(([k, v]) => (
                <SignalMeter key={k} label={k} value={v} />
              ))}
            </div>
            {match.contradictions.length > 0 && (
              <div className="flex items-start gap-2 rounded-md border border-rose-200 bg-rose-50 p-3 text-xs text-rose-800">
                <AlertTriangle size={15} className="mt-0.5 shrink-0" />
                <div>
                  <p className="font-semibold">Contradictions detected</p>
                  <ul className="mt-1 list-disc pl-4">{match.contradictions.map((c) => <li key={c}>{c}</li>)}</ul>
                </div>
              </div>
            )}
            <ul className="list-disc space-y-1 pl-4 text-sm text-ink-muted">
              {match.explanation.map((line, i) => <li key={i}>{line}</li>)}
            </ul>
            <p className="text-xs font-medium text-amber-800">{match.disclaimer}</p>
          </Card>
        </div>

        <Card className="h-fit space-y-4">
          <h2 className="text-sm font-semibold text-ink">Claim ownership</h2>
          <p className="text-xs leading-relaxed text-ink-muted">
            Claims are reviewed by human staff. You will be asked any private verification questions attached by the finder.
          </p>
          {match.claim_id ? (
            <div className="space-y-3">
              <p className="text-sm text-ink-muted">A claim is already open for this match.</p>
              <Link className="btn-primary w-full" to={`/app/claims/${match.claim_id}`}>Open claim #{match.claim_id}</Link>
            </div>
          ) : (
            <form onSubmit={claim} className="space-y-3">
              <label className="label" htmlFor="claim-stmt">Describe your lost item in your own words</label>
              <textarea id="claim-stmt" className="input min-h-28" minLength={10} maxLength={1500} required
                        value={statement} onChange={(e) => setStatement(e.target.value)}
                        placeholder="Describe distinguishing marks, brand, contents, or serial digits." />
              <button className="btn-primary w-full" disabled={busy} type="submit">
                {busy ? "Submitting…" : "Submit private claim"}
              </button>
            </form>
          )}
        </Card>
      </div>
    </>
  );
}
