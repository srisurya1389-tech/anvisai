import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, errorMessage } from "../api";
import { Card, Empty, ErrorText, PageHeader } from "../components/ui";

interface Note { id: number; message: string; link: string | null; is_read: boolean; created_at: string }

export default function Notifications() {
  const [items, setItems] = useState<Note[]>([]);
  const [error, setError] = useState<string | null>(null);
  const load = () => api.get<Note[]>("/notifications").then((r) => setItems(r.data)).catch((e) => setError(errorMessage(e)));
  useEffect(() => { load(); }, []);

  const markRead = async (id: number) => {
    setError(null);
    try {
      await api.post(`/notifications/${id}/read`);
      load();
    } catch (e) {
      setError(errorMessage(e));
    }
  };

  return (
    <>
      <PageHeader title="Notifications" subtitle="Updates on your reports, claims, and recovery status." />
      <ErrorText message={error} />
      {items.length === 0 ? <Empty>No notifications.</Empty> : (
        <Card className="p-0 overflow-hidden">
          <ul className="divide-y divide-line">
            {items.map((n) => (
              <li key={n.id} className={`flex flex-wrap items-center justify-between gap-3 px-5 py-4 ${n.is_read ? "bg-subtle/30 opacity-70" : "bg-surface"}`}>
                <div className="min-w-0">
                  <p className="text-sm text-ink">{n.message}</p>
                  <p className="mt-0.5 text-xs text-ink-subtle">{new Date(n.created_at).toLocaleString()}</p>
                </div>
                <div className="flex gap-2">
                  {n.link && <Link className="btn-ghost py-1.5 text-xs" to={n.link}>Open</Link>}
                  {!n.is_read && <button className="btn-ghost py-1.5 text-xs" onClick={() => markRead(n.id)}>Mark read</button>}
                </div>
              </li>
            ))}
          </ul>
        </Card>
      )}
    </>
  );
}
