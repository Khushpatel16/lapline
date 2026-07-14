import type {
  CompareResponse,
  DriverLaps,
  EventSummary,
  LiveSession,
  LiveSnapshot,
  GapHistoryPoint,
  LiveWhatIfRequest,
  LiveWhatIfResponse,
  SessionMeta,
  SessionResultsResponse,
  SessionSectorResponse,
  HealthResponse,
  SessionSummary,
  SimulationResponse,
  StintAnalysisResponse,
  StrategyModel,
  StrategyRequest,
  UndercutResponse,
  AdminOverview,
  AdminUser,
  AuthResponse,
  SavedWorkspace,
  User,
  WorkspacePayload,
} from "./types";

// In production set VITE_API_BASE_URL to the deployed backend (e.g.
// https://lapline-api.up.railway.app). In dev it's empty and Vite proxies /api.
export const API_BASE = import.meta.env.VITE_API_BASE_URL?.replace(/\/$/, "") ?? "";

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

let csrfToken = "";

export function setCsrfToken(token: string | null): void {
  csrfToken = token ?? "";
}

async function getJSON<T>(path: string, signal?: AbortSignal): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, { signal, credentials: "include" });
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (body?.detail) detail = body.detail;
    } catch {
      /* non-JSON error body */
    }
    throw new ApiError(detail, res.status);
  }
  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}

async function postJSON<T>(path: string, payload: unknown, signal?: AbortSignal): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...(csrfToken ? { "X-CSRF-Token": csrfToken } : {}),
    },
    body: JSON.stringify(payload),
    signal,
    credentials: "include",
  });
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (body?.detail) detail = body.detail;
    } catch {
      /* ignore */
    }
    throw new ApiError(detail, res.status);
  }
  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}

async function mutateJSON<T>(
  path: string,
  method: "PATCH" | "PUT" | "DELETE",
  payload?: unknown,
  signal?: AbortSignal,
): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    method,
    headers: {
      ...(payload !== undefined ? { "Content-Type": "application/json" } : {}),
      ...(csrfToken ? { "X-CSRF-Token": csrfToken } : {}),
    },
    ...(payload !== undefined ? { body: JSON.stringify(payload) } : {}),
    signal,
    credentials: "include",
  });
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (body?.detail) detail = body.detail;
    } catch {
      /* ignore */
    }
    throw new ApiError(detail, res.status);
  }
  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}

const enc = encodeURIComponent;

