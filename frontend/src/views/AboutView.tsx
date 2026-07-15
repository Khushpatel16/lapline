import { Link } from "react-router-dom";

const SYSTEMS = [
  {
    code: "INGEST",
    title: "Source-aware live state",
    body: "OpenF1 streams are normalized into one race snapshot, coalesced across viewers, and labeled live, stale, delayed, or replay instead of quietly conflating them.",
  },
  {
    code: "MODEL",
    title: "Explainable decision engine",
    body: "Battle gaps, tyre age, pit loss, traffic, weather, and race control produce evidence-backed alerts and rejoin projections with explicit confidence.",
  },
  {
    code: "SIM",
    title: "Reproducible strategy lab",
    body: "FastF1 calibrates tyre degradation and fuel effects; seeded Monte Carlo scenarios compare branches under the same documented assumptions.",
  },
  {
    code: "STATE",
    title: "Durable race workspaces",
    body: "Revocable server sessions, role-based administration, and user-owned saved states turn one-off charts into a product users can return to.",
  },
];

export function AboutView() {
  return (
    <div className="view engineering-view">
      <div className="page-lede engineering-lede">
        <div>
          <span className="kicker">Engineering case study</span>
          <h1>From telemetry demo to race-decision system.</h1>
          <p>
            Lapline is an unofficial, full-stack motorsport product built to answer
            a harder question than “what happened?”: what decision matters next,
            what evidence supports it, and what would the alternate branch look like?
          </p>
        </div>
        <Link className="btn btn--primary" to="/live">Open decision room</Link>
      </div>

      <section className="engineering-principle">
        <span className="engineering-principle__index">01</span>
        <div>
          <span className="kicker">Product thesis</span>
          <h2>Raw timing is abundant. Comprehension is scarce.</h2>
          <p>
            Existing tools are excellent at showing video, tables, maps, and telemetry.
            Lapline focuses on the missing decision loop: detect a window, branch the race,
            lock the user&apos;s call before the outcome, and preserve the exact model state
            for a hindsight-free audit.
          </p>
        </div>
      </section>

      <section className="system-grid">
        {SYSTEMS.map((system) => (
          <article key={system.code}>
            <span>{system.code}</span>
            <h2>{system.title}</h2>
            <p>{system.body}</p>
          </article>
        ))}
      </section>

      <section className="engineering-principle">
        <span className="engineering-principle__index">02</span>
        <div>
          <span className="kicker">Trust model</span>
          <h2>Uncertainty is a feature, not fine print.</h2>
          <p>
            Public feeds do not expose fuel load, tyre temperatures, energy deployment,
            or team strategy. Lapline never pretends otherwise. Every recommendation
            carries a confidence score, evidence list, assumptions, model version, and
            a plain-language disclaimer.
          </p>
        </div>
      </section>

      <section className="architecture-band">
        <div>
          <span>Frontend</span>
          <strong>React · TypeScript · Vite</strong>
          <small>Responsive command UI, buffered broadcast sync, lazy analytical charts</small>
        </div>
        <i>→</i>
        <div>
          <span>API</span>
          <strong>FastAPI · Pydantic</strong>
          <small>Typed REST, WebSocket + SSE fallback, session security, RBAC</small>
        </div>
        <i>→</i>
        <div>
          <span>Decision layer</span>
          <strong>FastF1 · OpenF1 · NumPy</strong>
          <small>Normalized race state, explainable rules, seeded simulations</small>
        </div>
        <i>→</i>
        <div>
          <span>Persistence</span>
          <strong>SQLite · Redis-ready cache</strong>
          <small>Railway volume locally compatible; Postgres adapter is the scale path</small>
        </div>
      </section>

      <section className="engineering-principle">
        <span className="engineering-principle__index">03</span>
        <div>
          <span className="kicker">Honest boundary</span>
          <h2>Live-ready does not mean live-data entitlement.</h2>
          <p>
            OpenF1 historical data is available for demos, while genuine race-day access
            requires a paid key. The same Decision Room therefore supports delayed feeds
            and historical replay, keeping the product testable outside a Grand Prix and
            keeping claims aligned with the available source.
          </p>
          <p className="engineering-links">
            <a href="https://openf1.org/docs/" target="_blank" rel="noreferrer">OpenF1 docs</a>
            <a href="https://docs.fastf1.dev/" target="_blank" rel="noreferrer">FastF1 docs</a>
            <Link to="/simulator">Strategy lab</Link>
          </p>
        </div>
      </section>

      <p className="engineering-disclaimer">
        MIT licensed · Not affiliated with Formula 1, the FIA, or any team ·
        Formula 1 marks belong to their respective owners.
      </p>
    </div>
  );
}
