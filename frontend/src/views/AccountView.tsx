import { useEffect, useState, type FormEvent } from "react";
import { Navigate } from "react-router-dom";
import { Loading } from "../components/States";
import { useAuth } from "../state/AuthContext";

export function AccountView() {
  const { user, loading, updateProfile } = useAuth();
  const [displayName, setDisplayName] = useState("");
  const [favoriteDriver, setFavoriteDriver] = useState("");
  const [message, setMessage] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (user) {
      setDisplayName(user.display_name);
      setFavoriteDriver(user.favorite_driver ?? "");
    }
  }, [user]);

  if (loading) return <Loading label="Loading account…" />;
  if (!user) return <Navigate to="/login?returnTo=%2Faccount" replace />;

  async function submit(event: FormEvent) {
    event.preventDefault();
    setSaving(true);
    setMessage(null);
    try {
      await updateProfile(displayName, favoriteDriver || null);
      setMessage("Preferences saved.");
    } catch (reason) {
      setMessage(reason instanceof Error ? reason.message : "Could not save preferences.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="view account-view">
      <div className="page-lede">
        <div>
          <span className="kicker">Driver profile</span>
          <h1>Account & preferences</h1>
          <p>Personalize the race center and keep your strategist identity consistent.</p>
        </div>
      </div>
      <div className="account-layout">
        <form className="settings-card form-stack" onSubmit={submit}>
          <div className="settings-card__head">
            <span className="kicker">Profile</span>
            <h2>Your details</h2>
          </div>
          <label>
            <span>Display name</span>
            <input required minLength={2} maxLength={60} value={displayName} onChange={(event) => setDisplayName(event.target.value)} />
          </label>
          <label>
            <span>Email</span>
            <input value={user.email} disabled />
          </label>
          <label>
            <span>Favorite driver abbreviation</span>
            <input maxLength={12} value={favoriteDriver} onChange={(event) => setFavoriteDriver(event.target.value.toUpperCase())} placeholder="NOR" />
          </label>
          {message && <p className="form-message" aria-live="polite">{message}</p>}
          <button className="btn btn--primary" disabled={saving}>{saving ? "Saving…" : "Save preferences"}</button>
        </form>
        <aside className="account-summary">
          <span className="account-summary__avatar">{user.display_name.slice(0, 2).toUpperCase()}</span>
          <h2>{user.display_name}</h2>
          <span className={`role-pill role-pill--${user.role}`}>{user.role}</span>
          <dl>
            <div><dt>Member since</dt><dd>{new Date(user.created_at).toLocaleDateString()}</dd></div>
            <div><dt>Favorite driver</dt><dd>{user.favorite_driver ?? "Not set"}</dd></div>
            <div><dt>Session security</dt><dd>Opaque, revocable session</dd></div>
          </dl>
        </aside>
      </div>
    </div>
  );
}
