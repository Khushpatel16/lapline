import { useMemo } from "react";
import type { Data, Layout } from "plotly.js";
import Plot, { baseConfig, chartLayout } from "./Plot";
import type { CompoundDegradation } from "../api/types";
import { compoundColor } from "../lib/format";

/**
 * Lap time vs tyre age, per compound, with a fitted linear degradation trend.
 * The slope (s/lap) is the headline degradation figure shown in the legend.
 */
export function DegradationChart({ degradation }: { degradation: CompoundDegradation[] }) {
  const { data, layout } = useMemo(() => {
    const traces: Data[] = [];
    let maxAge = 1;
    degradation.forEach((c) => {
      const color = compoundColor(c.compound);
      traces.push({
        x: c.points.map((p) => p.tyre_life),
        y: c.points.map((p) => p.lap_time),
        mode: "markers",
        type: "scatter",
        name: `${c.compound}${c.slope != null ? ` (+${c.slope.toFixed(3)}s/lap)` : ""}`,
        marker: { color, size: 5, opacity: 0.55 },
        hovertemplate: `${c.compound}<br>Age %{x} · %{y:.3f}s<extra></extra>`,
        legendgroup: c.compound,
      } as Data);

      maxAge = Math.max(maxAge, ...c.points.map((p) => p.tyre_life));
      if (c.slope != null && c.intercept != null) {
        const xs = [0, Math.max(...c.points.map((p) => p.tyre_life), 1)];
        traces.push({
          x: xs,
          y: xs.map((x) => c.intercept! + c.slope! * x),
          mode: "lines",
          type: "scatter",
          line: { color, width: 2.5 },
          showlegend: false,
          legendgroup: c.compound,
          hoverinfo: "skip",
        } as Data);
      }
    });

    const layout: Partial<Layout> = {
      ...chartLayout,
      height: 380,
      xaxis: { ...chartLayout.xaxis, title: { text: "Tyre age (laps)" }, range: [0, maxAge + 1] },
      yaxis: { ...chartLayout.yaxis, title: { text: "Lap time (s)" } },
      legend: { orientation: "h", y: 1.12, bgcolor: "rgba(0,0,0,0)" },
    };
    return { data: traces, layout };
  }, [degradation]);

  return (
    <Plot data={data} layout={layout} config={baseConfig} style={{ width: "100%" }} useResizeHandler />
  );
}
