import { useEffect } from "react";
import { api } from "../api/client";
import { ShareLink } from "./ShareLink";
import { SaveWorkspaceButton } from "./SaveWorkspaceButton";
import { useApi } from "../hooks/useApi";
import { useSession } from "../state/SessionContext";

/**
 * Shared year → event → session selector. Cascading dropdowns: each level loads
 * once the parent is chosen. Selection is mirrored into the URL for sharing.
 */
export function SessionPicker({
  sessionFilter,
}: {
  sessionFilter?: (code: string) => boolean;
}) {
  const { year, event, code, setYear, setEvent, setCode } = useSession();

  const seasons = useApi((s) => api.seasons(s), []);
  const events = useApi((s) => api.events(year!, s), [year], year != null);
  const sessions = useApi(
    (s) => api.sessions(year!, event!, s),
    [year, event],
    year != null && !!event,
  );

  useEffect(() => {
    if (year == null && seasons.data && seasons.data.length > 0) {
      setYear(seasons.data[0]);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [seasons.data]);

  useEffect(() => {
    if (event == null && events.data && events.data.length > 0) {
      const today = new Date().toISOString().slice(0, 10);
      const completed = events.data.filter(
        (e) => e.f1_api_support && e.event_date && e.event_date <= today,
      );
      const pool = completed.length ? completed : events.data;
      const pick = pool[pool.length - 1];
      if (pick) setEvent(pick.event_name);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [events.data]);

  const sessionOptions = (sessions.data ?? []).filter((sn) =>
    sessionFilter ? sessionFilter(sn.code) : true,
  );

  useEffect(() => {
    if (code == null && sessionOptions.length > 0) {
      const prefer = ["Q", "R", "SQ", "S"];
      const chosen =
        prefer.map((c) => sessionOptions.find((s) => s.code === c)).find(Boolean) ??
        sessionOptions[0];
      if (chosen) setCode(chosen.code);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sessions.data]);

  // If a filter (e.g. race-only) makes the current code invalid, pick a valid one.
  useEffect(() => {
    if (code != null && sessionOptions.length > 0 && !sessionOptions.some((s) => s.code === code)) {
      const prefer = ["R", "S", "Q"];
      const chosen =
        prefer.map((c) => sessionOptions.find((s) => s.code === c)).find(Boolean) ??
        sessionOptions[0];
      if (chosen) setCode(chosen.code);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sessionOptions.map((s) => s.code).join(","), code]);

  return (
    <div className="picker" role="group" aria-label="Session selection">
      <label className="picker__field">
        <span>Season</span>
        <select
          value={year ?? ""}
          onChange={(e) => setYear(e.target.value ? Number(e.target.value) : null)}
          disabled={seasons.loading}
          aria-busy={seasons.loading}
        >
          <option value="">{seasons.loading ? "Loading…" : "Select year"}</option>
          {(seasons.data ?? []).map((y) => (
            <option key={y} value={y}>
              {y}
            </option>
          ))}
        </select>
      </label>

      <label className="picker__field">
        <span>Grand Prix</span>
        <select
          value={event ?? ""}
          onChange={(e) => setEvent(e.target.value || null)}
          disabled={year == null || events.loading}
          aria-busy={events.loading}
        >
          <option value="">
            {year == null ? "Pick a season" : events.loading ? "Loading…" : "Select event"}
          </option>
          {(events.data ?? []).map((ev) => (
            <option key={ev.round_number} value={ev.event_name}>
              R{ev.round_number} · {ev.event_name}
            </option>
          ))}
        </select>
      </label>

      <label className="picker__field">
        <span>Session</span>
        <select
          value={code ?? ""}
          onChange={(e) => setCode(e.target.value || null)}
          disabled={!event || sessions.loading}
          aria-busy={sessions.loading}
        >
          <option value="">
            {!event ? "Pick an event" : sessions.loading ? "Loading…" : "Select session"}
          </option>
          {sessionOptions.map((sn) => (
            <option key={sn.code} value={sn.code}>
              {sn.name}
            </option>
          ))}
        </select>
      </label>

      {events.error && <span className="picker__error">Failed to load events</span>}
      {sessions.error && <span className="picker__error">Failed to load sessions</span>}
      <ShareLink />
      <SaveWorkspaceButton />
    </div>
  );
}
