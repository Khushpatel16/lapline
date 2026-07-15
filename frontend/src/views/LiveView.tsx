import { useEffect, useMemo, useRef, useState, type CSSProperties } from "react";
import { api, liveSseUrl, liveWsUrl } from "../api/client";
import type {
  GapHistoryPoint,
  LiveDriverState,
  LiveInsight,
  LiveSession,
  LiveSnapshot,
  LiveWhatIfResponse,
} from "../api/types";
import { AsyncBoundary, EmptyState } from "../components/States";
import { useApi } from "../hooks/useApi";
import { compoundColor, safeNumber } from "../lib/format";
import { useAuth } from "../state/AuthContext";

type ConnectionState = "connecting" | "streaming" | "reconnecting" | "polling" | "stale" | "offline";

const MAX_HISTORY = 360;
const SYNC_OPTIONS = [0, 15, 30, 45, 60, 90];

export function LiveView() {
  const latest = useApi((signal) => api.liveLatest(signal), []);
  const [sessionKey, setSessionKey] = useState<number | null>(null);

  useEffect(() => {
    if (sessionKey == null && latest.data) setSessionKey(latest.data.session_key);
  }, [latest.data, sessionKey]);

  return (
    <div className="view decision-room">
      <AsyncBoundary
        loading={latest.loading}
        error={latest.error}
        data={latest.data}
        onRetry={latest.reload}
        loadingLabel="Opening the latest race state…"
        emptyTitle="No OpenF1 session is available"
      >
        {(session) => (
          <RaceCenter
            latestSession={session}
            sessionKey={sessionKey ?? session.session_key}
            onPickSession={setSessionKey}
          />
        )}
      </AsyncBoundary>
    </div>
  );
}

