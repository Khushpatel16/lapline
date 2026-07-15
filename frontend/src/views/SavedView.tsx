import { useEffect, useState } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import { api } from "../api/client";
import type { SavedWorkspace } from "../api/types";
import { EmptyState, Loading } from "../components/States";
import { useAuth } from "../state/AuthContext";

export function SavedView() {
  const { user, loading: authLoading } = useAuth();
  const [items, setItems] = useState<SavedWorkspace[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const navigate = useNavigate();

  useEffect(() => {
    if (!user) {
      setLoading(false);
      return;
    }
    const controller = new AbortController();
    setLoading(true);
    api.workspaces(controller.signal)
      .then(setItems)
      .catch((reason) => setError(reason instanceof Error ? reason.message : "Could not load workspaces."))
      .finally(() => setLoading(false));
    return () => controller.abort();
  }, [user]);

  if (authLoading) return <Loading label="Opening your race library…" />;
  if (!user) return <Navigate to="/login?returnTo=%2Fsaved" replace />;

  async function remove(id: number) {
    const previous = items;
    setItems((current) => current.filter((item) => item.id !== id));
    try {
      await api.deleteWorkspace(id);
    } catch {
      setItems(previous);
    }
  }

  function open(item: SavedWorkspace) {
    const search = typeof item.state.search === "string"
      ? item.state.search
      : new URLSearchParams({
          ...(item.year ? { year: String(item.year) } : {}),
          ...(item.event ? { event: item.event } : {}),
          ...(item.session_code ? { session: item.session_code } : {}),
        }).toString();
    navigate(`${item.route}${search ? (search.startsWith("?") ? search : `?${search}`) : ""}`);
  }

  return (
    <div className="view saved-view">
      <div className="page-lede">
        <div>
          <span className="kicker">Personal race library</span>
          <h1>Saved workspaces</h1>
          <p>Resume the exact race, session, and analysis context you saved.</p>
        </div>
        <Link className="btn btn--primary" to="/live">Open race center</Link>
      </div>
      {loading ? (
        <Loading label="Loading saved workspaces…" />
      ) : error ? (
        <div className="state state--error"><strong>Could not load your library</strong><p>{error}</p></div>
      ) : items.length === 0 ? (
        <EmptyState title="Your garage is empty">
          Open any historical analysis or race center and choose “Save workspace.”
        </EmptyState>
      ) : (
        <div className="workspace-grid">
          {items.map((item) => (
            <article className="workspace-card" key={item.id}>
              <button className="workspace-card__open" onClick={() => open(item)}>
                <span className="workspace-card__route">{routeLabel(item.route)}</span>
                <h2>{item.name}</h2>
                <div className="workspace-card__meta">
                  <span>{item.year ?? "—"}</span>
                  <span>{item.event ?? "Custom workspace"}</span>
                  <span>{item.session_code ?? "—"}</span>
                </div>
                <span className="workspace-card__time">
                  Updated {new Date(item.updated_at).toLocaleDateString()}
                </span>
              </button>
              <button className="workspace-card__delete" onClick={() => void remove(item.id)} aria-label={`Delete ${item.name}`}>
                Delete
              </button>
            </article>
          ))}
        </div>
      )}
    </div>
  );
}

function routeLabel(route: string): string {
  const labels: Record<string, string> = {
    "/live": "Race center",
    "/compare": "Telemetry",
    "/sectors": "Sector analysis",
    "/results": "Classification",
    "/strategy": "Tyre strategy",
    "/simulator": "Strategy lab",
  };
  return labels[route] ?? "Workspace";
}
