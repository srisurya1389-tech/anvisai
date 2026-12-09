import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { MapPin, Search } from "lucide-react";
import { api, errorMessage } from "../api";
import { Card, Empty, ErrorText, PageHeader, StatusBadge } from "../components/ui";
import type { Report } from "../types";
import { AuthImage } from "../components/AuthImage";

export default function Browse() {
  const [items, setItems] = useState<Report[]>([]);
  const [q, setQ] = useState("");
  const [category, setCategory] = useState("");
  const [location, setLocation] = useState("");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    const timer = window.setTimeout(() => {
      api.get<Report[]>("/reports", {
        params: { q: q || undefined, category: category || undefined, location: location || undefined },
        signal: controller.signal,
      })
        .then((r) => {
          setError(null);
          setItems(r.data);
        })
        .catch((e) => {
          if (e?.name !== "CanceledError" && e?.code !== "ERR_CANCELED") {
            setError(errorMessage(e));
          }
        });
    }, q || location ? 200 : 0);
    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [q, category, location]);

  return (
    <>
      <PageHeader title="Browse found items" subtitle="Public listing of staff-approved found items. Lost reports remain private." />
      <div className="mb-6 grid gap-3 sm:grid-cols-[1fr_200px_200px]">
        <label className="relative">
          <span className="sr-only">Search found items</span>
          <Search className="absolute left-3 top-2.5 text-ink-subtle" size={15} />
          <input className="input pl-9" placeholder="Search by colour, brand or words" value={q} onChange={(e) => setQ(e.target.value)} />
        </label>
        <label className="relative">
          <span className="sr-only">Filter by location</span>
          <MapPin className="absolute left-3 top-2.5 text-ink-subtle" size={15} />
          <input className="input pl-9" placeholder="Filter location" value={location} onChange={(e) => setLocation(e.target.value)} />
        </label>
        <select className="input" aria-label="Category" value={category} onChange={(e) => setCategory(e.target.value)}>
          <option value="">All categories</option>
          {["electronics", "bags", "clothing", "wallets_cards", "id_documents", "keys", "jewellery_watch", "eyewear", "water_bottle", "books_stationery", "other"]
            .map((c) => <option key={c} value={c}>{c.replace(/_/g, " ")}</option>)}
        </select>
      </div>
      <ErrorText message={error} />
      {items.length === 0 ? <Empty>No matching found items.</Empty> : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 animate-enter">
          {items.map((it) => (
            <Card key={it.id} className="group card-interactive flex flex-col justify-between p-0 overflow-hidden">
              <div>
                <div className="aspect-[16/10] w-full overflow-hidden border-b border-line bg-subtle">
                  {it.media_urls[0] ? (
                    <AuthImage url={it.media_urls[0]} alt={`Photo of ${it.title}`} className="h-full w-full object-cover transition-transform duration-300 group-hover:scale-[1.03]" />
                  ) : (
                    <div className="flex h-full items-center justify-center text-xs text-ink-subtle">No photograph</div>
                  )}
                </div>
                <div className="p-4">
                  <div className="flex items-start justify-between gap-2">
                    <h2 className="text-sm font-semibold text-ink">
                      <Link to={`/app/reports/${it.id}`} className="hover:text-accent">{it.title}</Link>
                    </h2>
                    <StatusBadge status={it.status} />
                  </div>
                  <p className="mt-1 text-xs capitalize text-ink-subtle">
                    {it.category.replace(/_/g, " ")}{it.color ? ` · ${it.color}` : ""}{it.brand ? ` · ${it.brand}` : ""}
                  </p>
                  <p className="mt-2 line-clamp-2 text-sm text-ink-muted">{it.description}</p>
                </div>
              </div>
              <div className="flex items-center justify-between border-t border-line bg-subtle/40 px-4 py-2.5 text-xs text-ink-muted">
                <span className="truncate">{it.location}</span>
                <Link to={`/app/reports/${it.id}`} className="shrink-0 font-medium text-accent hover:underline">
                  Details
                </Link>
              </div>
            </Card>
          ))}
        </div>
      )}
    </>
  );
}
