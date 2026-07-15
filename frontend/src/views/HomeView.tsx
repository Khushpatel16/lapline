import { Link } from "react-router-dom";
import { api } from "../api/client";
import type { LiveInsight } from "../api/types";
import { useApi } from "../hooks/useApi";
import { useAuth } from "../state/AuthContext";

const TOOLS = [
  {
    to: "/compare",
    title: "Compare telemetry",
    description: "Speed, inputs, delta and track position for any two laps.",
  },
  {
    to: "/strategy",
    title: "Review tyre strategy",
    description: "Stints, degradation, pit loss and undercut outcomes.",
  },
  {
    to: "/sectors",
    title: "Inspect sector pace",
    description: "Personal bests, purple sectors and theoretical laps.",
  },
  {
    to: "/simulator",
    title: "Run a strategy model",
    description: "Build and compare reproducible race plans.",
  },
];

export function HomeView() {
  const { user } = useAuth();
  const latest = useApi((signal) => api.liveLatest(signal), []);
  const latestKey = latest.data?.session_key ?? null;
  const snapshot = useApi(
    (signal) => api.liveSnapshot(latestKey!, signal),
    [latestKey],
    latestKey != null,
  );
  const saved = useApi((signal) => api.workspaces(signal), [user?.id], !!user);

  const sessionState = classifySession(latest.data?.date_start, latest.data?.date_end);
  const insights = snapshot.data?.intelligence?.insights.slice(0, 3) ?? [];

  return (
    <div className="view home-overview">
      <header className="overview-heading">
        <div>
          <span className="page-label">Race workspace</span>
          <h1>Overview</h1>
        </div>
        <div className="overview-heading__meta">
          <time>{new Date().toLocaleDateString(undefined, { weekday: "long", month: "long", day: "numeric" })}</time>
          <p>Latest public timing, decision windows, and saved analysis.</p>
        </div>
      </header>

      <section className="session-overview">
        <div className="session-overview__summary">
          <div className="session-overview__status">
            <span className={`session-state session-state--${sessionState.kind}`}>
              <i />
              {sessionState.label}
            </span>
            {latest.data?.year && <span>{latest.data.year} season</span>}
          </div>

          {latest.loading ? (
            <div className="overview-loading">
              <span />
              <span />
              <span />
            </div>
          ) : latest.data ? (
            <>
              <p className="session-overview__location">
                {latest.data.country_name ?? "Latest session"}
              </p>
              <h2>{latest.data.location ?? latest.data.country_name ?? "Formula racing"}</h2>
              <p className="session-overview__type">{latest.data.session_name}</p>
              <dl className="session-facts">
                <div>
                  <dt>Session</dt>
                  <dd>{latest.data.session_name}</dd>
                </div>
                <div>
                  <dt>Started</dt>
                  <dd>{formatDate(latest.data.date_start)}</dd>
                </div>
                <div>
                  <dt>Timing</dt>
                  <dd>{snapshot.data?.phase ? readable(snapshot.data.phase) : "Loading state"}</dd>
                </div>
              </dl>
              <div className="session-overview__actions">
                <Link className="primary-action" to="/live">
                  Open race center
                  <span aria-hidden>→</span>
                </Link>
                <Link className="secondary-action" to="/results">
                  View classification
                </Link>
              </div>
            </>
          ) : (
            <div className="overview-unavailable">
              <h2>Timing source unavailable</h2>
              <p>The API could not return a recent OpenF1 session. Historical analysis remains available.</p>
              <Link className="primary-action" to="/compare">Open historical analysis <span>→</span></Link>
            </div>
          )}
        </div>

        <div className="session-overview__briefing">
          <div className="section-bar">
            <div>
              <span>Race briefing</span>
              <strong>{snapshot.data?.lap_number ? `Lap ${snapshot.data.lap_number}` : "Latest available state"}</strong>
            </div>
            {snapshot.data?.source_timestamp && (
              <time dateTime={snapshot.data.source_timestamp}>
                {formatClock(snapshot.data.source_timestamp)}
              </time>
            )}
          </div>

          {snapshot.loading ? (
            <div className="briefing-loading">
              <p>Reading intervals, tyres and race control…</p>
              <span />
              <span />
              <span />
            </div>
          ) : insights.length ? (
            <div className="briefing-list">
              {insights.map((insight) => <BriefingRow insight={insight} key={insight.id} />)}
            </div>
          ) : (
            <div className="briefing-empty">
              <p>
                {snapshot.data?.phase === "upcoming"
                  ? "Timing has not started for this session."
                  : "No high-confidence decision window is open in the latest available state."}
              </p>
              <span>
                {snapshot.error
                  ? "The source may be delayed or rate-limited."
                  : snapshot.data?.phase === "upcoming"
                  ? "The driver roster is ready. Live intervals will appear when the session begins."
                  : "Lapline is monitoring gaps, tyre age, rejoin traffic and race control."}
              </span>
            </div>
          )}

          <Link className="briefing-footer" to="/live">
            See timing, projections and evidence
            <span aria-hidden>→</span>
          </Link>
        </div>
      </section>

      <div className="overview-grid">
        <section className="tool-list-section">
          <div className="section-heading-plain">
            <div>
              <span className="page-label">Analysis</span>
              <h2>Choose a question</h2>
            </div>
            <span>Historical data · 2018 onward</span>
          </div>
          <div className="tool-list">
            {TOOLS.map((tool) => (
              <Link to={tool.to} key={tool.to}>
                <div>
                  <strong>{tool.title}</strong>
                  <span>{tool.description}</span>
                </div>
                <span aria-hidden>↗</span>
              </Link>
            ))}
          </div>
        </section>

        <section className="saved-summary">
          <div className="section-heading-plain">
            <div>
              <span className="page-label">Your work</span>
              <h2>{user ? "Recent workspaces" : "Keep your race work"}</h2>
            </div>
            {user && <Link to="/saved">View all</Link>}
          </div>

          {user ? (
            saved.loading ? (
              <p className="saved-summary__empty">Loading saved workspaces…</p>
            ) : saved.data?.length ? (
              <div className="recent-list">
                {saved.data.slice(0, 4).map((item) => {
                  const search = typeof item.state.search === "string" ? item.state.search : "";
                  return (
                    <Link to={`${item.route}${search}`} key={item.id}>
                      <div>
                        <strong>{item.name}</strong>
                        <span>{item.event ?? readable(item.route.slice(1))}</span>
                      </div>
                      <time>{new Date(item.updated_at).toLocaleDateString()}</time>
                    </Link>
                  );
                })}
              </div>
            ) : (
              <div className="saved-summary__empty">
                <p>No saved workspaces yet.</p>
                <span>Use “Save workspace” inside any session analysis.</span>
              </div>
            )
          ) : (
            <div className="account-invite">
              <p>
                Save race states, strategy branches and comparisons so you can
                return to the same evidence later.
              </p>
              <Link to="/register">Create an account</Link>
              <span>Browsing and analysis remain available without signing in.</span>
            </div>
          )}
        </section>
      </div>

      <section className="product-note">
        <div>
          <span className="page-label">How to read Lapline</span>
          <h2>A prediction is only as useful as its assumptions.</h2>
        </div>
        <p>
          Public timing does not expose fuel load, tyre temperature, energy deployment
          or a team&apos;s private plan. Confidence, source age and model evidence stay
          visible so a useful estimate is never presented as certainty.
        </p>
        <Link to="/about">About the model</Link>
      </section>
    </div>
  );
}

function BriefingRow({ insight }: { insight: LiveInsight }) {
  return (
    <article className={`briefing-row briefing-row--${insight.severity}`}>
      <span className="briefing-row__marker" />
      <div>
        <p>{insight.title}</p>
        <span>{insight.summary}</span>
      </div>
      <strong>{insight.confidence}%</strong>
    </article>
  );
}

function classifySession(start?: string | null, end?: string | null) {
  const now = Date.now();
  const startTime = start ? Date.parse(start) : Number.NaN;
  const endTime = end ? Date.parse(end) : Number.NaN;
  if (Number.isFinite(startTime) && Number.isFinite(endTime) && now >= startTime && now <= endTime) {
    return { kind: "live", label: "Live session" };
  }
  if (Number.isFinite(startTime) && now < startTime) {
    return { kind: "upcoming", label: "Upcoming session" };
  }
  return { kind: "replay", label: "Replay available" };
}

function formatDate(value?: string | null): string {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "—";
  return date.toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" });
}

function formatClock(value: string): string {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "—";
  return date.toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" });
}

function readable(value: string): string {
  return value.replace(/[-_/]/g, " ").replace(/\b\w/g, (letter) => letter.toUpperCase());
}
