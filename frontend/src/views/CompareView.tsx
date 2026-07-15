import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { api } from "../api/client";
import { SessionPicker } from "../components/SessionPicker";
import { ExportJson } from "../components/ExportJson";
import { AsyncBoundary, EmptyState } from "../components/States";
import { ViewHead } from "../components/ViewHead";
import { TelemetryChart } from "../charts/TelemetryChart";
import { DeltaChart } from "../charts/DeltaChart";
import { TrackDominanceMap } from "../charts/TrackDominanceMap";
import { useApi } from "../hooks/useApi";
import { driverColors, fmtDelta, fmtLapTime } from "../lib/format";
import { useSession } from "../state/SessionContext";
import type { DriverInfo, SessionMeta } from "../api/types";

export function CompareView() {
  const { year, event, code, isComplete } = useSession();
  const [searchParams] = useSearchParams();
  const urlDriverA = searchParams.get("driver_a");
  const urlDriverB = searchParams.get("driver_b");
  const [driverA, setDriverA] = useState<string>("");
  const [driverB, setDriverB] = useState<string>("");
  const [lapA, setLapA] = useState<number | null>(null);
  const [lapB, setLapB] = useState<number | null>(null);

  const meta = useApi((s) => api.sessionMeta(year!, event!, code!, s), [year, event, code], isComplete);

  // Reset the duel pair when the loaded meta matches the selected session.
  useEffect(() => {
    const m = meta.data;
    if (!m || meta.loading || m.drivers.length < 2) return;
    if (m.year !== year || m.event_name !== event || m.session_code !== code) return;
    const abbrs = m.drivers.map((d) => d.abbreviation);
    const pickA =
      urlDriverA && abbrs.includes(urlDriverA) ? urlDriverA : m.drivers[0].abbreviation;
    const pickB =
      urlDriverB && abbrs.includes(urlDriverB) && urlDriverB !== pickA
        ? urlDriverB
        : (abbrs.find((a) => a !== pickA) ?? m.drivers[1].abbreviation);
    setDriverA(pickA);
    setDriverB(pickB);
    setLapA(null);
    setLapB(null);
  }, [year, event, code, meta.data, meta.loading, urlDriverA, urlDriverB]);

  const lapsA = useApi(
    (s) => api.driverLaps(year!, event!, code!, driverA, s),
    [year, event, code, driverA],
    isComplete && !!driverA,
  );
  const lapsB = useApi(
    (s) => api.driverLaps(year!, event!, code!, driverB, s),
    [year, event, code, driverB],
    isComplete && !!driverB,
  );

  const canCompare = isComplete && !!driverA && !!driverB && driverA !== driverB;
  const compare = useApi(
    (s) =>
      api.compare(year!, event!, code!, { driver_a: driverA, driver_b: driverB, lap_a: lapA, lap_b: lapB }, s),
    [year, event, code, driverA, driverB, lapA, lapB],
    canCompare,
  );

  const drivers = meta.data?.drivers ?? [];

  function swapDrivers() {
    setDriverA(driverB);
    setDriverB(driverA);
    setLapA(lapB);
    setLapB(lapA);
  }

  return (
    <div className="view">
      <ViewHead eyebrow="Compare" title="Head-to-head telemetry">
        Overlay two drivers&apos; laps: speed, throttle, brake, gear and DRS, the cumulative time
        delta, and a track-dominance map coloured by who is faster where.
      </ViewHead>

      <SessionPicker />

      {!isComplete ? (
        <EmptyState title="Pick a session">
          Choose a season, Grand Prix and session above — Qualifying is usually the clearest lap duel.
        </EmptyState>
      ) : (
        <AsyncBoundary
          loading={meta.loading}
          error={meta.error}
          data={meta.data}
          onRetry={meta.reload}
          loadingLabel="Loading session…"
          errorHint="FastF1 may be cold-loading this session — retry in a moment."
        >
          {(m) => (
            <>
              <SessionMetaStrip meta={m} />

              <div className="compare-controls">
                <DriverLapSelect
                  label="Reference"
                  drivers={drivers}
                  driver={driverA}
                  onDriver={setDriverA}
                  laps={lapsA.data?.laps ?? []}
                  fastest={lapsA.data?.fastest_lap_number ?? null}
                  lap={lapA}
                  onLap={setLapA}
                  accent={driverColors(colorOf(m, driverA), colorOf(m, driverB))[0]}
                  loading={lapsA.loading}
                />
                <button
                  type="button"
                  className="btn btn--ghost btn--icon compare-swap"
                  onClick={swapDrivers}
                  disabled={!driverA || !driverB}
                  title="Swap drivers"
                  aria-label="Swap drivers"
                >
                  ⇄
                </button>
                <DriverLapSelect
                  label="Compare"
                  drivers={drivers}
                  driver={driverB}
                  onDriver={setDriverB}
                  laps={lapsB.data?.laps ?? []}
                  fastest={lapsB.data?.fastest_lap_number ?? null}
                  lap={lapB}
                  onLap={setLapB}
                  accent={driverColors(colorOf(m, driverA), colorOf(m, driverB))[1]}
                  loading={lapsB.loading}
                />
              </div>

              {driverA === driverB && <EmptyState title="Pick two different drivers" />}

              {canCompare && (
                <AsyncBoundary
                  loading={compare.loading}
                  error={compare.error}
                  data={compare.data}
                  onRetry={compare.reload}
                  loadingLabel="Crunching telemetry…"
                  errorHint="If a chosen lap has no telemetry, try the fastest lap."
                >
                  {(c) => {
                    const [cA, cB] = driverColors(c.reference_driver.team_color, c.compare_driver.team_color);
                    const gapLead =
                      c.summary.gap == null
                        ? null
                        : c.summary.gap < 0
                          ? driverA
                          : c.summary.gap > 0
                            ? driverB
                            : null;
                    return (
                      <>
                        <div className="compare-toolbar">
                          <ExportJson
                            filename={`lapline-${year}-${code}-${driverA}-vs-${driverB}.json`}
                            payload={{
                              exported_at: new Date().toISOString(),
                              session: { year, event, code },
                              drivers: { reference: driverA, compare: driverB },
                              summary: c.summary,
                              reference_lap: c.reference.lap_number,
                              compare_lap: c.compare.lap_number,
                              minisector_count: c.minisector_count,
                              delta: c.delta,
                              track_segments: c.track_segments,
                            }}
                            label="Export comparison"
                          />
                        </div>
                        <div className="summary-cards">
                          <SummaryCard
                            title={driverA}
                            color={cA}
                            lap={c.summary.reference_lap_time}
                            top={c.summary.reference_top_speed}
                            won={c.summary.reference_minisectors_won}
                            ahead={gapLead === driverA}
                          />
                          <div className="summary-card summary-card--gap">
                            <span className="summary-card__label">Lap gap</span>
                            <span className="summary-card__big">{fmtDelta(c.summary.gap)}s</span>
                            <span className="summary-card__sub">
                              {gapLead ? `${gapLead} ahead` : "Dead heat"} · {c.minisector_count} mini
                            </span>
                          </div>
                          <SummaryCard
                            title={driverB}
                            color={cB}
                            lap={c.summary.compare_lap_time}
                            top={c.summary.compare_top_speed}
                            won={c.summary.compare_minisectors_won}
                            alignRight
                            ahead={gapLead === driverB}
                          />
                        </div>

                        <div className="compare-grid">
                          <section className="panel panel--map">
                            <h3>Track dominance</h3>
                            <div className="panel__body panel__body--map">
                              <TrackDominanceMap
                                segments={c.track_segments}
                                driverA={driverA}
                                driverB={driverB}
                                colorA={cA}
                                colorB={cB}
                              />
                            </div>
                          </section>
                          <section className="panel">
                            <h3>Delta time</h3>
                            <div className="panel__body">
                              <DeltaChart
                                delta={c.delta}
                                driverA={driverA}
                                driverB={driverB}
                                colorA={cA}
                                colorB={cB}
                              />
                            </div>
                          </section>
                        </div>

                        <section className="panel">
                          <h3>Telemetry channels</h3>
                          <div className="panel__body">
                            <TelemetryChart
                              reference={c.reference}
                              compare={c.compare}
                              driverA={driverA}
                              driverB={driverB}
                              colorA={cA}
                              colorB={cB}
                            />
                          </div>
                        </section>
                      </>
                    );
                  }}
                </AsyncBoundary>
              )}
            </>
          )}
        </AsyncBoundary>
      )}
    </div>
  );
}

