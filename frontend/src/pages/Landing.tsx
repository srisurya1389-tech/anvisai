import { ArrowRight, CheckCircle2, Eye, Fingerprint, ShieldCheck, Undo2 } from "lucide-react";
import { Link } from "react-router-dom";

const steps = [
  { icon: Eye, title: "1. Report", text: "Describe the lost or found item, attach photographs, and record location and approximate time." },
  { icon: Fingerprint, title: "2. Match", text: "Multimodal ranking compares visual features, semantic descriptions, attributes, and location-time context." },
  { icon: ShieldCheck, title: "3. Verify", text: "Claimants answer private finder-authored questions. Sensitive evidence is never exposed." },
  { icon: Undo2, title: "4. Return", text: "Staff review every claim, issue a one-time recovery code, and confirm safe handover." },
];

export default function Landing() {
  return (
    <div className="min-h-screen bg-canvas text-ink">
      <header className="border-b border-line bg-surface">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-4">
          <Link to="/" className="flex items-center gap-2.5">
            <span className="flex h-7 w-7 items-center justify-center rounded-md bg-ink text-xs font-semibold text-white">A</span>
            <span className="text-sm font-semibold tracking-tight">ANVIS</span>
          </Link>
          <nav className="flex items-center gap-2">
            <Link to="/login" className="btn-ghost">Sign in</Link>
            <Link to="/register" className="btn-primary">Create account</Link>
          </nav>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-6 pb-24 pt-16 sm:pt-24">
        <div className="max-w-3xl">
          <p className="text-xs font-medium uppercase tracking-wider text-ink-subtle">
            Campus &amp; Public Property Recovery
          </p>
          <h1 className="mt-3 text-4xl font-semibold leading-[1.12] tracking-tight text-ink sm:text-5xl">
            Find it. Investigate it. Verify it. Return it.
          </h1>
          <p className="mt-5 text-base leading-relaxed text-ink-muted sm:text-lg">
            ANVIS helps campuses and public venues reunite people with lost belongings. Multimodal ranking surfaces
            candidate matches with transparent explanations, while trained staff verify ownership before handover.
          </p>
          <div className="mt-8 flex flex-wrap items-center gap-3">
            <Link to="/register" className="btn-primary px-5 py-2.5">
              Get started <ArrowRight size={15} />
            </Link>
            <Link to="/login" className="btn-ghost px-5 py-2.5">
              Sign in to existing account
            </Link>
          </div>
          <div className="mt-8 flex flex-wrap gap-x-6 gap-y-2 text-xs text-ink-muted">
            <span className="flex items-center gap-1.5"><CheckCircle2 size={14} className="text-emerald-700" /> Private verification questions</span>
            <span className="flex items-center gap-1.5"><CheckCircle2 size={14} className="text-emerald-700" /> Explainable candidate ranking</span>
            <span className="flex items-center gap-1.5"><CheckCircle2 size={14} className="text-emerald-700" /> Staff-only approval &amp; audit trail</span>
          </div>
        </div>

        <section aria-label="Workflow" className="mt-20 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {steps.map((s) => (
            <div key={s.title} className="card flex flex-col justify-between p-5">
              <div>
                <div className="flex h-8 w-8 items-center justify-center rounded-md border border-line bg-subtle text-ink">
                  <s.icon size={16} />
                </div>
                <h2 className="mt-4 text-sm font-semibold text-ink">{s.title}</h2>
                <p className="mt-1.5 text-sm leading-relaxed text-ink-muted">{s.text}</p>
              </div>
            </div>
          ))}
        </section>

        <footer className="mt-16 border-t border-line pt-6 text-xs text-ink-subtle">
          Similarity scores are triage signals only. No automated model approves ownership. Demo data is labelled [DEMO].
        </footer>
      </main>
    </div>
  );
}
