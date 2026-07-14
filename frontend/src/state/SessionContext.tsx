import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { useSearchParams } from "react-router-dom";

export interface SessionSelection {
  year: number | null;
  event: string | null;
  code: string | null;
}

interface SessionContextValue extends SessionSelection {
  setYear: (year: number | null) => void;
  setEvent: (event: string | null) => void;
  setCode: (code: string | null) => void;
  isComplete: boolean;
}

const SessionContext = createContext<SessionContextValue | null>(null);

function readInitial(params: URLSearchParams): SessionSelection {
  const y = params.get("year");
  const year = y && /^\d{4}$/.test(y) ? Number(y) : null;
  return {
    year,
    event: params.get("event"),
    code: params.get("session"),
  };
}

export function SessionProvider({ children }: { children: ReactNode }) {
  const [searchParams, setSearchParams] = useSearchParams();
  const initial = readInitial(searchParams);
  const [year, setYearRaw] = useState<number | null>(initial.year);
  const [event, setEventRaw] = useState<string | null>(initial.event);
  const [code, setCodeRaw] = useState<string | null>(initial.code);

  const setYear = useCallback((y: number | null) => {
    setYearRaw(y);
    setEventRaw(null);
    setCodeRaw(null);
  }, []);

  const setEvent = useCallback((e: string | null) => {
    setEventRaw(e);
    setCodeRaw(null);
  }, []);

  const setCode = useCallback((c: string | null) => {
    setCodeRaw(c);
  }, []);

  // Keep the URL shareable / bookmarkable without fighting the router.
  useEffect(() => {
    const next = new URLSearchParams(searchParams);
    const keys = ["year", "event", "session"] as const;
    for (const k of keys) next.delete(k);
    if (year != null) next.set("year", String(year));
    if (event) next.set("event", event);
    if (code) next.set("session", code);
    if (next.toString() !== searchParams.toString()) {
      setSearchParams(next, { replace: true });
    }
  }, [year, event, code, searchParams, setSearchParams]);

  const value = useMemo<SessionContextValue>(
    () => ({
      year,
      event,
      code,
      setYear,
      setEvent,
      setCode,
      isComplete: year != null && !!event && !!code,
    }),
    [year, event, code, setYear, setEvent, setCode],
  );

  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}

export function useSession(): SessionContextValue {
  const ctx = useContext(SessionContext);
  if (!ctx) throw new Error("useSession must be used within SessionProvider");
  return ctx;
}