function RaceCenter({
  latestSession,
  sessionKey,
  onPickSession,
}: {
  latestSession: LiveSession;
  sessionKey: number;
  onPickSession: (key: number) => void;
}) {
  const [rawSnapshot, setRawSnapshot] = useState<LiveSnapshot | null>(null);
  const [connection, setConnection] = useState<ConnectionState>("connecting");
  const [delay, setDelay] = useState(() => Number(window.localStorage.getItem("lapline.broadcastDelay") ?? 0));
  const [selectedDriver, setSelectedDriver] = useState<number | null>(null);
  const [focusMode, setFocusMode] = useState(false);
  const bufferRef = useRef<{ receivedAt: number; snapshot: LiveSnapshot }[]>([]);
  const historyRef = useRef<Map<number, { t: number; gap: number }[]>>(new Map());
  const replayHistorySessionRef = useRef<number | null>(null);
  const lastReceivedRef = useRef(0);
  const [clock, setClock] = useState(() => Date.now());

  useEffect(() => {
    window.localStorage.setItem("lapline.broadcastDelay", String(delay));
  }, [delay]);

  useEffect(() => {
    historyRef.current = new Map();
    replayHistorySessionRef.current = null;
    bufferRef.current = [];
    setRawSnapshot(null);
    setConnection("connecting");
    setSelectedDriver(null);

    let websocket: WebSocket | null = null;
    let eventSource: EventSource | null = null;
    let pollTimer: number | null = null;
    let reconnectTimer: number | null = null;
    let closed = false;
    let attempts = 0;
    let pollingInFlight = false;

    const ingest = (snapshot: LiveSnapshot) => {
      if (closed || !snapshot?.drivers) return;
      const receivedAt = Date.now();
      lastReceivedRef.current = receivedAt;
      setRawSnapshot(snapshot);
      setConnection((current) => current === "polling" ? "polling" : "streaming");
      bufferRef.current.push({ receivedAt, snapshot });
      if (bufferRef.current.length > 120) bufferRef.current.shift();

      const timestamp = Date.parse(snapshot.source_timestamp ?? snapshot.timestamp) / 1000;
      snapshot.drivers.forEach((driver) => {
        const gap = safeNumber(driver.gap_to_leader);
        if (gap == null) return;
        const points = historyRef.current.get(driver.driver_number) ?? [];
        if (points[points.length - 1]?.t !== timestamp) points.push({ t: timestamp, gap });
        if (points.length > MAX_HISTORY) points.shift();
        historyRef.current.set(driver.driver_number, points);
      });
    };

    const fetchOnce = async () => {
      if (pollingInFlight || closed) return;
      pollingInFlight = true;
      try {
        ingest(await api.liveSnapshot(sessionKey));
      } catch {
        if (!closed) setConnection("offline");
      } finally {
        pollingInFlight = false;
      }
    };

    const startPolling = () => {
      if (closed || pollTimer != null) return;
      eventSource?.close();
      setConnection("polling");
      void fetchOnce();
      pollTimer = window.setInterval(fetchOnce, 5000);
    };

    const startSse = () => {
      if (closed) return;
      try {
        eventSource = new EventSource(liveSseUrl(sessionKey), { withCredentials: true });
        eventSource.onmessage = (event) => {
          try {
            const payload = JSON.parse(event.data) as LiveSnapshot & { error?: string };
            if (!payload.error) ingest(payload);
          } catch {
            /* malformed upstream event */
          }
        };
        eventSource.onerror = () => {
          eventSource?.close();
          startPolling();
        };
      } catch {
        startPolling();
      }
    };

    const connect = () => {
      if (closed) return;
      try {
        websocket = new WebSocket(liveWsUrl(sessionKey));
        websocket.onopen = () => {
          if (!closed) setConnection("connecting");
        };
        websocket.onmessage = (event) => {
          try {
            const payload = JSON.parse(event.data) as LiveSnapshot & { error?: string };
            if (!payload.error) {
              attempts = 0;
              ingest(payload);
            }
          } catch {
            /* malformed frame */
          }
        };
        websocket.onclose = () => {
          if (closed) return;
          attempts += 1;
          if (attempts <= 2) {
            setConnection("reconnecting");
            reconnectTimer = window.setTimeout(connect, Math.min(1200 * 2 ** attempts, 6000));
          } else {
            startSse();
          }
        };
      } catch {
        startSse();
      }
    };

    void fetchOnce();
    connect();

    return () => {
      closed = true;
      websocket?.close();
      eventSource?.close();
      if (pollTimer != null) window.clearInterval(pollTimer);
      if (reconnectTimer != null) window.clearTimeout(reconnectTimer);
    };
  }, [sessionKey]);

  useEffect(() => {
    if (rawSnapshot?.phase !== "replay" || replayHistorySessionRef.current === sessionKey) return;
    replayHistorySessionRef.current = sessionKey;
    const controller = new AbortController();

    void api.liveGapHistory(sessionKey, controller.signal)
      .then((rows) => {
        if (controller.signal.aborted) return;
        historyRef.current = groupGapHistory(rows);
        setClock(Date.now());
      })
      .catch(() => {
        // The current snapshot remains fully usable when history is unavailable.
      });

    return () => controller.abort();
  }, [rawSnapshot?.phase, sessionKey]);

  useEffect(() => {
    const timer = window.setInterval(() => {
      const now = Date.now();
      setClock(now);
      if (lastReceivedRef.current && now - lastReceivedRef.current > 14_000) {
        setConnection((current) => current === "offline" ? current : "stale");
      }
    }, 1000);
    return () => window.clearInterval(timer);
  }, []);

  const snapshot = useMemo<LiveSnapshot | null>(() => {
    if (!rawSnapshot || delay === 0) return rawSnapshot;
    const target = clock - delay * 1000;
    const buffered = bufferRef.current.filter((entry) => entry.receivedAt <= target);
    return buffered[buffered.length - 1]?.snapshot ?? bufferRef.current[0]?.snapshot ?? rawSnapshot;
  }, [rawSnapshot, delay, clock]);

  useEffect(() => {
    if (selectedDriver == null && snapshot?.drivers.length) {
      setSelectedDriver(snapshot.drivers[0].driver_number);
    }
  }, [snapshot, selectedDriver]);

  if (!snapshot?.drivers.length) {
    return (
      <>
        <RaceHeader
          session={latestSession}
          sessionKey={sessionKey}
          onPick={onPickSession}
          connection={connection}
          delay={delay}
          onDelay={setDelay}
          snapshot={snapshot}
          focusMode={focusMode}
          onFocusMode={setFocusMode}
        />
        <EmptyState title="Waiting for timing data">
          This session may not contain car data yet, or the free OpenF1 feed may be delayed.
          Lapline will keep retrying automatically.
        </EmptyState>
      </>
    );
  }

  const focused = snapshot.drivers.find((driver) => driver.driver_number === selectedDriver) ?? snapshot.drivers[0];
  const topInsight = snapshot.intelligence?.insights[0] ?? null;

  if (focusMode) {
    return (
      <ZeroGlanceMode
        snapshot={snapshot}
        insight={topInsight}
        driver={focused}
        onExit={() => setFocusMode(false)}
        delay={delay}
      />
    );
  }

  return (
    <>
      <RaceHeader
        session={latestSession}
        sessionKey={sessionKey}
        onPick={onPickSession}
        connection={connection}
        delay={delay}
        onDelay={setDelay}
        snapshot={snapshot}
        focusMode={focusMode}
        onFocusMode={setFocusMode}
      />

      {snapshot.race_control && (
        <div className={`race-control-banner race-control-banner--${snapshot.phase}`}>
          <span>{snapshot.race_control.flag ?? snapshot.race_control.category ?? "Race control"}</span>
          <strong>{snapshot.race_control.message}</strong>
          {snapshot.race_control.lap_number && <small>Lap {snapshot.race_control.lap_number}</small>}
        </div>
      )}

      <section className="command-grid">
        <div className="command-grid__tower">
          <TimingTower
            drivers={snapshot.drivers}
            phase={snapshot.phase}
            selected={focused.driver_number}
            onSelect={setSelectedDriver}
          />
        </div>
        <div className="command-grid__intel">
          <DecisionFeed snapshot={snapshot} />
        </div>
        <div className="command-grid__focus">
          <DriverFocus
            sessionKey={sessionKey}
            driver={focused}
            field={snapshot.drivers}
            snapshot={snapshot}
          />
        </div>
        <div className="command-grid__map">
          <FieldMap snapshot={snapshot} />
        </div>
        <div className="command-grid__trace">
          <GapTrace history={historyRef.current} drivers={snapshot.drivers} phase={snapshot.phase} />
        </div>
      </section>
    </>
  );
}

