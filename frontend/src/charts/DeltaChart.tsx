import { useMemo } from "react";
import type { Data, Layout } from "plotly.js";
import Plot, { baseConfig, chartLayout } from "./Plot";
import type { DeltaPoint } from "../api/types";

/**
 * Cumulative time delta along the lap (compare − reference). Above zero =
 * reference is ahead; below = compare is ahead. Shaded by sign.
 */
export function DeltaChart({
  delta,
  driverA,
  driverB,
  colorA,
  colorB,
}: {
  delta: DeltaPoint[];
  driverA: string;
  driverB: string;
  colorA: string;
  colorB: string;
}) {
  const { data, layout } = useMemo(() => {
    const x = delta.map((d) => d.distance);
    const y = delta.map((d) => d.delta);
    const traces: Data[] = [
      {
        x,
        y,
        type: "scatter",
        mode: "lines",
        line: { color: "#0e1218", width: 2 },
        fill: "tozeroy",
        fillcolor: "rgba(0,113,227,0.10)",
        hovertemplate: "%{x:.0f} m<br>Δ %{y:.3f}s<extra></extra>",
        name: "Δ time",
        showlegend: false,
      } as Data,
    ];
    const layout: Partial<Layout> = {
      ...chartLayout,
      height: 220,
      margin: { l: 56, r: 16, t: 28, b: 40 },
      title: {
        text: `Cumulative Δ — above 0: ${driverA} ahead · below 0: ${driverB} ahead`,
        font: { size: 12, color: "#6e6e73" },
        x: 0,
      },
      xaxis: { ...chartLayout.xaxis, title: { text: "Distance (m)" } },
      yaxis: { ...chartLayout.yaxis, title: { text: "Δ (s)" }, zeroline: true, zerolinecolor: "#c7c7cc" },
      shapes: [
        { type: "line", x0: Math.min(...x), x1: Math.max(...x), y0: 0, y1: 0, line: { color: "#c7c7cc", width: 1, dash: "dot" } },
      ],
    };
    return { data: traces, layout };
    // colorA/colorB reserved for future per-sign shading
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [delta, driverA, driverB, colorA, colorB]);

  return (
    <Plot data={data} layout={layout} config={baseConfig} style={{ width: "100%" }} useResizeHandler />
  );
}