export const api = {
  health: (signal?: AbortSignal) => getJSON<HealthResponse>(`/api/health`, signal),

  seasons: (signal?: AbortSignal) => getJSON<number[]>(`/api/seasons`, signal),

  events: (year: number, signal?: AbortSignal) =>
    getJSON<EventSummary[]>(`/api/events?year=${year}`, signal),

  sessions: (year: number, event: string, signal?: AbortSignal) =>
    getJSON<SessionSummary[]>(`/api/events/${year}/${enc(event)}/sessions`, signal),

  sessionMeta: (year: number, event: string, code: string, signal?: AbortSignal) =>
    getJSON<SessionMeta>(`/api/session/${year}/${enc(event)}/${enc(code)}`, signal),

  sessionResults: (year: number, event: string, code: string, signal?: AbortSignal) =>
    getJSON<SessionResultsResponse>(
      `/api/session/${year}/${enc(event)}/${enc(code)}/results`,
      signal,
    ),

  sessionSectors: (year: number, event: string, code: string, signal?: AbortSignal) =>
    getJSON<SessionSectorResponse>(
      `/api/session/${year}/${enc(event)}/${enc(code)}/sectors`,
      signal,
    ),

  driverLaps: (year: number, event: string, code: string, driver: string, signal?: AbortSignal) =>
    getJSON<DriverLaps>(`/api/laps/${year}/${enc(event)}/${enc(code)}/${enc(driver)}`, signal),

  compare: (
    year: number,
    event: string,
    code: string,
    params: { driver_a: string; driver_b: string; lap_a?: number | null; lap_b?: number | null; minisectors?: number },
    signal?: AbortSignal,
  ) => {
    const q = new URLSearchParams({ driver_a: params.driver_a, driver_b: params.driver_b });
    if (params.lap_a != null) q.set("lap_a", String(params.lap_a));
    if (params.lap_b != null) q.set("lap_b", String(params.lap_b));
    if (params.minisectors != null) q.set("minisectors", String(params.minisectors));
    return getJSON<CompareResponse>(`/api/compare/${year}/${enc(event)}/${enc(code)}?${q}`, signal);
  },

  stints: (year: number, event: string, code: string, signal?: AbortSignal) =>
    getJSON<StintAnalysisResponse>(`/api/strategy/stints/${year}/${enc(event)}/${enc(code)}`, signal),

  undercut: (year: number, event: string, code: string, signal?: AbortSignal) =>
    getJSON<UndercutResponse>(`/api/strategy/undercut/${year}/${enc(event)}/${enc(code)}`, signal),

  strategyModel: (year: number, event: string, code: string, signal?: AbortSignal) =>
    getJSON<StrategyModel>(`/api/strategy/model/${year}/${enc(event)}/${enc(code)}`, signal),

  simulate: (req: StrategyRequest, signal?: AbortSignal) =>
    postJSON<SimulationResponse>(`/api/strategy/simulate`, req, signal),

  // Live (OpenF1)
  liveLatest: (signal?: AbortSignal) => getJSON<LiveSession | null>(`/api/live/latest`, signal),
  liveSessions: (year: number, signal?: AbortSignal) =>
    getJSON<LiveSession[]>(`/api/live/sessions?year=${year}`, signal),
  liveSnapshot: (sessionKey: number, signal?: AbortSignal) =>
    getJSON<LiveSnapshot>(`/api/live/snapshot/${sessionKey}`, signal),
  liveGapHistory: (sessionKey: number, signal?: AbortSignal) =>
    getJSON<GapHistoryPoint[]>(`/api/live/gap-history/${sessionKey}`, signal),
  liveWhatIf: (req: LiveWhatIfRequest, signal?: AbortSignal) =>
    postJSON<LiveWhatIfResponse>(`/api/live/what-if`, req, signal),

  // Accounts
  register: (payload: { email: string; password: string; display_name: string }, signal?: AbortSignal) =>
    postJSON<AuthResponse>(`/api/auth/register`, payload, signal),
  login: (payload: { email: string; password: string }, signal?: AbortSignal) =>
    postJSON<AuthResponse>(`/api/auth/login`, payload, signal),
  me: (signal?: AbortSignal) => getJSON<AuthResponse>(`/api/auth/me`, signal),
  logout: (signal?: AbortSignal) => postJSON<void>(`/api/auth/logout`, {}, signal),
  updateProfile: (
    payload: { display_name: string; favorite_driver: string | null },
    signal?: AbortSignal,
  ) => mutateJSON<User>(`/api/auth/me`, "PATCH", payload, signal),

  // Saved race workspaces
  workspaces: (signal?: AbortSignal) => getJSON<SavedWorkspace[]>(`/api/workspaces`, signal),
  saveWorkspace: (payload: WorkspacePayload, signal?: AbortSignal) =>
    postJSON<SavedWorkspace>(`/api/workspaces`, payload, signal),
  updateWorkspace: (id: number, payload: WorkspacePayload, signal?: AbortSignal) =>
    mutateJSON<SavedWorkspace>(`/api/workspaces/${id}`, "PUT", payload, signal),
  deleteWorkspace: (id: number, signal?: AbortSignal) =>
    mutateJSON<void>(`/api/workspaces/${id}`, "DELETE", undefined, signal),

  // Admin
  adminOverview: (signal?: AbortSignal) =>
    getJSON<AdminOverview>(`/api/admin/overview`, signal),
  adminUsers: (signal?: AbortSignal) => getJSON<AdminUser[]>(`/api/admin/users`, signal),
  adminUpdateUser: (
    id: number,
    payload: { role?: "user" | "admin"; disabled?: boolean },
    signal?: AbortSignal,
  ) => mutateJSON<AdminUser>(`/api/admin/users/${id}`, "PATCH", payload, signal),
};

// WebSocket URL for live streaming (falls back to deriving from API_BASE).
export function liveWsUrl(sessionKey: number): string {
  const base = API_BASE || window.location.origin;
  const url = new URL(base);
  url.protocol = url.protocol === "https:" ? "wss:" : "ws:";
  url.pathname = `/api/live/ws/${sessionKey}`;
  url.search = "";
  return url.toString();
}

export function liveSseUrl(sessionKey: number): string {
  const base = API_BASE || window.location.origin;
  const url = new URL(base);
  url.pathname = `/api/live/sse/${sessionKey}`;
  url.search = "";
  return url.toString();
}
