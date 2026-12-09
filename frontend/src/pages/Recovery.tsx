import { useEffect, useState, type FormEvent } from "react";
import { useParams } from "react-router-dom";
import { Check } from "lucide-react";
import { api, errorMessage } from "../api";
import { useAuth } from "../auth";
import { Card, ErrorText, LoadingState, PageHeader, StatusBadge } from "../components/ui";
import type { Claim } from "../types";

const STEPS = ["Claim opened", "Verification answered", "Staff approval", "Pickup code issued", "Recovered"];

export default function Recovery() {
  const { id } = useParams<{ id: string }>();
  const { user } = useAuth();
  const [claim, setClaim] = useState<Claim | null>(null);
  const [code, setCode] = useState("");
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = () => api.get<Claim>(`/claims/${id}`).then((r) => setClaim(r.data)).catch((e) => setError(errorMessage(e)));
  useEffect(() => { load(); }, [id]); // eslint-disable-line react-hooks/exhaustive-deps

  const confirm = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      const { data } = await api.post<Claim>("/recoveries/confirm", { claim_id: Number(id), code });
      setClaim(data);
      setMessage("Recovery confirmed. The claim and item reports are now closed.");
      setCode("");
    } catch (err) { setError(errorMessage(err)); }
  };

  if (error && !claim) return <ErrorText message={error} />;
  if (!claim) return <LoadingState label="Loading recovery status…" />;
  const reached = claim.status === "recovered" ? 5 : claim.status === "approved" ? 4 : claim.status === "awaiting_admin_review" || claim.status === "escalated" ? 3 : 2;
  const canConfirm = claim.status === "approved" && (user?.role === "admin" || user?.role === "finder");

  return (
    <>
      <PageHeader title="Recovery tracking" subtitle={claim.item_title} actions={<StatusBadge status={claim.status} />} />
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <h2 className="mb-4 text-sm font-semibold text-ink">Progress</h2>
          <ol className="space-y-3">
            {STEPS.map((s, i) => {
              const done = i < reached;
              return (
                <li key={s} className="flex items-center gap-3 text-sm">
                  <span className={`flex h-6 w-6 items-center justify-center rounded-full border text-xs font-medium ${done ? "border-emerald-600 bg-emerald-600 text-white" : "border-line bg-subtle text-ink-subtle"}`}>
                    {done ? <Check size={12} /> : i + 1}
                  </span>
                  <span className={done ? "font-medium text-ink" : "text-ink-subtle"}>{s}</span>
                </li>
              );
            })}
          </ol>
          {claim.status === "approved" && (
            <p className="mt-6 rounded-md border border-emerald-200 bg-emerald-50 p-3 text-xs leading-relaxed text-emerald-900">
              Your claim is approved. Visit the lost &amp; found desk with your ID to receive and verify the one-time recovery code.
            </p>
          )}
          {claim.status === "recovered" && (
            <p className="mt-6 text-sm font-medium text-emerald-700">Item return confirmed.</p>
          )}
        </Card>

        <Card>
          <h2 className="mb-4 text-sm font-semibold text-ink">{canConfirm ? "Confirm handover" : "Pickup code"}</h2>
          {canConfirm ? (
            <form onSubmit={confirm} className="space-y-3">
              <label className="label" htmlFor="code">One-time recovery code</label>
              <input id="code" className="input font-mono uppercase tracking-wider" required minLength={6} maxLength={20} value={code}
                     onChange={(e) => setCode(e.target.value)} placeholder="A1B2C3-D4E5F6" />
              <button className="btn-primary" type="submit">Confirm recovery</button>
              {message && <p className="text-sm text-emerald-700">{message}</p>}
              <ErrorText message={error} />
            </form>
          ) : (
            <p className="text-sm text-ink-muted">
              {claim.recovery_code_issued ? "A recovery code has been issued by staff. Present it at pickup." : "No code has been issued yet."}
            </p>
          )}
        </Card>
      </div>
    </>
  );
}
