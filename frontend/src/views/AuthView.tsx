import { useState, type FormEvent } from "react";
import { Link, Navigate, useNavigate, useSearchParams } from "react-router-dom";
import { ApiError } from "../api/client";
import { useAuth } from "../state/AuthContext";

export function AuthView({ mode }: { mode: "login" | "register" }) {
  const { user, login, register } = useAuth();
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const [displayName, setDisplayName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (user) return <Navigate to={safeReturnTo(params.get("returnTo"))} replace />;

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      if (mode === "register") {
        await register(displayName, email, password);
      } else {
        await login(email, password);
      }
      navigate(safeReturnTo(params.get("returnTo")), { replace: true });
    } catch (reason) {
      setError(
        reason instanceof ApiError
          ? reason.message
          : "Something went wrong. Check your details and try again.",
      );
    } finally {
      setBusy(false);
    }
  }

  const isRegister = mode === "register";
  return (
    <div className="auth-page">
      <section className="auth-story">
        <span className="kicker">Your race memory</span>
        <h1>Make the call.<br />Keep the receipts.</h1>
        <p>
          Save decision windows, revisit strategy branches, and build a timestamped
          record of the calls you would have made before the teams reveal theirs.
        </p>
        <div className="auth-proof">
          <div><strong>01</strong><span>Lock strategy calls during live or replay sessions</span></div>
          <div><strong>02</strong><span>Resume telemetry workspaces across devices</span></div>
          <div><strong>03</strong><span>Track your strategist score as the season unfolds</span></div>
        </div>
      </section>
      <section className="auth-panel">
        <Link className="auth-panel__brand" to="/" aria-label="Lapline home">
          <span>LL</span> Lapline
        </Link>
        <div className="auth-panel__copy">
          <span className="kicker">{isRegister ? "Create account" : "Welcome back"}</span>
          <h2>{isRegister ? "Join the decision room" : "Sign in to your garage"}</h2>
          <p>{isRegister ? "Free while Lapline is in development." : "Your saved races and scenarios are waiting."}</p>
        </div>
        <form className="auth-form" onSubmit={submit}>
          {isRegister && (
            <label>
              <span>Display name</span>
              <input
                required
                minLength={2}
                maxLength={60}
                autoComplete="name"
                value={displayName}
                onChange={(event) => setDisplayName(event.target.value)}
                placeholder="Lewis Strategist"
              />
            </label>
          )}
          <label>
            <span>Email</span>
            <input
              required
              type="email"
              autoComplete="email"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              placeholder="you@example.com"
            />
          </label>
          <label>
            <span>Password</span>
            <input
              required
              minLength={isRegister ? 10 : 1}
              type="password"
              autoComplete={isRegister ? "new-password" : "current-password"}
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              placeholder={isRegister ? "10+ characters, letter + number" : "Your password"}
            />
          </label>
          {error && <p className="form-error" role="alert">{error}</p>}
          <button className="btn btn--primary btn--block" disabled={busy}>
            {busy ? "Working…" : isRegister ? "Create account" : "Sign in"}
          </button>
        </form>
        <p className="auth-switch">
          {isRegister ? "Already have an account?" : "New to Lapline?"}{" "}
          <Link to={isRegister ? "/login" : "/register"}>
            {isRegister ? "Sign in" : "Create account"}
          </Link>
        </p>
        <p className="auth-legal">Unofficial fan analytics. Never affiliated with Formula 1 or the FIA.</p>
      </section>
    </div>
  );
}

function safeReturnTo(value: string | null): string {
  return value?.startsWith("/") && !value.startsWith("//") ? value : "/saved";
}
