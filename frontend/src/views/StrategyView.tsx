import type { ReactNode } from "react";
import { api } from "../api/client";
import { SessionPicker } from "../components/SessionPicker";
import { AsyncBoundary, EmptyState } from "../components/States";
import { ViewHead } from "../components/ViewHead";
import { DegradationChart } from "../charts/DegradationChart";
import { StintTimeline } from "../charts/StintTimeline";
import { useApi } from "../hooks/useApi";
import { compoundColor } from "../lib/format";
import { useSession } from "../state/SessionContext";

const raceLike = (code: string) => code === "R" || code === "S";

export function StrategyView() {
  const { year, event, code, isComplete } = useSession();

  const stints = useApi((s) => api.stints(year!, event!, code!, s), [year, event, code], isComplete);
  const undercut = useApi((s) => api.undercut(year!, event!, code!, s), [year, event, code], isComplete);

  return (
    <div className="view">
      <ViewHead eyebrow="Race strategy" title="Tyre & pit strategy">
        Stint breakdown, per-compound degradation curves with a fitted trend, pit timing and an
        undercut/overcut analysis.
      </ViewHead>

      <SessionPicker sessionFilter={raceLike} />

      {!isComplete ? (
        <EmptyState title="Pick a race">Strategy analysis works best on a Race or Sprint session.</EmptyState>
      ) : (
        <AsyncBoundary
          loading={stints.loading}
          error={stints.error}
          data={stints.data}
          onRetry={stints.reload}
          loadingLabel="Analysing stints…"
          isEmpty={(d) => d.stints.length === 0}
          emptyTitle="No stint data for this session"
        >
          {(d) => (
            <>
              <div className="session-meta" aria-label="Race summary">
                <span className="session-meta__item">
                  <span className="session-meta__key">Event</span>
                  <span className="session-meta__val">{d.event_name ?? event}</span>
                </span>
                <span className="session-meta__item">
                  <span className="session-meta__key">Session</span>
                  <span className="session-meta__val session-meta__val--timing">{code}</span>
                </span>
                <span className="session-meta__item">
                  <span className="session-meta__key">Stints</span>
                  <span className="session-meta__val">{d.stints.length}</span>
                </span>
              </div>

              <div className="stat-strip">
                <Stat label="Race laps" value={d.total_laps ?? "—"} />
                <Stat
                  label="Est. pit loss"
                  value={d.pit_loss_estimate != null ? `${d.pit_loss_estimate.toFixed(1)}s` : "—"}
                  hint="Empirical: (in-lap + out-lap) vs green pace"
                />
                <Stat label="Pit stops" value={d.pit_stops.length} />
                <Stat label="Compounds" value={d.degradation.length} />
              </div>

              <section className="panel">
                <h3>Stint timeline</h3>
                <div className="panel__body">
                  <StintTimeline stints={d.stints} totalLaps={d.total_laps} />
                </div>
              </section>

              <div className="compare-grid">
                <section className="panel">
                  <h3>Degradation by compound</h3>
                  <div className="panel__body">
                    {d.degradation.length ? (
                      <DegradationChart degradation={d.degradation} />
                    ) : (
                      <EmptyState title="Not enough clean laps to model degradation" />
                    )}
                  </div>
                </section>

                <section className="panel">
                  <h3>Undercut / overcut</h3>
                  <div className="panel__body panel__body--scroll">
                    <AsyncBoundary
                      loading={undercut.loading}
                      error={undercut.error}
                      data={undercut.data}
                      onRetry={undercut.reload}
                      isEmpty={(u) => u.pairs.length === 0}
                      emptyTitle="No differing pit windows found"
                      loadingLabel="Comparing pit windows…"
                    >
                      {(u) => (
                        <table className="data-table">
                          <thead>
                            <tr>
                              <th>Matchup</th>
                              <th>Pit laps</th>
                              <th>Verdict</th>
                            </tr>
                          </thead>
                          <tbody>
                            {u.pairs.slice(0, 18).map((p, i) => (
                              <tr key={i}>
                                <td>
                                  {p.driver_a} vs {p.driver_b}
                                </td>
                                <td className="num">
                                  L{p.a_pit_lap ?? "—"} / L{p.b_pit_lap ?? "—"}
                                </td>
                                <td>
                                  <VerdictBadge text={p.verdict} />
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      )}
                    </AsyncBoundary>
                  </div>
                </section>
              </div>

              <section className="panel">
                <h3>Pit stops</h3>
                <div className="panel__body panel__body--scroll">
                  {d.pit_stops.length === 0 ? (
                    <EmptyState title="No pit stops recorded" />
                  ) : (
                    <table className="data-table">
                      <thead>
                        <tr>
                          <th>Lap</th>
                          <th>Driver</th>
                          <th>From</th>
                          <th>To</th>
                        </tr>
                      </thead>
                      <tbody>
                        {d.pit_stops.map((p, i) => (
                          <tr key={i}>
                            <td className="num">L{p.lap}</td>
                            <td>{p.driver}</td>
                            <td>
                              <CompoundChip c={p.compound_before} />
                            </td>
                            <td>
                              <CompoundChip c={p.compound_after} />
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  )}
                </div>
              </section>
            </>
          )}
        </AsyncBoundary>
      )}
    </div>
  );
}

function VerdictBadge({ text }: { text: string }) {
  const lower = text.toLowerCase();
  const kind = lower.includes("under")
    ? "undercut"
    : lower.includes("over")
      ? "overcut"
      : "neutral";
  return <span className={`verdict verdict--${kind}`}>{text}</span>;
}

function Stat({ label, value, hint }: { label: string; value: ReactNode; hint?: string }) {
  return (
    <div className="stat" title={hint}>
      <span className="stat__value">{value}</span>
      <span className="stat__label">{label}</span>
    </div>
  );
}

function CompoundChip({ c }: { c: string | null }) {
  if (!c) return <span className="muted">—</span>;
  return (
    <span className="chip" style={{ background: compoundColor(c), color: "#0a0c10" }}>
      {c}
    </span>
  );
}
