import { useEffect, useState, type FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { AlertTriangle, RefreshCw } from "lucide-react";
import { api, errorMessage } from "../api";
import { AuthImage } from "../components/AuthImage";
import { Card, Empty, ErrorText, PageHeader, SignalMeter, StatusBadge } from "../components/ui";
import type { Match, Report } from "../types";

function PhotoFrame({ url, label }: { url?: string; label: string }) {
  return (
    <div className="space-y-1.5">
      <p className="text-[11px] font-medium uppercase tracking-wider text-ink-subtle">{label}</p>
      <div className="aspect-[4/3] w-full overflow-hidden rounded-md border border-line bg-subtle">
        {url ? (
          <AuthImage url={url} alt={label} className="h-full w-full object-cover" />
        ) : (
          <div className="flex h-full items-center justify-center text-xs text-ink-subtle">No photograph</div>
        )}
      </div>
    </div>
  );
}

function MatchCard({
  match,
  lostReport,
  onClaimed,
}: {
  match: Match;
  lostReport: Report | null;
  onClaimed: (claimId: number) => void;
}) {
  const [statement, setStatement] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const f = match.found_item;

  const claim = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const { data } = await api.post<{ id: number }>(`/matches/${match.id}/claims`, { statement });
      onClaimed(data.id);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Card className="p-0 overflow-hidden">
      {/* Header strip */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line bg-subtle/40 px-5 py-3.5">
        <div className="min-w-0">
          <div className="flex items-center gap-2.5">
            <h2 className="text-base font-semibold text-ink">
              <Link to={`/app/matches/${match.id}`} className="hover:text-accent">{f.title}</Link>
            </h2>
            {match.claim_status && <StatusBadge status={match.claim_status} />}
          </div>
          <p className="mt-0.5 text-xs text-ink-muted">
            {f.location} · Found {new Date(f.found_at).toLocaleString()}
          </p>
        </div>
        <div className="text-right">
          <p className="text-xs font-medium text-ink-subtle">Triage score</p>
          <p className="font-mono text-lg font-semibold text-ink tabular-nums" aria-label={`Triage score ${match.score.toFixed(2)}`}>
            {match.score.toFixed(2)}
          </p>
        </div>
      </div>

      <div className="grid gap-6 p-5 lg:grid-cols-[300px_1fr]">
        {/* Side-by-side photograph comparison */}
        <div className="space-y-4">
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-1">
            <PhotoFrame url={lostReport?.media_urls[0]} label="Your lost item" />
            <PhotoFrame url={f.media_urls[0]} label={`Found item #${f.id}`} />
          </div>
          <div className="rounded-md border border-line bg-subtle/40 p-3 text-[11px] text-ink-muted space-y-1">
            <p><strong className="text-ink">Scoring:</strong> {match.scoring_source}</p>
            <p><strong className="text-ink">Visual:</strong> {match.visual_source}</p>
          </div>
        </div>

        {/* Attributes, signals, rationale, and claim form */}
        <div className="space-y-5">
          <div className="grid gap-x-6 gap-y-2.5 sm:grid-cols-2 md:grid-cols-3">
            {Object.entries(match.components).map(([k, v]) => (
              <SignalMeter key={k} label={k} value={v} />
            ))}
          </div>

          <dl className="grid gap-2 rounded-md border border-line bg-canvas p-3.5 text-xs sm:grid-cols-4">
            <div><dt className="text-ink-subtle">Category</dt><dd className="mt-0.5 font-medium capitalize text-ink">{f.category.replace(/_/g, " ")}</dd></div>
            <div><dt className="text-ink-subtle">Colour</dt><dd className="mt-0.5 font-medium text-ink">{f.color || "—"}</dd></div>
            <div><dt className="text-ink-subtle">Brand</dt><dd className="mt-0.5 font-medium text-ink">{f.brand || "—"}</dd></div>
            <div><dt className="text-ink-subtle">Marks</dt><dd className="mt-0.5 font-medium text-ink">{f.distinctive_marks || "—"}</dd></div>
          </dl>

          {match.contradictions.length > 0 && (
            <div className="flex items-start gap-2 rounded-md border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs text-rose-800">
              <AlertTriangle size={15} className="mt-0.5 shrink-0" />
              <div>
                <strong>Contradictions:</strong> {match.contradictions.join("; ")}
              </div>
            </div>
          )}

          <div>
            <h3 className="text-xs font-semibold uppercase tracking-wider text-ink-subtle">Why this candidate was suggested</h3>
            <ul className="mt-2 list-disc space-y-1 pl-4 text-sm text-ink-muted">
              {match.explanation.map((line, i) => <li key={i}>{line}</li>)}
            </ul>
            <p className="mt-2 text-xs font-medium text-amber-800">{match.disclaimer}</p>
          </div>

          <div className="border-t border-line pt-4">
            {match.claim_id ? (
              <div className="flex flex-wrap items-center gap-2">
                <Link className="btn-primary" to={`/app/claims/${match.claim_id}`}>View claim #{match.claim_id}</Link>
                <Link className="btn-ghost" to={`/app/matches/${match.id}`}>Inspect match details</Link>
              </div>
            ) : (
              <form onSubmit={claim} className="space-y-3">
                <label className="label" htmlFor={`stmt-${match.id}`}>
                  Submit a claim for human verification (describe details only the owner would know)
                </label>
                <textarea
                  id={`stmt-${match.id}`}
                  className="input min-h-20"
                  minLength={10}
                  maxLength={1500}
                  required
                  value={statement}
                  onChange={(e) => setStatement(e.target.value)}
                  placeholder="Describe colour, brand, contents, scratches, or serial numbers."
                />
                <div className="flex flex-wrap items-center gap-2">
                  <button className="btn-primary" disabled={busy} type="submit">
                    {busy ? "Submitting…" : "Submit claim"}
                  </button>
                  <Link className="btn-ghost" to={`/app/matches/${match.id}`}>Full comparison</Link>
                  <ErrorText message={error} />
                </div>
              </form>
            )}
          </div>
        </div>
      </div>
    </Card>
  );
}

export default function MatchResults() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const [lostReport, setLostReport] = useState<Report | null>(null);
  const [matches, setMatches] = useState<Match[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [running, setRunning] = useState(false);
  const [loaded, setLoaded] = useState(false);

  useEffect(() => {
    Promise.all([
      api.get<Match[]>(`/reports/${id}/matches`),
      api.get<Report>(`/reports/${id}`).catch(() => ({ data: null })),
    ])
      .then(([mRes, rRes]) => {
        setMatches(mRes.data);
        setLostReport(rRes.data);
      })
      .catch((e) => setError(errorMessage(e)))
      .finally(() => setLoaded(true));
  }, [id]);

  const run = async () => {
    setRunning(true);
    setError(null);
    try {
      const { data } = await api.post<{ matches: Match[] }>(`/reports/${id}/matches/run`);
      setMatches(data.matches);
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setRunning(false);
    }
  };

  return (
    <>
      <PageHeader
        title="Candidate match results"
        subtitle="Ranked comparison against approved found items. Similarity is a triage signal only; staff verify every claim."
        actions={
          <button className="btn-primary" onClick={run} disabled={running}>
            <RefreshCw size={14} className={running ? "animate-spin" : ""} />
            {running ? "Matching…" : "Run matching"}
          </button>
        }
      />

      {lostReport && (
        <Card className="mb-6 flex flex-wrap items-center gap-4 bg-subtle/40 p-4">
          <div className="h-14 w-14 shrink-0 overflow-hidden rounded-md border border-line bg-surface">
            {lostReport.media_urls[0] ? (
              <AuthImage url={lostReport.media_urls[0]} alt={lostReport.title} className="h-full w-full object-cover" />
            ) : (
              <div className="flex h-full items-center justify-center text-[10px] text-ink-subtle">No img</div>
            )}
          </div>
          <div className="min-w-0 flex-1">
            <p className="text-[11px] font-medium uppercase tracking-wider text-ink-subtle">Your reported lost item</p>
            <Link to={`/app/reports/${lostReport.id}`} className="text-sm font-semibold text-ink hover:text-accent">
              {lostReport.title}
            </Link>
            <p className="text-xs text-ink-muted">
              {lostReport.category.replace(/_/g, " ")} · {lostReport.location} · {new Date(lostReport.occurred_at).toLocaleDateString()}
            </p>
          </div>
          <StatusBadge status={lostReport.status} />
        </Card>
      )}

      <ErrorText message={error} />
      {loaded && matches.length === 0 && (
        <Empty>No candidate matches yet. Click Run matching to compare against approved found items.</Empty>
      )}
      <div className="grid gap-5 animate-enter">
        {matches.map((m) => (
          <MatchCard
            key={m.id}
            match={m}
            lostReport={lostReport}
            onClaimed={(cid) => navigate(`/app/claims/${cid}`)}
          />
        ))}
      </div>
    </>
  );
}
