import { useEffect, useState } from "react";
import { api, errorMessage } from "../api";
import { Card, Empty, ErrorText, PageHeader } from "../components/ui";

interface Ev { id: number; agent: string; action: string; detail: Record<string, unknown>; claim_id: number | null; match_id: number | null; created_at: string }

export default function AgentTimeline() {
  const [events, setEvents] = useState<Ev[]>([]);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => { api.get<Ev[]>("/admin/agent-events", { params: { limit: 200 } }).then((r) => setEvents(r.data)).catch((e) => setError(errorMessage(e))); }, []);
  return (
    <>
      <PageHeader title="Agent activity log" subtitle="LangGraph execution traces, newest first. Staff-only. Agents advise; administrators decide." />
      <ErrorText message={error} />
      {events.length === 0 ? <Empty>No agent activity yet. Run matching or open a claim to see entries.</Empty> : (
        <Card>
          <ol className="space-y-4">
            {events.map((e) => (
              <li key={e.id} className="border-l-2 border-line-strong pl-4">
                <p className="text-xs text-ink-subtle">
                  {new Date(e.created_at).toLocaleString()} · <span className="font-mono font-medium text-ink">{e.agent}</span>
                  {e.claim_id ? ` · claim #${e.claim_id}` : ""}{e.match_id ? ` · match #${e.match_id}` : ""}
                </p>
                <p className="mt-0.5 text-sm font-medium text-ink">{e.action}</p>
                <pre className="mt-1.5 overflow-x-auto rounded-md border border-line bg-subtle/50 p-2.5 font-mono text-xs text-ink-muted">
                  {JSON.stringify(e.detail, null, 2)}
                </pre>
              </li>
            ))}
          </ol>
        </Card>
      )}
    </>
  );
}