function RaceHeader({
  session,
  sessionKey,
  onPick,
  connection,
  delay,
  onDelay,
  snapshot,
  onFocusMode,
}: {
  session: LiveSession;
  sessionKey: number;
  onPick: (key: number) => void;
  connection: ConnectionState;
  delay: number;
  onDelay: (delay: number) => void;
  snapshot: LiveSnapshot | null;
  focusMode: boolean;
  onFocusMode: (enabled: boolean) => void;
}) {
  const year = session.year ?? new Date().getFullYear();
  const sessions = useApi((signal) => api.liveSessions(year, signal), [year]);
  const current = sessions.data?.find((item) => item.session_key === sessionKey) ?? session;
  const sourceAge = snapshot?.source_timestamp
    ? Math.max(0, Math.round((Date.now() - Date.parse(snapshot.source_timestamp)) / 1000))
    : null;
  const phase = snapshot?.phase;
  const contextLabel =
    phase === "upcoming"
      ? "Session briefing"
      : phase === "replay"
      ? "Recorded race state"
      : "Live decision room";
  const sourceLabel =
    phase === "upcoming"
      ? "Timing has not started"
      : phase === "replay" && snapshot?.source_timestamp
      ? `Recorded ${formatSourceTime(snapshot.source_timestamp)}`
      : sourceAge == null
      ? "Source age unknown"
      : `Source ${formatAge(sourceAge)} behind`;

  return (
    <section className="race-state">
      <div className="race-state__identity">
        <span className="kicker">{contextLabel}</span>
        <div>
          <h1>{current.country_name ?? current.location ?? "Formula racing"}</h1>
          <span>{current.session_name}</span>
        </div>
      </div>
      <div className="race-state__metric">
        <span>Lap</span>
        <strong>{snapshot?.lap_number ?? "—"}</strong>
      </div>
      <div className="race-state__metric">
        <span>Phase</span>
        <strong>{formatPhase(snapshot?.phase)}</strong>
      </div>
      <div className="race-state__connection">
        <span className={`freshness freshness--${connection}`}><i />{connection}</span>
        <small>{sourceLabel}</small>
      </div>
      <label className="race-control">
        <span>Session</span>
        <select value={sessionKey} onChange={(event) => onPick(Number(event.target.value))}>
          {(sessions.data ?? []).map((item) => (
            <option key={item.session_key} value={item.session_key}>
              {item.country_name ?? item.location} · {item.session_name}
            </option>
          ))}
          {!sessions.data?.some((item) => item.session_key === sessionKey) && (
            <option value={sessionKey}>{current.session_name}</option>
          )}
        </select>
      </label>
      <label className="race-control">
        <span>Broadcast sync</span>
        <select value={delay} onChange={(event) => onDelay(Number(event.target.value))}>
          {SYNC_OPTIONS.map((seconds) => <option value={seconds} key={seconds}>{seconds ? `${seconds}s delay` : "Real time"}</option>)}
        </select>
      </label>
      <button
        className="zero-glance-button"
        type="button"
        disabled={phase === "upcoming"}
        onClick={() => onFocusMode(true)}
      >
        <span aria-hidden>◉</span>
        {phase === "upcoming" ? "Await timing" : "Zero-glance mode"}
      </button>
    </section>
  );
}

