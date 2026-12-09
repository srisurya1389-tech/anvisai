import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, errorMessage } from "../api";
import { useAuth } from "../auth";
import { Card, Empty, ErrorText, PageHeader, StatusBadge } from "../components/ui";
import type { Claim } from "../types";

export default function Claims() {
  const { user } = useAuth();
  const [claims, setClaims] = useState<Claim[]>([]);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    api.get<Claim[]>("/claims").then((r) => setClaims(r.data)).catch((e) => setError(errorMessage(e)));
  }, []);
  const isFinder = user?.role === "finder";
  return (
    <>
      <PageHeader
        title={isFinder ? "Claims on my items" : "My claims"}
        subtitle={isFinder ? "Claims submitted against items you found. Staff verify ownership before handover." : "Track verification, staff review, and item pickup."}
      />
      <ErrorText message={error} />
      {claims.length === 0 ? <Empty>{isFinder ? "No claims on your found items yet." : "You have no claims."}</Empty> : (
        <Card className="p-0 overflow-hidden">
          <ul className="divide-y divide-line">
            {claims.map((c) => (
              <li key={c.id} className="flex flex-wrap items-center justify-between gap-4 px-5 py-4 hover:bg-subtle/40 transition-colors">
                <div className="min-w-0">
                  <Link to={`/app/claims/${c.id}`} className="text-sm font-semibold text-ink hover:text-accent">
                    {c.item_title}
                  </Link>
                  <p className="mt-0.5 text-xs text-ink-subtle">Claim #{c.id} · Opened {new Date(c.created_at).toLocaleString()}</p>
                </div>
                <div className="flex items-center gap-3">
                  <StatusBadge status={c.status} />
                  <Link className="btn-ghost py-1.5 text-xs" to={`/app/claims/${c.id}`}>Open</Link>
                </div>
              </li>
            ))}
          </ul>
        </Card>
      )}
    </>
  );
}
