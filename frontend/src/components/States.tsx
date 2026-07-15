import type { ReactNode } from "react";

export function Loading({ label = "Loading…" }: { label?: string }) {
  return (
    <div className="state state--loading" role="status" aria-live="polite">
      <span className="spinner" aria-hidden />
      <strong>Working</strong>
      <span>{label}</span>
      <div className="skeleton-stack" aria-hidden>
        <span className="skeleton skeleton--lg" />
        <span className="skeleton" />
        <span className="skeleton skeleton--sm" />
      </div>
    </div>
  );
}

export function ErrorState({
  message,
  onRetry,
  hint,
}: {
  message: string;
  onRetry?: () => void;
  hint?: string;
}) {
  return (
    <div className="state state--error" role="alert">
      <strong>Something went wrong</strong>
      <p className="state__msg">{message}</p>
      {hint && <p className="state__hint">{hint}</p>}
      {onRetry && (
        <button className="btn btn--primary" onClick={onRetry}>
          Retry
        </button>
      )}
    </div>
  );
}

export function EmptyState({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="state state--empty">
      <strong>{title}</strong>
      {children && <p className="state__hint">{children}</p>}
    </div>
  );
}

/** Wraps an async result with consistent loading/error/empty handling. */
export function AsyncBoundary<T>({
  loading,
  error,
  data,
  onRetry,
  emptyTitle = "Nothing to show",
  isEmpty,
  loadingLabel,
  errorHint,
  children,
}: {
  loading: boolean;
  error: string | null;
  data: T | null;
  onRetry?: () => void;
  emptyTitle?: string;
  isEmpty?: (data: T) => boolean;
  loadingLabel?: string;
  errorHint?: string;
  children: (data: T) => ReactNode;
}) {
  if (loading) return <Loading label={loadingLabel} />;
  if (error) return <ErrorState message={error} onRetry={onRetry} hint={errorHint} />;
  if (data == null) return <EmptyState title={emptyTitle} />;
  if (isEmpty && isEmpty(data)) return <EmptyState title={emptyTitle} />;
  return <>{children(data)}</>;
}