function TimingTower({
  drivers,
  phase,
  selected,
  onSelect,
}: {
  drivers: LiveDriverState[];
  phase: string;
  selected: number;
  onSelect: (driver: number) => void;
}) {
  return (
    <section className="command-panel timing-panel">
      <header>
        <div>
          <span className="kicker">{phase === "upcoming" ? "Entry list" : "Field state"}</span>
          <h2>{phase === "upcoming" ? "Driver roster" : "Timing tower"}</h2>
        </div>
        <span>{drivers.length} cars</span>
      </header>
      <div className="timing-list" role="listbox" aria-label="Choose a driver">
        {drivers.map((driver) => (
          <button
            type="button"
            role="option"
            aria-selected={driver.driver_number === selected}
            onClick={() => onSelect(driver.driver_number)}
            className={driver.driver_number === selected ? "timing-row timing-row--selected" : "timing-row"}
            key={driver.driver_number}
          >
            <span className="timing-row__position">{driver.position ?? "—"}</span>
            <span className="timing-row__team" style={{ background: driver.team_color ?? "#667085" }} />
            <span className="timing-row__driver">
              <strong>{driver.abbreviation ?? driver.driver_number}</strong>
              <small>{driver.team_name ?? "Unknown team"}</small>
            </span>
            <span className={driver.position_change && driver.position_change > 0 ? "position-gain" : driver.position_change && driver.position_change < 0 ? "position-loss" : ""}>
              {driver.position_change ? `${driver.position_change > 0 ? "↑" : "↓"}${Math.abs(driver.position_change)}` : "—"}
            </span>
            <span className="timing-row__gap">{formatGap(driver.gap_to_leader)}</span>
            <span className="tyre-token" style={{ "--tyre": compoundColor(driver.compound ?? "") } as CSSProperties}>
              {driver.compound?.[0] ?? "?"}<small>{driver.tyre_age ?? "—"}</small>
            </span>
          </button>
        ))}
      </div>
    </section>
  );
}