function SessionMetaStrip({ meta }: { meta: SessionMeta }) {
  return (
    <div className="session-meta" aria-label="Selected session">
      <span className="session-meta__item">
        <span className="session-meta__key">Event</span>
        <span className="session-meta__val">{meta.event_name}</span>
      </span>
      <span className="session-meta__item">
        <span className="session-meta__key">Session</span>
        <span className="session-meta__val session-meta__val--timing">{meta.session_name}</span>
      </span>
      {meta.circuit_name && (
        <span className="session-meta__item">
          <span className="session-meta__key">Circuit</span>
          <span className="session-meta__val">{meta.circuit_name}</span>
        </span>
      )}
      {meta.total_laps != null && (
        <span className="session-meta__item">
          <span className="session-meta__key">Laps</span>
          <span className="session-meta__val">{meta.total_laps}</span>
        </span>
      )}
    </div>
  );
}

function colorOf(m: SessionMeta, abbr: string) {
  return m.drivers.find((d) => d.abbreviation === abbr)?.team_color ?? null;
}

function SummaryCard({
  title,
  color,
  lap,
  top,
  won,
  alignRight,
  ahead,
}: {
  title: string;
  color: string;
  lap: number | null;
  top: number | null;
  won: number;
  alignRight?: boolean;
  ahead?: boolean;
}) {
  return (
    <div className={`summary-card ${alignRight ? "summary-card--right" : ""}`} style={{ borderColor: color }}>
      <span className="summary-card__label" style={{ color }}>
        {title}
        {ahead ? " · faster" : ""}
      </span>
      <span className="summary-card__big">{fmtLapTime(lap)}</span>
      <span className="summary-card__sub">
        {top != null ? `${Math.round(top)} km/h top` : "—"} · {won} minisectors
      </span>
    </div>
  );
}

