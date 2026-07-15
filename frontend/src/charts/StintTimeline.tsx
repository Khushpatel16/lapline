import { useMemo } from "react";
import type { Data, Layout } from "plotly.js";
import Plot, { baseConfig, chartLayout } from "./Plot";
import type { StintInfo } from "../api/types";
import { compoundColor } from "../lib/format";

/**
 * Per-driver stint timeline (a strategy "gantt"). One horizontal bar per stint,
 * positioned by lap range and coloured by compound. Drivers are ordered by their
 * finishing-ish order (best average pace first as a proxy).
 */
export function StintTimeline({ stints, totalLaps }: { stints: StintInfo[]; totalLaps: number | null }) {
  const { data, layout, height } = useMemo(() => {
    const drivers = Array.from(new Set(stints.map((s) => s.driver)));
    // Order drivers by their earliest stint's best average pace (rough order).
    const driverScore = new Map<string, number>();
    drivers.forEach((d) => {
      const times = stints.filter((s) => s.driver === d && s.avg_lap_time).map((s) => s.avg_lap_time!);
      driverScore.set(d, times.length ? Math.min(...times) : Infinity);
    });
    const ordered = [...drivers].sort((a, b) => driverScore.get(a)! - driverScore.get(b)!);

    const compounds = Array.from(new Set(stints.map((s) => s.compound)));
    const traces: Data[] = compounds.map((comp) => {
      const rows = stints.filter((s) => s.compound === comp);
      return {
        type: "bar",
        orientation: "h",
        name: comp,
        y: rows.map((s) => s.driver),
        x: rows.map((s) => s.lap_count),
        base: rows.map((s) => s.start_lap - 1),
        marker: { color: compoundColor(comp), line: { color: "#ffffff", width: 1.5 } },
        text: rows.map((s) => `${comp[0]}${s.lap_count}`),
        textposition: "inside",
        insidetextanchor: "middle",
        textfont: { size: 10, color: "#151a22" },
        hovertemplate: rows.map(
          (s) =>
            `${s.driver} · ${comp}<br>Laps ${s.start_lap}-${s.end_lap} (${s.lap_count})` +
            (s.avg_lap_time ? `<br>Avg ${s.avg_lap_time.toFixed(3)}s` : "") +
            "<extra></extra>",
        ),
      } as Data;
    });

    const height = Math.max(260, ordered.length * 24 + 80);
    const layout: Partial<Layout> = {
      ...chartLayout,
      height,
      barmode: "stack",
      bargap: 0.25,
      xaxis: {
        ...chartLayout.xaxis,
        title: { text: "Lap" },
        range: [0, (totalLaps ?? Math.max(...stints.map((s) => s.end_lap), 1)) + 1],
      },
      yaxis: {
        ...chartLayout.yaxis,
        categoryorder: "array",
        categoryarray: [...ordered].reverse(),
        automargin: true,
      },
      legend: { orientation: "h", y: 1.04, bgcolor: "rgba(0,0,0,0)" },
    };
    return { data: traces, layout, height };
  }, [stints, totalLaps]);

  return (
    <Plot
      data={data}
      layout={layout}
      config={baseConfig}
      style={{ width: "100%", height }}
      useResizeHandler
    />
  );
}