function DecisionFeed({ snapshot }: { snapshot: LiveSnapshot }) {
  const { user } = useAuth();
  const [locked, setLocked] = useState<Set<string>>(new Set());
  const [message, setMessage] = useState<string | null>(null);
  const insights = snapshot.intelligence?.insights ?? [];

  async function lockCall(insight: LiveInsight) {
    if (!user) {
      setMessage("Sign in to lock a strategy call to your race ledger.");
      return;
    }
    try {
      await api.saveWorkspace({
        name: `Decision · ${insight.title}`,
        route: "/live",
        year: null,
        event: snapshot.session_name,
        session_code: String(snapshot.session_key),
        state: {
          type: "decision-call",
          insight,
          source_timestamp: snapshot.source_timestamp,
          captured_at: new Date().toISOString(),
          model_version: snapshot.intelligence?.model_version,
        },
      });
      setLocked((items) => new Set(items).add(insight.id));
      setMessage("Call locked with its timing state and model version.");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Could not lock this call.");
    }
  }

  return (
    <section className="command-panel intel-panel">
      <header>
        <div><span className="kicker">Explainable signal feed</span><h2>Decision windows</h2></div>
        <div className="intel-health">
          <span>{snapshot.intelligence?.data_quality ?? "limited"} data</span>
          <strong>{snapshot.intelligence?.battles_detected ?? 0} battles</strong>
        </div>
      </header>
      {message && <div className="intel-message" aria-live="polite">{message}</div>}
      {insights.length ? (
        <div className="insight-list">
          {insights.map((insight, index) => (
            <article className={`insight-card insight-card--${insight.severity}`} key={insight.id}>
              <div className="insight-card__rank">{String(index + 1).padStart(2, "0")}</div>
              <div className="insight-card__body">
                <div className="insight-card__meta">
                  <span>{insight.kind.replace("-", " ")}</span>
                  <strong>{insight.confidence}% confidence</strong>
                </div>
                <h3>{insight.title}</h3>
                <p>{insight.summary}</p>
                <div className="insight-card__evidence">
                  {insight.evidence.map((fact) => <span key={fact}>{fact}</span>)}
                </div>
                {insight.action && <p className="insight-card__action">{insight.action}</p>}
                <button
                  className="lock-call"
                  type="button"
                  disabled={locked.has(insight.id)}
                  onClick={() => void lockCall(insight)}
                >
                  {locked.has(insight.id) ? "Call locked ✓" : "Lock this call"}
                </button>
              </div>
            </article>
          ))}
        </div>
      ) : (
        <EmptyState title={snapshot.phase === "upcoming" ? "Timing has not started" : "No high-confidence window"}>
          {snapshot.phase === "upcoming"
            ? "The roster is loaded. Decision windows will begin when OpenF1 publishes timing."
            : "Lapline is monitoring intervals, tyre age, pit rejoin traffic, weather, and race control."}
        </EmptyState>
      )}
      <p className="model-disclaimer">{snapshot.intelligence?.disclaimer}</p>
    </section>
  );
}

