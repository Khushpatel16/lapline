import { useMemo } from "react";
import type { Data } from "plotly.js";
import Plot, { baseConfig, chartLayout } from "./Plot";
import type { TrackSegment } from "../api/types";

/**
 * The signature visual. The circuit outline is reconstructed from FastF1 X/Y
 * position telemetry (reference lap), and each minisector is drawn in the colour
 * of whichever driver was faster through it. Hover shows the per-minisector
 * time delta.
 */
export function TrackDominanceMap({
  segments,
  driverA,
  driverB,
  colorA,
  colorB,
}: {
  segments: TrackSegment[];
  driverA: string;
  driverB: string;
  colorA: string;
  colorB: string;
}) {
  const { traces, layout } = useMemo(() => {
    const segTraces: Data[] = segments.map((seg) => {
      const isA = seg.winner === driverA;
      return {
        x: seg.points.map((p) => p[0]),
        y: seg.points.map((p) => p[1]),
        mode: "lines",
        type: "scatter",
        line: { color: isA ? colorA : colorB, width: 7 },
        hoverinfo: "text",
        text: `Minisector ${seg.index + 1}<br>Faster: ${seg.winner}<br>Δ ${Math.abs(
          seg.delta,
        ).toFixed(3)}s`,
        showlegend: false,
      } as Data;
    });

    // Legend proxies (two entries instead of one-per-segment).
    const legend: Data[] = [
      legendProxy(driverA, colorA),
      legendProxy(driverB, colorB),
    ];

    const xs = segments.flatMap((s) => s.points.map((p) => p[0]));
    const ys = segments.flatMap((s) => s.points.map((p) => p[1]));
    const pad = 0.05;
    const xr: [number, number] = [Math.min(...xs), Math.max(...xs)];
    const yr: [number, number] = [Math.min(...ys), Math.max(...ys)];
    const xpad = (xr[1] - xr[0]) * pad;
    const ypad = (yr[1] - yr[0]) * pad;

    return {
      traces: [...segTraces, ...legend],
      layout: {
        ...chartLayout,
        margin: { l: 10, r: 10, t: 10, b: 30 },
        hovermode: "closest" as const,
        xaxis: {
          visible: false,
          range: [xr[0] - xpad, xr[1] + xpad],
        },
        yaxis: {
          visible: false,
          scaleanchor: "x" as const,
          scaleratio: 1,
          range: [yr[0] - ypad, yr[1] + ypad],
        },
        legend: { orientation: "h" as const, y: 0, bgcolor: "rgba(0,0,0,0)" },
      },
    };
  }, [segments, driverA, driverB, colorA, colorB]);

  if (segments.length === 0) return null;

  return (
    <Plot
      data={traces}
      layout={layout}
      config={baseConfig}
      style={{ width: "100%", height: "100%" }}
      useResizeHandler
    />
  );
}

function legendProxy(name: string, color: string): Data {
  return {
    x: [null],
    y: [null],
    mode: "lines",
    type: "scatter",
    line: { color, width: 7 },
    name,
    showlegend: true,
    hoverinfo: "skip",
  } as Data;
}
