import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../state/AuthContext";

export function UserMenu() {
  const { user, loading, logout } = useAuth();
  const [open, setOpen] = useState(false);
  const navigate = useNavigate();

  if (loading) return <span className="account-skeleton" aria-label="Loading account" />;
  if (!user) {
    return (
      <Link className="topbar__signin" to="/login">
        Sign in
      </Link>
    );
  }

  const initials = user.display_name
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part[0])
    .join("")
    .toUpperCase();

  async function signOut() {
    setOpen(false);
    await logout();
    navigate("/");
  }

  return (
    <div className="account-menu">
      <button
        className="account-menu__trigger"
        type="button"
        aria-expanded={open}
        aria-haspopup="menu"
        onClick={() => setOpen((value) => !value)}
      >
        <span className="account-menu__avatar">{initials}</span>
        <span className="account-menu__name">{user.display_name}</span>
        <span aria-hidden>⌄</span>
      </button>
      {open && (
        <div className="account-menu__popover" role="menu">
          <div className="account-menu__identity">
            <strong>{user.display_name}</strong>
            <span>{user.email}</span>
          </div>
          <Link role="menuitem" to="/account" onClick={() => setOpen(false)}>
            Account & preferences
          </Link>
          <Link role="menuitem" to="/saved" onClick={() => setOpen(false)}>
            Saved workspaces
          </Link>
          {user.role === "admin" && (
            <Link role="menuitem" to="/admin" onClick={() => setOpen(false)}>
              Admin console
            </Link>
          )}
          <button role="menuitem" type="button" onClick={() => void signOut()}>
            Sign out
          </button>
        </div>
      )}
    </div>
  );
}