function DriverFocus({
  sessionKey,
  driver,
  field,
  snapshot,
}: {
  sessionKey: number;
  driver: LiveDriverState;
  field: LiveDriverState[];
  snapshot: LiveSnapshot;
}) {
  const [pitInLaps, setPitInLaps] = useState(0);
  const [compound, setCompound] = useState(driver.compound ?? "MEDIUM");
  const [result, setResult] = useState<LiveWhatIfResponse | null>(null);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setResult(null);
    setCompound(driver.compound ?? "MEDIUM");
  }, [driver.driver_number, driver.compound]);

  async function run() {
    setRunning(true);
    setError(null);
    try {
      setResult(await api.liveWhatIf({
        session_key: sessionKey,
        driver_number: driver.driver_number,
        pit_in_laps: pitInLaps,
        compound,
        assumed_pit_loss: null,
      }));
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Scenario failed.");
    } finally {
      setRunning(false);
    }
  }

  const projection = snapshot.intelligence?.rejoin_projections.find((item) => item.driver_number === driver.driver_number);
  const canProject = projection?.projected_position != null;
  const rivals = projection?.rejoins_between
    .map((number) => field.find((candidate) => candidate.driver_number === number)?.abbreviation ?? String(number))
    .join(", ");

  return (
    <section className="command-panel driver-focus">
      <header>
        <div><span className="kicker">Focused driver</span><h2>{driver.full_name ?? driver.abbreviation ?? driver.driver_number}</h2></div>
        <span className="driver-number">#{driver.driver_number}</span>
      </header>
      <div className="driver-focus__stats">
        <Metric label="Position" value={`P${driver.position ?? "—"}`} />
        <Metric label="Interval" value={formatGap(driver.interval)} />
        <Metric label="Last lap" value={formatLapTime(driver.last_lap_time)} />
        <Metric label="Pit stops" value={String(driver.pit_stops)} />
      </div>
      <div className="rejoin-card">
        <span className="kicker">Pit-now projection</span>
        <div><strong>P{projection?.projected_position ?? "—"}</strong><span>projected rejoin</span></div>
        <dl>
          <div><dt>Traffic</dt><dd className={`risk risk--${projection?.traffic_risk ?? "high"}`}>{projection?.traffic_risk ?? "unknown"}</dd></div>
          <div><dt>Cars around rejoin</dt><dd>{canProject ? rivals || "Clear window" : "Insufficient timing"}</dd></div>
          <div><dt>Nominal loss</dt><dd>{projection?.pit_loss_seconds.toFixed(1) ?? "22.0"}s</dd></div>
        </dl>
      </div>
      <div className="what-if">
        <div><span className="kicker">Live branch</span><h3>What if they pit…</h3></div>
        <div className="what-if__controls">
          <label><span>Timing</span><select value={pitInLaps} onChange={(event) => setPitInLaps(Number(event.target.value))}>
            <option value={0}>Now</option>
            <option value={1}>Next lap</option>
            <option value={2}>In 2 laps</option>
            <option value={3}>In 3 laps</option>
            <option value={5}>In 5 laps</option>
          </select></label>
          <label><span>Compound</span><select value={compound} onChange={(event) => setCompound(event.target.value)}>
            {["SOFT", "MEDIUM", "HARD", "INTERMEDIATE", "WET"].map((item) => <option value={item} key={item}>{item}</option>)}
          </select></label>
          <button className="btn btn--primary" type="button" disabled={running || snapshot.phase === "upcoming"} onClick={() => void run()}>
            {snapshot.phase === "upcoming" ? "Timing required" : running ? "Branching…" : "Run branch"}
          </button>
        </div>
        {error && <p className="form-error">{error}</p>}
        {result && (
          <div className="what-if__result">
            <div><span>Projection</span><strong>P{result.projected_rejoin_position ?? "—"}</strong></div>
            <p>{result.verdict}</p>
            <span>{result.confidence}% confidence · {result.traffic_risk} traffic risk</span>
          </div>
        )}
      </div>
    </section>
  );
}

