// Small formatting + domain helpers shared across views.

/** Seconds → "m:ss.mmm" (lap-time style). */
export function fmtLapTime(seconds: number | null | undefined): string {
  if (seconds == null || !isFinite(seconds)) return "—";
  const m = Math.floor(seconds / 60);
  const s = seconds - m * 60;
  return m > 0 ? `${m}:${s.toFixed(3).padStart(6, "0")}` : `${s.toFixed(3)}`;
}

/** Seconds → "+1.234" / "-0.456" delta string. */
export function fmtDelta(seconds: number | null | undefined, digits = 3): string {
  if (seconds == null || !isFinite(seconds)) return "—";
  const sign = seconds > 0 ? "+" : seconds < 0 ? "" : "";
  return `${sign}${seconds.toFixed(digits)}`;
}

/** Total race seconds → "1h 23m 45.6s". */
export function fmtRaceTime(seconds: number | null | undefined): string {
  if (seconds == null || !isFinite(seconds)) return "—";
  const h = Math.floor(seconds / 3600);
  const m = Math.floor((seconds % 3600) / 60);
  const s = seconds % 60;
  if (h > 0) return `${h}h ${m}m ${s.toFixed(1)}s`;
  return `${m}m ${s.toFixed(1)}s`;
}

// Tyre-compound colours, tuned for Lapline's dark analytical surfaces.
export const COMPOUND_COLORS: Record<string, string> = {
  SOFT: "#e10600",
  MEDIUM: "#f5c400",
  HARD: "#d8dde4",
  INTERMEDIATE: "#2ecc71",
  WET: "#1e88e5",
  UNKNOWN: "#9aa7b8",
};

export function compoundColor(compound: string | null | undefined): string {
  if (!compound) return COMPOUND_COLORS.UNKNOWN;
  return COMPOUND_COLORS[compound.toUpperCase()] ?? COMPOUND_COLORS.UNKNOWN;
}

// Two clearly-distinct colours for the head-to-head driver pair. We prefer the
// teams' colours but guarantee contrast when both are on the same team.
export function driverColors(
  colorA: string | null | undefined,
  colorB: string | null | undefined,
): [string, string] {
  const a = colorA || "#d5001c";
  let b = colorB || "#0b5fff";
  if (a.toLowerCase() === b.toLowerCase()) b = "#0b5fff";
  return [a, b];
}

export function safeNumber(v: number | string | null | undefined): number | null {
  if (typeof v === "number" && isFinite(v)) return v;
  return null;
}
