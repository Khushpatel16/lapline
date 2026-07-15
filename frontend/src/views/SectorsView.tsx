import { Link } from "react-router-dom";
import { api } from "../api/client";
import { SessionPicker } from "../components/SessionPicker";
import { AsyncBoundary, EmptyState } from "../components/States";
import { ViewHead } from "../components/ViewHead";
import { useApi } from "../hooks/useApi";
import { fmtDelta, fmtLapTime } from "../lib/format";
import { useSession } from "../state/SessionContext";
import type { SectorLeaderboardRow } from "../api/types";

export function SectorsView() {
  const { year, event, code, isComplete } = useSession();
  const sectors = useApi(
    (s) => api.sessionSectors(year!, event!, code!, s),
    [year, event, code],
    isComplete,
  );

  return (
    <div className="view">
      <ViewHead eyebrow="Qualifying" title="Sector leaderboard">
        Personal best S1/S2/S3 per driver, session purple sectors, and theoretical best lap (sum
        of bests). Ideal for qualifying and sprint shootout analysis.
      </ViewHead>

      <SessionPicker />

      {!isComplete ? (
        <EmptyState title="Pick a session">Choose a season, Grand Prix and session above.</EmptyState>
      ) : (
        <AsyncBoundary
          loading={sectors.loading}
          error={sectors.error}
          data={sectors.data}
          onRetry={sectors.reload}
          loadingLabel="Loading sector times…"
          isEmpty={(d) => d.rows.length === 0}
          emptyTitle="No sector data for this session"
          errorHint="Sector times need accurate lap data — try Qualifying or a recent race."
        >
          {(d) => (
            <>
              <div className="session-meta" aria-label="Session summary">
                <span className="session-meta__item">
                  <span className="session-meta__key">Event</span>
                  <span className="session-meta__val">{d.event_name}</span>
                </span>
                <span className="session-meta__item">
                  <span className="session-meta__key">Session</span>
                  <span className="session-meta__val session-meta__val--timing">{d.session_name}</span>
                </span>
                {d.session_theoretical_best != null && (
                  <span className="session-meta__item">
                    <span className="session-meta__key">Session best</span>
                    <span className="session-meta__val session-meta__val--timing">
                      {fmtLapTime(d.session_theoretical_best)}
                    </span>
                  </span>
                )}
              </div>

              <div className="purple-strip" aria-label="Session purple sectors">
                <span className="purple-strip__label">Purple</span>
                <span className="purple-strip__sector">S1 {fmtLapTime(d.purple_s1)}</span>
                <span className="purple-strip__sector">S2 {fmtLapTime(d.purple_s2)}</span>
                <span className="purple-strip__sector">S3 {fmtLapTime(d.purple_s3)}</span>
              </div>

              <section className="panel">
                <h3>Theoretical best lap</h3>
                <div className="panel__body panel__body--scroll">
                  <table className="data-table sectors-table">
                    <thead>
                      <tr>
                        <th>#</th>
                        <th>Driver</th>
                        <th>Team</th>
                        <th>S1</th>
                        <th>S2</th>
                        <th>S3</th>
                        <th>Theoretical</th>
                        <th>Gap</th>
                        <th />
                      </tr>
                    </thead>
                    <tbody>
                      {d.rows.map((row, idx) => (
                        <SectorRow key={row.driver} rank={idx + 1} row={row} />
                      ))}
                    </tbody>
                  </table>
                </div>
              </section>
            </>
          )}
        </AsyncBoundary>
      )}
    </div>
  );
}

function SectorRow({ rank, row }: { rank: number; row: SectorLeaderboardRow }) {
  return (
    <tr>
      <td className="num">{rank}</td>
      <td>
        <span className="team-bar" style={{ background: row.team_color ?? "#6b7585" }} />
        <strong>{row.driver}</strong>
        {row.full_name && <span className="muted small"> · {row.full_name}</span>}
      </td>
      <td>{row.team_name ?? "—"}</td>
      <td className={`num ${row.purple_s1 ? "sector--purple" : ""}`}>{fmtLapTime(row.best_s1)}</td>
      <td className={`num ${row.purple_s2 ? "sector--purple" : ""}`}>{fmtLapTime(row.best_s2)}</td>
      <td className={`num ${row.purple_s3 ? "sector--purple" : ""}`}>{fmtLapTime(row.best_s3)}</td>
      <td className="num">{fmtLapTime(row.theoretical_best)}</td>
      <td className="num">
        {row.gap_to_session_best != null ? `+${fmtDelta(row.gap_to_session_best)}` : "—"}
      </td>
      <td>
        <Link
          to={`/compare?driver_a=${encodeURIComponent(row.driver)}`}
          className="btn btn--xs btn--ghost"
          title={`Compare ${row.driver} in head-to-head`}
        >
          Compare
        </Link>
      </td>
    </tr>
  );
}
