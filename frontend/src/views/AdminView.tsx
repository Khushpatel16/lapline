import { useCallback, useEffect, useState } from "react";
import { Navigate } from "react-router-dom";
import { api } from "../api/client";
import type { AdminOverview, AdminUser } from "../api/types";
import { Loading } from "../components/States";
import { useAuth } from "../state/AuthContext";

export function AdminView() {
  const { user, loading: authLoading } = useAuth();
  const [overview, setOverview] = useState<AdminOverview | null>(null);
  const [users, setUsers] = useState<AdminUser[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [nextOverview, nextUsers] = await Promise.all([
        api.adminOverview(),
        api.adminUsers(),
      ]);
      setOverview(nextOverview);
      setUsers(nextUsers);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Admin data unavailable.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (user?.role === "admin") void load();
  }, [user, load]);

  if (authLoading) return <Loading label="Checking admin access…" />;
  if (!user) return <Navigate to="/login?returnTo=%2Fadmin" replace />;
  if (user.role !== "admin") return <Navigate to="/" replace />;

  async function toggleDisabled(target: AdminUser) {
    const updated = await api.adminUpdateUser(target.id, { disabled: !target.disabled });
    setUsers((items) => items.map((item) => item.id === updated.id ? updated : item));
    void load();
  }

  return (
    <div className="view admin-view">
      <div className="page-lede">
        <div>
          <span className="kicker">Restricted operations</span>
          <h1>Admin console</h1>
          <p>Account health, active access, and saved product state.</p>
        </div>
        <span className="secure-badge">Admin session</span>
      </div>
      {loading ? <Loading label="Loading operational data…" /> : error ? (
        <div className="state state--error"><strong>Admin data unavailable</strong><p>{error}</p><button className="btn" onClick={() => void load()}>Retry</button></div>
      ) : overview && (
        <>
          <div className="admin-metrics">
            <Metric label="Total users" value={overview.users} />
            <Metric label="New · 7 days" value={overview.new_users_7d} />
            <Metric label="Active sessions" value={overview.active_sessions} />
            <Metric label="Saved workspaces" value={overview.saved_workspaces} />
          </div>
          <section className="ops-panel">
            <div className="ops-panel__head">
              <div><span className="kicker">Identity & access</span><h2>Users</h2></div>
              <span>{users.length} loaded</span>
            </div>
            <div className="table-wrap">
              <table className="data-table admin-table">
                <caption className="sr-only">Registered users and account controls</caption>
                <thead><tr><th>User</th><th>Role</th><th>Saved</th><th>Sessions</th><th>Joined</th><th>State</th><th>Action</th></tr></thead>
                <tbody>
                  {users.map((item) => (
                    <tr key={item.id}>
                      <td><strong>{item.display_name}</strong><small>{item.email}</small></td>
                      <td><span className={`role-pill role-pill--${item.role}`}>{item.role}</span></td>
                      <td className="num">{item.saved_workspaces}</td>
                      <td className="num">{item.active_sessions}</td>
                      <td>{new Date(item.created_at).toLocaleDateString()}</td>
                      <td>{item.disabled ? <span className="status-bad">Disabled</span> : <span className="status-good">Active</span>}</td>
                      <td>
                        <button className="btn btn--xs" disabled={item.id === user.id} onClick={() => void toggleDisabled(item)}>
                          {item.disabled ? "Enable" : "Disable"}
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </>
      )}
    </div>
  );
}

function Metric({ label, value }: { label: string; value: number }) {
  return <div className="admin-metric"><span>{label}</span><strong>{value.toLocaleString()}</strong></div>;
}
