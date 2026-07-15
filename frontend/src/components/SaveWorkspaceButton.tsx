import { useRef, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { api } from "../api/client";
import { useAuth } from "../state/AuthContext";
import { useSession } from "../state/SessionContext";

export function SaveWorkspaceButton({ compact = false }: { compact?: boolean }) {
  const { user } = useAuth();
  const { year, event, code, isComplete } = useSession();
  const location = useLocation();
  const dialog = useRef<HTMLDialogElement>(null);
  const [name, setName] = useState("");
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  if (!isComplete) return null;

  function open() {
    setName(`${event} · ${code}`);
    setMessage(null);
    dialog.current?.showModal();
  }

  async function save() {
    if (!name.trim()) return;
    setSaving(true);
    setMessage(null);
    try {
      await api.saveWorkspace({
        name: name.trim(),
        route: location.pathname,
        year,
        event,
        session_code: code,
        state: {
          search: location.search,
          saved_from: "session-picker",
        },
      });
      setMessage("Saved to your race library.");
      window.setTimeout(() => dialog.current?.close(), 650);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Could not save this workspace.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <>
      <button
        type="button"
        className={compact ? "icon-action" : "btn btn--ghost"}
        onClick={open}
        aria-label="Save this race workspace"
      >
        {compact ? "＋" : "Save workspace"}
      </button>
      <dialog className="modal" ref={dialog} onClick={(event) => {
        if (event.target === dialog.current) dialog.current.close();
      }}>
        <div className="modal__head">
          <div>
            <span className="kicker">Race library</span>
            <h2>Save this workspace</h2>
          </div>
          <button className="icon-action" type="button" onClick={() => dialog.current?.close()} aria-label="Close">
            ×
          </button>
        </div>
        {!user ? (
          <div className="modal__body">
            <p>Sign in to keep race setups, analyses, and decision calls across devices.</p>
            <Link className="btn btn--primary" to={`/login?returnTo=${encodeURIComponent(location.pathname + location.search)}`}>
              Sign in to save
            </Link>
          </div>
        ) : (
          <div className="modal__body form-stack">
            <label>
              <span>Workspace name</span>
              <input value={name} onChange={(event) => setName(event.target.value)} maxLength={80} autoFocus />
            </label>
            <div className="save-summary">
              <span>{year}</span>
              <strong>{event}</strong>
              <span>{code}</span>
            </div>
            {message && <p className="form-message" aria-live="polite">{message}</p>}
            <button className="btn btn--primary" type="button" disabled={saving || !name.trim()} onClick={() => void save()}>
              {saving ? "Saving…" : "Save workspace"}
            </button>
          </div>
        )}
      </dialog>
    </>
  );
}
