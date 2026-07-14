import { useEffect, useState } from "react";
import { api, ApiError } from "../api/client";
import type { HealthResponse } from "../api/types";

const POLL_MS = 60_000;

export function useHealth(enabled = true) {
  const [data, setData] = useState<HealthResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(enabled);

  useEffect(() => {
    if (!enabled) return;
    let cancelled = false;
    const controller = new AbortController();

    async function poll() {
      try {
        const h = await api.health(controller.signal);
        if (!cancelled) {
          setData(h);
          setError(null);
          setLoading(false);
        }
      } catch (e) {
        if (cancelled || controller.signal.aborted) return;
        setError(e instanceof ApiError ? e.message : "API unreachable");
        setLoading(false);
      }
    }

    poll();
    const id = window.setInterval(poll, POLL_MS);
    return () => {
      cancelled = true;
      controller.abort();
      window.clearInterval(id);
    };
  }, [enabled]);

  return { data, error, loading };
}