function DriverLapSelect({
  label,
  drivers,
  driver,
  onDriver,
  laps,
  fastest,
  lap,
  onLap,
  accent,
  loading,
}: {
  label: string;
  drivers: DriverInfo[];
  driver: string;
  onDriver: (d: string) => void;
  laps: { lap_number: number; lap_time: number | null; is_accurate: boolean }[];
  fastest: number | null;
  lap: number | null;
  onLap: (l: number | null) => void;
  accent: string;
  loading?: boolean;
}) {
  return (
    <div className="dls" style={{ borderColor: accent }}>
      <span className="dls__label" style={{ color: accent }}>
        {label}
      </span>
      <select value={driver} onChange={(e) => onDriver(e.target.value)} aria-label={`${label} driver`}>
        {drivers.map((d) => (
          <option key={d.abbreviation} value={d.abbreviation}>
            {d.abbreviation}
            {d.team_name ? ` · ${d.team_name}` : ""}
          </option>
        ))}
      </select>
      <select
        value={lap ?? ""}
        onChange={(e) => onLap(e.target.value ? Number(e.target.value) : null)}
        aria-label={`${label} lap`}
        disabled={loading}
      >
        <option value="">Fastest{fastest ? ` (L${fastest})` : ""}</option>
        {laps
          .filter((l) => l.lap_time != null)
          .map((l) => (
            <option key={l.lap_number} value={l.lap_number}>
              L{l.lap_number} · {fmtLapTime(l.lap_time)}
              {l.lap_number === fastest ? " · FL" : ""}
            </option>
          ))}
      </select>
    </div>
  );
}
