import { useEffect, useState } from "react";
import { api, errorMessage } from "../api";
import { Card, ErrorText, PageHeader } from "../components/ui";

export default function Settings() {
  const [health, setHealth] = useState<Record<string, unknown> | null>(null);
  const [modelStatus, setModelStatus] = useState<Record<string, unknown> | null>(null);
  const [compactRows, setCompactRows] = useState(() => localStorage.getItem("anvis_compact") === "true");
  const [showExplanations, setShowExplanations] = useState(() => localStorage.getItem("anvis_explanations") !== "false");
  const [savedMsg, setSavedMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([api.get("/health"), api.get("/system/model-status")])
      .then(([h, m]) => { setHealth(h.data); setModelStatus(m.data); })
      .catch((e) => setError(errorMessage(e)));
  }, []);

  const savePrefs = () => {
    localStorage.setItem("anvis_compact", String(compactRows));
    localStorage.setItem("anvis_explanations", String(showExplanations));
    setSavedMsg("Workspace preferences saved.");
  };

  return (
    <>
      <PageHeader title="Application settings" subtitle="Workspace preferences, infrastructure health, and active model pipeline status." />
      {savedMsg && <p className="mb-4 rounded-md border border-emerald-200 bg-emerald-50 px-4 py-2 text-sm text-emerald-800">{savedMsg}</p>}
      <ErrorText message={error} />

      <div className="grid gap-6 lg:grid-cols-2">
        <Card className="space-y-4">
          <h2 className="text-sm font-semibold text-ink">Workspace preferences</h2>
          <label className="flex items-center justify-between gap-3 rounded-md border border-line bg-subtle/40 px-3 py-2.5 text-sm">
            <span>Compact list density</span>
            <input type="checkbox" checked={compactRows} onChange={(e) => setCompactRows(e.target.checked)} />
          </label>
          <label className="flex items-center justify-between gap-3 rounded-md border border-line bg-subtle/40 px-3 py-2.5 text-sm">
            <span>Show match explanation breakdown by default</span>
            <input type="checkbox" checked={showExplanations} onChange={(e) => setShowExplanations(e.target.checked)} />
          </label>
          <button type="button" className="btn-primary" onClick={savePrefs}>Save preferences</button>
        </Card>

        <Card className="space-y-3">
          <h2 className="text-sm font-semibold text-ink">Infrastructure &amp; database health</h2>
          <pre className="overflow-x-auto rounded-md border border-line bg-subtle/60 p-3 font-mono text-xs text-ink-muted">
            {health ? JSON.stringify(health, null, 2) : "Loading…"}
          </pre>
        </Card>

        <Card className="lg:col-span-2 space-y-3">
          <h2 className="text-sm font-semibold text-ink">Model &amp; agent configuration</h2>
          <pre className="overflow-x-auto rounded-md border border-line bg-subtle/60 p-3 font-mono text-xs text-ink-muted">
            {modelStatus ? JSON.stringify(modelStatus, null, 2) : "Loading…"}
          </pre>
        </Card>
      </div>
    </>
  );
}
