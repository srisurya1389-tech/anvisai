import { useEffect, useState, type FormEvent } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { api, errorMessage } from "../api";
import { Card, ErrorText, LoadingState, PageHeader } from "../components/ui";
import type { Claim } from "../types";

export default function Verify() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const [claim, setClaim] = useState<Claim | null>(null);
  const [answers, setAnswers] = useState<Record<number, string>>({});
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api.get<Claim>(`/claims/${id}`).then((r) => setClaim(r.data)).catch((e) => setError(errorMessage(e)));
  }, [id]);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const payload = claim && claim.questions.length > 0
        ? Object.fromEntries(Object.entries(answers).map(([k, v]) => [k, v]))
        : {};
      await api.post(`/claims/${id}/answers`, { answers: payload });
      navigate(`/app/claims/${id}`);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  if (error && !claim) return <ErrorText message={error} />;
  if (!claim) return <LoadingState label="Loading verification form…" />;
  const editable = claim.status === "investigating";

  return (
    <>
      <PageHeader
        title="Ownership verification"
        subtitle="Answer from your own knowledge of the item. Staff review every answer; automated checks never approve ownership."
      />
      <Card className="max-w-2xl">
        {!editable && (
          <p className="mb-4 rounded-md border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-800">
            Answers for this claim have already been submitted for review.
          </p>
        )}
        <form onSubmit={submit} className="space-y-5">
          {claim.questions.length === 0 && (
            <p className="text-sm leading-relaxed text-ink-muted">
              No finder-authored private questions were attached to this item. Submit below to route your claim statement directly to staff review.
            </p>
          )}
          {claim.questions.map((q, i) => (
            <div key={q.check_id}>
              <label className="label" htmlFor={`a-${q.check_id}`}>{i + 1}. {q.question}</label>
              <input id={`a-${q.check_id}`} className="input" required maxLength={300} disabled={!editable}
                     value={answers[q.check_id] ?? ""} onChange={(e) => setAnswers({ ...answers, [q.check_id]: e.target.value })} />
            </div>
          ))}
          {editable && (
            <button className="btn-primary" disabled={busy} type="submit">
              {busy ? "Submitting…" : claim.questions.length === 0 ? "Submit statement for staff review" : "Submit answers"}
            </button>
          )}
          <ErrorText message={error} />
        </form>
      </Card>
    </>
  );
}
