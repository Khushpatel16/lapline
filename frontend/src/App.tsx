import { Suspense, lazy } from "react";
import { Link, NavLink, Route, Routes, useLocation } from "react-router-dom";
import { Loading } from "./components/States";
import { UserMenu } from "./components/UserMenu";
import { SaveWorkspaceButton } from "./components/SaveWorkspaceButton";
import { SessionProvider, useSession } from "./state/SessionContext";
import { HomeView } from "./views/HomeView";
import { AuthView } from "./views/AuthView";

const CompareView = lazy(() => import("./views/CompareView").then((module) => ({ default: module.CompareView })));
const SectorsView = lazy(() => import("./views/SectorsView").then((module) => ({ default: module.SectorsView })));
const ResultsView = lazy(() => import("./views/ResultsView").then((module) => ({ default: module.ResultsView })));
const StrategyView = lazy(() => import("./views/StrategyView").then((module) => ({ default: module.StrategyView })));
const SimulatorView = lazy(() => import("./views/SimulatorView").then((module) => ({ default: module.SimulatorView })));
const LiveView = lazy(() => import("./views/LiveView").then((module) => ({ default: module.LiveView })));
const AboutView = lazy(() => import("./views/AboutView").then((module) => ({ default: module.AboutView })));
const SavedView = lazy(() => import("./views/SavedView").then((module) => ({ default: module.SavedView })));
const AccountView = lazy(() => import("./views/AccountView").then((module) => ({ default: module.AccountView })));
const AdminView = lazy(() => import("./views/AdminView").then((module) => ({ default: module.AdminView })));

interface NavItem {
  to: string;
  label: string;
  code: string;
  end?: boolean;
}

const PRIMARY_NAV: NavItem[] = [
  { to: "/", label: "Overview", code: "O", end: true },
  { to: "/live", label: "Race center", code: "R" },
  { to: "/compare", label: "Analyze", code: "A" },
  { to: "/simulator", label: "Strategy lab", code: "L" },
  { to: "/saved", label: "Saved", code: "S" },
];

const ANALYSIS_NAV: NavItem[] = [
  { to: "/compare", label: "Telemetry", code: "TEL" },
  { to: "/sectors", label: "Sectors", code: "SEC" },
  { to: "/results", label: "Results", code: "RES" },
  { to: "/strategy", label: "Tyres", code: "TYR" },
];

export default function App() {
  return (
    <SessionProvider>
      <AppFrame />
    </SessionProvider>
  );
}

function AppFrame() {
  const location = useLocation();
  const authOnly = location.pathname === "/login" || location.pathname === "/register";

  if (authOnly) {
    return (
      <Suspense fallback={<Loading label="Loading…" />}>
        <Routes>
          <Route path="/login" element={<AuthView mode="login" />} />
          <Route path="/register" element={<AuthView mode="register" />} />
        </Routes>
      </Suspense>
    );
  }

  return (
    <div className="app-shell">
      <a className="skip-link" href="#main-content">Skip to content</a>
      <Topbar />
      <main className="app-main" id="main-content" tabIndex={-1}>
        <Suspense fallback={<Loading label="Loading workspace…" />}>
          <Routes>
            <Route path="/" element={<HomeView />} />
            <Route path="/live" element={<LiveView />} />
            <Route path="/compare" element={<CompareView />} />
            <Route path="/sectors" element={<SectorsView />} />
            <Route path="/results" element={<ResultsView />} />
            <Route path="/strategy" element={<StrategyView />} />
            <Route path="/simulator" element={<SimulatorView />} />
            <Route path="/saved" element={<SavedView />} />
            <Route path="/account" element={<AccountView />} />
            <Route path="/admin" element={<AdminView />} />
            <Route path="/about" element={<AboutView />} />
            <Route path="*" element={<NotFound />} />
          </Routes>
        </Suspense>
        <footer className="app-footer">
          <span>Lapline is an unofficial fan-built race intelligence system.</span>
          <span>
            Data via FastF1 · OpenF1 · Jolpica · <Link to="/about">Engineering notes</Link>
          </span>
        </footer>
      </main>
      <MobileNav />
    </div>
  );
}

function Brand({ compact = false }: { compact?: boolean }) {
  return (
    <Link className={`lapline-brand ${compact ? "lapline-brand--compact" : ""}`} to="/" aria-label="Lapline home">
      <span className="lapline-brand__mark" aria-hidden>
        <span />
      </span>
      {!compact && (
        <span className="lapline-brand__copy">
          <strong>Lapline</strong>
          <small>Race intelligence</small>
        </span>
      )}
    </Link>
  );
}

function Topbar() {
  const { year, event, code, isComplete } = useSession();
  return (
    <header className="topbar">
      <div className="topbar__inner">
        <Brand />
        <nav className="topbar__nav" aria-label="Primary navigation">
          {PRIMARY_NAV.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              className={({ isActive }) => isActive ? "topnav-link topnav-link--active" : "topnav-link"}
            >
              {item.label}
            </NavLink>
          ))}
          <details className="analysis-menu">
            <summary>More</summary>
            <div>
              {ANALYSIS_NAV.slice(1).map((item) => (
                <NavLink key={item.to} to={item.to}>{item.label}</NavLink>
              ))}
              <NavLink to="/about">About the build</NavLink>
            </div>
          </details>
        </nav>
        <div className="topbar__spacer" />
        {isComplete && (
          <div className="topbar__session">
            <span>{event}</span>
            <strong>{code}</strong>
            <small>{year}</small>
          </div>
        )}
        <div className="topbar__actions">
          <SaveWorkspaceButton compact />
          <UserMenu />
        </div>
      </div>
    </header>
  );
}

function MobileNav() {
  return (
    <nav className="mobile-nav" aria-label="Mobile navigation">
      {PRIMARY_NAV.map((item) => (
        <NavLink
          key={item.to}
          to={item.to}
          end={item.end}
          className={({ isActive }) => isActive ? "mobile-nav__item mobile-nav__item--active" : "mobile-nav__item"}
        >
          <span>{item.code}</span>
          <small>{item.label}</small>
        </NavLink>
      ))}
    </nav>
  );
}

function NotFound() {
  return (
    <div className="not-found">
      <span className="kicker">404 · Off track</span>
      <h1>This route missed the apex.</h1>
      <p>The page moved or never made the starting grid.</p>
      <Link className="btn btn--primary" to="/">Return to race hub</Link>
    </div>
  );
}
