import { useEffect, useState, type FormEvent } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { api, errorMessage } from "../api";
import { useAuth } from "../auth";
import { ErrorText } from "../components/ui";

function AuthShell({ title, subtitle, children, footer }: { title: string; subtitle: string; children: React.ReactNode; footer: React.ReactNode }) {
  const [ephemeralDb, setEphemeralDb] = useState(false);
  useEffect(() => {
    let active = true;
    api.get<{ ephemeral_db?: boolean }>("/health")
      .then((r) => {
        if (active) setEphemeralDb(Boolean(r.data.ephemeral_db));
      })
      .catch(() => {
        if (active) setEphemeralDb(false);
      });
    return () => { active = false; };
  }, []);

  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-canvas px-4 py-12">
      <main className="w-full max-w-sm">
        <Link to="/" className="mb-8 flex items-center justify-center gap-2">
          <span className="flex h-7 w-7 items-center justify-center rounded-md bg-ink text-xs font-semibold text-white">A</span>
          <span className="text-base font-semibold tracking-tight text-ink">ANVIS</span>
        </Link>
        {ephemeralDb && (
          <div role="status" className="mb-4 rounded-md border border-amber-200 bg-amber-50 px-3.5 py-2.5 text-xs leading-relaxed text-amber-950">
            <strong>Temporary serverless DB:</strong> PostgreSQL (<code>DATABASE_URL</code> / <code>POSTGRES_URL</code>) is not configured yet, so accounts reset when serverless instances restart.
          </div>
        )}
        <div className="card p-6 sm:p-7">
          <h1 className="text-lg font-semibold tracking-tight text-ink">{title}</h1>
          <p className="mt-1 mb-6 text-xs text-ink-muted">{subtitle}</p>
          {children}
        </div>
        <footer className="mt-5 text-center text-xs text-ink-muted">{footer}</footer>
      </main>
    </div>
  );
}

export function Login() {
  const { login, sessionNotice, clearSessionNotice } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const rawFrom = (location.state as { from?: string } | null)?.from;
  const from =
    rawFrom && rawFrom.startsWith("/") && !rawFrom.startsWith("//") && !rawFrom.includes("\\")
      ? rawFrom
      : "/app";

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    clearSessionNotice();
    try {
      const { data } = await api.post<{ access_token: string }>("/auth/login", { email, password });
      await login(data.access_token);
      navigate(from, { replace: true });
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <AuthShell
      title="Sign in"
      subtitle="Access your reports, candidate matches, and claims."
      footer={<>Need an account? <Link className="font-medium text-accent hover:underline" to="/register">Create one</Link></>}
    >
      {sessionNotice && (
        <p role="status" className="mb-4 rounded-md border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-900">
          {sessionNotice}
        </p>
      )}
      <form onSubmit={submit} className="space-y-4" noValidate>
        <div>
          <label className="label" htmlFor="email">Email</label>
          <input id="email" className="input" type="email" autoComplete="username" value={email}
                 onChange={(e) => setEmail(e.target.value)} required placeholder="you@example.edu" />
        </div>
        <div>
          <label className="label" htmlFor="password">Password</label>
          <input id="password" className="input" type="password" autoComplete="current-password" value={password}
                 onChange={(e) => setPassword(e.target.value)} required />
        </div>
        <ErrorText message={error} />
        <button className="btn-primary w-full" disabled={busy} type="submit">
          {busy ? "Signing in…" : "Sign in"}
        </button>
      </form>
    </AuthShell>
  );
}

export function Register() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState({ full_name: "", email: "", password: "", role: "owner" });
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const { data } = await api.post<{ access_token: string }>("/auth/register", form);
      await login(data.access_token);
      navigate("/app", { replace: true });
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <AuthShell
      title="Create account"
      subtitle="Choose whether you are reporting a lost item or turning in a found item."
      footer={<>Already registered? <Link className="font-medium text-accent hover:underline" to="/login">Sign in</Link></>}
    >
      <form onSubmit={submit} className="space-y-4" noValidate>
        <div>
          <label className="label" htmlFor="name">Full name</label>
          <input id="name" className="input" value={form.full_name} required minLength={2}
                 onChange={(e) => setForm({ ...form, full_name: e.target.value })} placeholder="Alex Rivera" />
        </div>
        <div>
          <label className="label" htmlFor="reg-email">Email</label>
          <input id="reg-email" className="input" type="email" value={form.email} required
                 onChange={(e) => setForm({ ...form, email: e.target.value })} placeholder="you@example.edu" />
        </div>
        <div>
          <label className="label" htmlFor="reg-password">Password (min. 10 chars, letters + number or symbol)</label>
          <input id="reg-password" className="input" type="password" autoComplete="new-password" value={form.password}
                 required minLength={10} onChange={(e) => setForm({ ...form, password: e.target.value })} />
        </div>
        <fieldset>
          <legend className="label">Account role</legend>
          <div className="grid grid-cols-2 gap-2 text-sm">
            {[
              { v: "owner", t: "Item owner", d: "I lost something" },
              { v: "finder", t: "Finder", d: "I found something" },
            ].map((o) => (
              <label
                key={o.v}
                className={`cursor-pointer rounded-md border p-2.5 transition-colors ${
                  form.role === o.v ? "border-ink bg-subtle" : "border-line bg-surface hover:bg-subtle/50"
                }`}
              >
                <input type="radio" name="role" value={o.v} className="sr-only" checked={form.role === o.v}
                       onChange={() => setForm({ ...form, role: o.v })} />
                <span className="block text-xs font-semibold text-ink">{o.t}</span>
                <span className="block text-[11px] text-ink-muted">{o.d}</span>
              </label>
            ))}
          </div>
        </fieldset>
        <ErrorText message={error} />
        <button className="btn-primary w-full" disabled={busy} type="submit">
          {busy ? "Creating account…" : "Create account"}
        </button>
      </form>
    </AuthShell>
  );
}
