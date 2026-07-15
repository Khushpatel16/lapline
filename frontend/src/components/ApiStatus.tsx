import { useHealth } from "../hooks/useHealth";

export function ApiStatus() {
  const { data, error, loading } = useHealth();

  if (loading && !data) {
    return (
      <div className="api-status api-status--loading" aria-live="polite">
        <span className="api-status__dot" aria-hidden />
        Checking API…
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className="api-status api-status--down" aria-live="polite">
        <span className="api-status__dot" aria-hidden />
        API offline — start backend on :8000 or set <code>VITE_API_BASE_URL</code>
      </div>
    );
  }

  const ok = data.status === "ok" && data.cache_writable;
  return (
    <div
      className={`api-status ${ok ? "api-status--ok" : "api-status--warn"}`}
      aria-live="polite"
      title={`v${data.version} · cache ${data.response_cache_backend}`}
    >
      <span className="api-status__dot" aria-hidden />
      <span>
        API {data.status}
        {data.openf1_authenticated ? " · OpenF1 key" : ""}
        {data.prewarm_enabled ? " · pre-warm" : ""}
      </span>
    </div>
  );
}
