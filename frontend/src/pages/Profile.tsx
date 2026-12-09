import { useEffect, useState, type FormEvent } from "react";
import { api, errorMessage } from "../api";
import { useAuth } from "../auth";
import { Card, ErrorText, LoadingState, MetricTile, PageHeader } from "../components/ui";
import type { UserProfile } from "../types";

export default function Profile() {
  const { refresh } = useAuth();
  const [profile, setProfile] = useState<UserProfile | null>(null);
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = () => {
    api.get<UserProfile>("/profile").then((r) => {
      setProfile(r.data);
      setFullName(r.data.full_name);
      setEmail(r.data.email);
    }).catch((e) => setError(errorMessage(e)));
  };

  useEffect(() => { load(); }, []);

  const saveProfile = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setNotice(null);
    try {
      const { data } = await api.patch<UserProfile>("/profile", { full_name: fullName, email });
      setProfile(data);
      await refresh();
      setNotice("Profile details updated.");
    } catch (err) { setError(errorMessage(err)); }
  };

  const changePassword = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setNotice(null);
    try {
      await api.post("/profile/password", { current_password: currentPassword, new_password: newPassword });
      setCurrentPassword("");
      setNewPassword("");
      setNotice("Password updated successfully.");
    } catch (err) { setError(errorMessage(err)); }
  };

  if (error && !profile) return <ErrorText message={error} />;
  if (!profile) return <LoadingState label="Loading profile…" />;

  return (
    <>
      <PageHeader title="User profile" subtitle={`Role: ${profile.role} · Member since ${new Date(profile.created_at).toLocaleDateString()}`} />
      {notice && <p className="mb-4 rounded-md border border-emerald-200 bg-emerald-50 px-4 py-2 text-sm text-emerald-800">{notice}</p>}
      <ErrorText message={error} />

      <div className="mb-6 grid gap-4 sm:grid-cols-3">
        <MetricTile label="Reports submitted" value={profile.report_count} />
        <MetricTile label="Claims submitted" value={profile.claim_count} />
        <MetricTile label="Unread notifications" value={profile.unread_notifications} />
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <h2 className="mb-4 text-sm font-semibold text-ink">Account details</h2>
          <form onSubmit={saveProfile} className="space-y-4">
            <div>
              <label className="label" htmlFor="prof-name">Full name</label>
              <input id="prof-name" className="input" required minLength={2} value={fullName} onChange={(e) => setFullName(e.target.value)} />
            </div>
            <div>
              <label className="label" htmlFor="prof-email">Email address</label>
              <input id="prof-email" type="email" className="input" required value={email} onChange={(e) => setEmail(e.target.value)} />
            </div>
            <button className="btn-primary" type="submit">Save profile</button>
          </form>
        </Card>

        <Card>
          <h2 className="mb-4 text-sm font-semibold text-ink">Change password</h2>
          <form onSubmit={changePassword} className="space-y-4">
            <div>
              <label className="label" htmlFor="cur-pw">Current password</label>
              <input id="cur-pw" type="password" className="input" required value={currentPassword} onChange={(e) => setCurrentPassword(e.target.value)} />
            </div>
            <div>
              <label className="label" htmlFor="new-pw">New password (min. 10 characters)</label>
              <input id="new-pw" type="password" className="input" required minLength={10} value={newPassword} onChange={(e) => setNewPassword(e.target.value)} />
            </div>
            <button className="btn-ghost" type="submit">Update password</button>
          </form>
        </Card>
      </div>
    </>
  );
}
