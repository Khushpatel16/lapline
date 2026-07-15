import { Link } from "react-router-dom";
import { api } from "../api/client";
import { SessionPicker } from "../components/SessionPicker";
import { AsyncBoundary, EmptyState } from "../components/States";
import { ViewHead } from "../components/ViewHead";
import { useApi } from "../hooks/useApi";
import { fmtLapTime } from "../lib/format";
import { useSession } from "../state/SessionContext";
import type { SessionResultRow } from "../api/types";

export function ResultsView() {
  const { year, event, code, isComplete } = useSession();
  const results = useApi(
    (s) => api.sessionResults(year!, event!, code!, s),
    [year, event, code],
    isComplete,
  );

  return (
    <div className="view">
      <ViewHead eyebrow="Classification" title="Session results">
        Official finishing order with grid position, time or gap, status, and each driver&apos;s
        fastest lap in the session.
      </ViewHead>

      <SessionPicker />

      {!isComplete ? (
        <EmptyState title="Pick a session">Choose a season, Grand Prix and session above.</EmptyState>
      ) : (
        <AsyncBoundary
          loading={results.loading}
          error={results.error}
          data={results.data}
          onRetry={results.reload}
          loadingLabel="Loading classification…"
          isEmpty={(d) => d.results.length === 0}
          emptyTitle="No official results for this session"
          errorHint="Some practice sessions may not publish a classification."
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
                <span className="session-meta__item">
                  <span className="session-meta__key">Drivers</span>
                  <span className="session-meta__val">{d.results.length}</span>
                </span>
              </div>

              <section className="panel">
                <h3>Classification</h3>
                <div className="panel__body panel__body--scroll">
                  <table className="data-table results-table">
                    <thead>
                      <tr>
                        <th>P</th>
                        <th>Driver</th>
                        <th>Team</th>
                        <th>Grid</th>
                        <th>Time / gap</th>
                        <th>Best lap</th>
                        <th>Status</th>
                        <th />
                      </tr>
                    </thead>
                    <tbody>
                      {d.results.map((row) => (
                        <ResultRow key={row.driver} row={row} />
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

function ResultRow({ row }: { row: SessionResultRow }) {
  return (
    <tr>
      <td className="num">{row.position}</td>
      <td>
        <span className="team-bar" style={{ background: row.team_color ?? "#6b7585" }} />
        <strong>{row.driver}</strong>
        {row.full_name && <span className="muted small"> · {row.full_name}</span>}
      </td>
      <td>{row.team_name ?? "—"}</td>
      <td className="num">{row.grid_position ?? "—"}</td>
      <td>{row.time_or_gap ?? "—"}</td>
      <td className="num">{fmtLapTime(row.best_lap_time)}</td>
      <td>{row.status ?? "—"}</td>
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
