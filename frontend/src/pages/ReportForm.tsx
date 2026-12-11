import { useState, type FormEvent } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { api, errorMessage } from "../api";
import { Card, ErrorText, PageHeader } from "../components/ui";

const CATEGORIES: [string, string][] = [
  ["electronics", "Electronics"], ["bags", "Bags"], ["clothing", "Clothing"],
  ["wallets_cards", "Wallets & cards"], ["id_documents", "ID documents"], ["keys", "Keys"],
  ["jewellery_watch", "Jewellery & watches"], ["eyewear", "Eyewear"], ["water_bottle", "Water bottles"],
  ["books_stationery", "Books & stationery"], ["other", "Other"],
];

interface QA { question: string; answer: string }

export default function ReportForm() {
  const { kind } = useParams<{ kind: "lost" | "found" }>();
  const isFound = kind === "found";
  const navigate = useNavigate();
  const [form, setForm] = useState({
    title: "", description: "", category: "wallets_cards", color: "", brand: "", distinctive_marks: "",
    location_name: "", zone: "", occurred_at: "",
  });
  const [evidence, setEvidence] = useState<QA[]>([]);
  const [files, setFiles] = useState<FileList | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const set = (k: keyof typeof form) => (e: { target: { value: string } }) => setForm({ ...form, [k]: e.target.value });

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    if (!form.title.trim() || form.title.trim().length < 3) {
      setError("Please enter an item title (at least 3 characters).");
      return;
    }
    if (!form.description.trim() || form.description.trim().length < 10) {
      setError("Please enter a description (at least 10 characters).");
      return;
    }
    if (!form.location_name.trim() || form.location_name.trim().length < 2) {
      setError("Please enter a location.");
      return;
    }
    if (!form.occurred_at) {
      setError(isFound ? "Please enter when the item was found." : "Please enter the approximate time lost.");
      return;
    }
    const parsedDate = new Date(form.occurred_at);
    if (Number.isNaN(parsedDate.getTime())) {
      setError("Please enter a valid date and time.");
      return;
    }
    const selectedFiles = Array.from(files ?? []);
    if (selectedFiles.length > 4) {
      setError("You can attach at most 4 photographs per report.");
      return;
    }
    const oversized = selectedFiles.find((f) => f.size > 5 * 1024 * 1024);
    if (oversized) {
      setError(`"${oversized.name}" exceeds the 5 MB per-photo limit.`);
      return;
    }

    setBusy(true);
    const data = new FormData();
    Object.entries(form).forEach(([k, v]) => data.append(k, v));
    data.append("report_type", isFound ? "found" : "lost");
    data.append("occurred_at", parsedDate.toISOString());
    data.append("private_evidence", JSON.stringify(isFound ? evidence.filter((q) => q.question && q.answer) : []));
    selectedFiles.forEach((f) => data.append("files", f));
    try {
      const { data: created } = await api.post<{ id: number }>("/reports", data);
      navigate(isFound ? `/app/reports/${created.id}` : `/app/reports?created=${created.id}`);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <PageHeader
        title={isFound ? "Report a found item" : "Report a lost item"}
        subtitle="Reports are reviewed by staff before becoming visible. Keep private ownership proof out of public descriptions."
      />
      <Card className="max-w-3xl">
        <form onSubmit={submit} className="grid gap-4 md:grid-cols-2" noValidate>
          <div className="md:col-span-2">
            <label className="label" htmlFor="title">Item title</label>
            <input id="title" className="input" required minLength={3} value={form.title} onChange={set("title")} placeholder="e.g. Black leather wallet" />
          </div>
          <div className="md:col-span-2">
            <label className="label" htmlFor="desc">Description</label>
            <textarea id="desc" className="input min-h-24" required minLength={10} value={form.description} onChange={set("description")} placeholder="Visible material, size, style, or non-sensitive marks." />
          </div>
          <div>
            <label className="label" htmlFor="cat">Category</label>
            <select id="cat" className="input" value={form.category} onChange={set("category")}>
              {CATEGORIES.map(([v, t]) => <option key={v} value={v}>{t}</option>)}
            </select>
          </div>
          <div>
            <label className="label" htmlFor="color">Main colour</label>
            <input id="color" className="input" value={form.color} onChange={set("color")} placeholder="black" />
          </div>
          <div>
            <label className="label" htmlFor="brand">Brand (optional)</label>
            <input id="brand" className="input" value={form.brand} onChange={set("brand")} />
          </div>
          <div>
            <label className="label" htmlFor="when">{isFound ? "When found" : "Approximate time lost"}</label>
            <input id="when" type="datetime-local" className="input" required value={form.occurred_at} onChange={set("occurred_at")} />
          </div>
          <div>
            <label className="label" htmlFor="loc">Location</label>
            <input id="loc" className="input" required minLength={2} value={form.location_name} onChange={set("location_name")} placeholder="Central Library" />
          </div>
          <div>
            <label className="label" htmlFor="zone">Zone (optional)</label>
            <input id="zone" className="input" value={form.zone} onChange={set("zone")} placeholder="north" />
          </div>
          <div className="md:col-span-2">
            <label className="label" htmlFor="marks">Distinctive marks (public)</label>
            <input id="marks" className="input" value={form.distinctive_marks} onChange={set("distinctive_marks")} placeholder="scratch on corner" />
          </div>
          <div className="md:col-span-2">
            <label className="label" htmlFor="photos">Photos (JPEG, PNG or WEBP, up to 4, 5 MB each)</label>
            <input
              id="photos"
              type="file"
              accept="image/jpeg,image/png,image/webp"
              multiple
              onChange={(e) => setFiles(e.target.files)}
              className="block w-full rounded-md border border-dashed border-line-strong bg-subtle/40 p-3 text-sm text-ink-muted file:mr-3 file:rounded-md file:border file:border-line file:bg-surface file:px-3 file:py-1.5 file:text-xs file:font-medium file:text-ink"
            />
          </div>
          {isFound && (
            <fieldset className="md:col-span-2 space-y-3 rounded-md border border-line bg-subtle/40 p-4">
              <legend className="px-1 text-xs font-semibold uppercase tracking-wider text-ink-muted">
                Private verification questions (finder only)
              </legend>
              <p className="text-xs leading-relaxed text-ink-muted">
                Ask something only the true owner could answer, such as what is inside a pocket. Never reveal the answer in
                the question. Answers are stored as salted digests and are never shown to claimants.
              </p>
              {evidence.map((qa, i) => (
                <div key={i} className="grid gap-2 md:grid-cols-2">
                  <input aria-label={`Question ${i + 1}`} className="input" placeholder="Question" value={qa.question}
                         onChange={(e) => setEvidence(evidence.map((x, j) => (j === i ? { ...x, question: e.target.value } : x)))} />
                  <input aria-label={`Private answer ${i + 1}`} className="input" placeholder="Private answer" value={qa.answer}
                         onChange={(e) => setEvidence(evidence.map((x, j) => (j === i ? { ...x, answer: e.target.value } : x)))} />
                </div>
              ))}
              <button type="button" className="btn-ghost" disabled={evidence.length >= 5}
                      onClick={() => setEvidence([...evidence, { question: "", answer: "" }])}>
                Add question ({evidence.length}/5)
              </button>
            </fieldset>
          )}
          <div className="md:col-span-2 flex flex-wrap items-center gap-3 pt-2">
            <button className="btn-primary" disabled={busy} type="submit">{busy ? "Submitting…" : "Submit report"}</button>
            <ErrorText message={error} />
          </div>
        </form>
      </Card>
    </>
  );
}