function FieldMap({ snapshot }: { snapshot: LiveSnapshot }) {
  const points = snapshot.drivers.filter((driver) => driver.x != null && driver.y != null);
  const view = useMemo(() => normalizePoints(points), [points]);
  const gapRows = snapshot.drivers
    .map((driver) => ({ driver, gap: safeNumber(driver.gap_to_leader) }))
    .filter((row): row is { driver: LiveDriverState; gap: number } => row.gap != null)
    .slice(0, 12);
  const maxGap = Math.max(...gapRows.map((row) => row.gap), 1);

  if (points.length < 5) {
    return (
      <section className="command-panel field-map field-spread">
        <header>
          <div><span className="kicker">Race spacing</span><h2>Field spread</h2></div>
          <span>{gapRows.length ? "gap to leader" : "awaiting intervals"}</span>
        </header>
        {gapRows.length ? (
          <div className="field-spread__rows">
            {gapRows.map(({ driver, gap }) => (
              <div className="field-spread__row" key={driver.driver_number}>
                <span>P{driver.position ?? "—"}</span>
                <strong>{driver.abbreviation ?? driver.driver_number}</strong>
                <div>
                  <i
                    style={{
                      width: `${Math.max(1.5, (gap / maxGap) * 100)}%`,
                      background: driver.team_color ?? "#98a2b3",
                    }}
                  />
                </div>
                <em>{gap === 0 ? "Leader" : `+${gap.toFixed(1)}s`}</em>
              </div>
            ))}
          </div>
        ) : (
          <div className="field-spread__empty">
            {snapshot.phase === "upcoming"
              ? "The field-spread view will open when the first intervals are published."
              : "No numeric interval data is available for this state."}
          </div>
        )}
      </section>
    );
  }

  return (
    <section className="command-panel field-map">
      <header><div><span className="kicker">Spatial context</span><h2>Field map</h2></div><span>{points.length ? "live position" : "order map"}</span></header>
      <div className="field-map__canvas">
        <div className="map-grid" />
        {view.map((point) => (
          <div
            className="car-marker"
            key={point.driver.driver_number}
            style={{
              left: `${point.x}%`,
              top: `${point.y}%`,
              "--team": point.driver.team_color ?? "#98a2b3",
            } as CSSProperties}
            title={`${point.driver.abbreviation} · P${point.driver.position}`}
          >
            <span>{point.driver.abbreviation ?? point.driver.driver_number}</span>
          </div>
        ))}
      </div>
    </section>
  );
}

function GapTrace({
  history,
  drivers,
  phase,
}: {
  history: Map<number, { t: number; gap: number }[]>;
  drivers: LiveDriverState[];
  phase: string;
}) {
  const top = drivers.filter((driver) => (driver.position ?? 99) <= 8);
  const allPoints = top.flatMap((driver) => history.get(driver.driver_number) ?? []);
  const minT = Math.min(...allPoints.map((point) => point.t), Infinity);
  const maxT = Math.max(...allPoints.map((point) => point.t), -Infinity);
  const maxGap = Math.max(...allPoints.map((point) => point.gap), 1);
  const hasTrace = Number.isFinite(minT) && maxT > minT;

  return (
    <section className="command-panel gap-trace">
      <header>
        <div><span className="kicker">Race shape</span><h2>Gap compression</h2></div>
        <span>Top eight · {phase === "replay" ? "session history" : "since opening"}</span>
      </header>
      {!hasTrace ? (
        <div className="gap-trace__empty">Collecting enough timing points to show the race shape…</div>
      ) : (
        <>
          <svg viewBox="0 0 1000 260" role="img" aria-label="Gap to leader trace for the top eight drivers">
            {[0, 1, 2, 3, 4].map((line) => <line key={line} x1="40" x2="980" y1={20 + line * 52} y2={20 + line * 52} className="trace-gridline" />)}
            {top.map((driver) => {
              const points = history.get(driver.driver_number) ?? [];
              const coords = points.map((point) => {
                const x = 40 + ((point.t - minT) / (maxT - minT)) * 940;
                const y = 20 + (point.gap / maxGap) * 208;
                return `${x},${y}`;
              }).join(" ");
              return <polyline key={driver.driver_number} points={coords} fill="none" stroke={driver.team_color ?? "#98a2b3"} strokeWidth="2.5" vectorEffect="non-scaling-stroke" />;
            })}
          </svg>
          <div className="gap-trace__legend">
            {top.map((driver) => <span key={driver.driver_number}><i style={{ background: driver.team_color ?? "#98a2b3" }} />{driver.abbreviation}</span>)}
          </div>
        </>
      )}
    </section>
  );
}

function ZeroGlanceMode({
  snapshot,
  insight,
  driver,
  onExit,
  delay,
}: {
  snapshot: LiveSnapshot;
  insight: LiveInsight | null;
  driver: LiveDriverState;
  onExit: () => void;
  delay: number;
}) {
  return (
    <section className={`zero-glance zero-glance--${insight?.severity ?? "info"}`}>
      <div className="zero-glance__top">
        <span><i /> {snapshot.phase} · {delay ? `${delay}s synced` : "real time"}</span>
        <button type="button" onClick={onExit}>Exit focus mode ×</button>
      </div>
      <div className="zero-glance__lap"><span>Lap</span><strong>{snapshot.lap_number ?? "—"}</strong></div>
      <div className="zero-glance__signal">
        <span>{insight?.kind.replace("-", " ") ?? "Monitoring"}</span>
        <h1>{insight?.title ?? "No urgent decision window"}</h1>
        <p>{insight?.summary ?? "Keep watching the race. Lapline will interrupt only when the state meaningfully changes."}</p>
      </div>
      <div className="zero-glance__driver">
        <span style={{ background: driver.team_color ?? "#98a2b3" }} />
        <strong>{driver.abbreviation}</strong>
        <em>P{driver.position ?? "—"}</em>
        <small>{formatGap(driver.interval)} interval · {driver.compound?.[0] ?? "?"}{driver.tyre_age ?? "—"}</small>
      </div>
      {insight && <div className="zero-glance__confidence">{insight.confidence}<span>% confidence</span></div>}
    </section>
  );
}

function Metric({ label, value }: { label: string; value: string }) {
  return <div className="focus-metric"><span>{label}</span><strong>{value}</strong></div>;
}

function normalizePoints(drivers: LiveDriverState[]) {
  const xs = drivers.map((driver) => driver.x as number);
  const ys = drivers.map((driver) => driver.y as number);
  const minX = Math.min(...xs);
  const maxX = Math.max(...xs);
  const minY = Math.min(...ys);
  const maxY = Math.max(...ys);
  const width = maxX - minX || 1;
  const height = maxY - minY || 1;
  return drivers.map((driver) => ({
    driver,
    x: 8 + (((driver.x as number) - minX) / width) * 84,
    y: 10 + (((driver.y as number) - minY) / height) * 78,
  }));
}

function groupGapHistory(rows: GapHistoryPoint[]) {
  const grouped = new Map<number, { t: number; gap: number }[]>();
  rows.forEach((row) => {
    if (row.gap_to_leader == null) return;
    const timestamp = Date.parse(row.timestamp) / 1000;
    if (!Number.isFinite(timestamp)) return;
    const points = grouped.get(row.driver_number) ?? [];
    points.push({ t: timestamp, gap: row.gap_to_leader });
    grouped.set(row.driver_number, points);
  });

  grouped.forEach((points, driver) => {
    if (points.length <= MAX_HISTORY) return;
    const stride = Math.ceil(points.length / MAX_HISTORY);
    const sampled = points.filter((_, index) => index % stride === 0);
    const last = points[points.length - 1];
    if (sampled[sampled.length - 1] !== last) sampled.push(last);
    grouped.set(driver, sampled);
  });
  return grouped;
}

function formatGap(value: number | string | null): string {
  if (value == null) return "—";
  if (typeof value === "string") return value;
  return value === 0 ? "Leader" : `+${value.toFixed(3)}`;
}

function formatLapTime(seconds: number | null): string {
  if (seconds == null) return "—";
  const minutes = Math.floor(seconds / 60);
  return `${minutes}:${(seconds % 60).toFixed(3).padStart(6, "0")}`;
}

function formatPhase(phase?: string): string {
  return (phase ?? "unknown").replace("-", " ");
}

function formatAge(seconds: number): string {
  if (seconds < 60) return `${seconds}s`;
  if (seconds < 3600) return `${Math.floor(seconds / 60)}m`;
  return `${Math.floor(seconds / 3600)}h`;
}

function formatSourceTime(value: string): string {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "source time unavailable";
  return date.toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}
