import { useMemo } from "react";
import type { Data, Layout } from "plotly.js";
import Plot, { baseConfig, chartLayout } from "./Plot";
import type { StrategyResult } from "../api/types";

const PALETTE = ["#d5001c", "#0b5fff", "#1b7a45", "#b45309", "#0e1218", "#6b7585"];

/**
 * Overlaid finishing-time distributions from the Monte Carlo sim. Each strategy
 * is a translucent histogram; the fastest mean is highlighted. X is relative to
 * the fastest strategy's mean so small differences are legible.
 */
export function StrategyDistribution({ results }: { results: StrategyResult[] }) {
  const { data, layout } = useMemo(() => {
    if (results.length === 0) return { data: [] as Data[], layout: {} as Partial<Layout> };
    const ref = Math.min(...results.map((r) => r.mean_time));
    const traces: Data[] = results.map((r, i) => {
      const color = PALETTE[i % PALETTE.length];
      const centers = r.histogram.map((b) => (b.edge_low + b.edge_high) / 2 - ref);
      return {
        type: "bar",
        x: centers,
        y: r.histogram.map((b) => b.count),
        name: r.name,
        marker: { color, opacity: 0.45 },
        hovertemplate: `${r.name}<br>+%{x:.1f}s · %{y} runs<extra></extra>`,
      } as Data;
    });

    const layout: Partial<Layout> = {
      ...chartLayout,
      height: 360,
      barmode: "overlay",
      xaxis: { ...chartLayout.xaxis, title: { text: "Race time relative to fastest (s)" } },
      yaxis: { ...chartLayout.yaxis, title: { text: "Monte Carlo runs" } },
      legend: { orientation: "h", y: 1.12, bgcolor: "rgba(0,0,0,0)" },
      shapes: results.map((r, i) => ({
        type: "line" as const,
        x0: r.mean_time - ref,
        x1: r.mean_time - ref,
        yref: "paper" as const,
        y0: 0,
        y1: 1,
        line: { color: PALETTE[i % PALETTE.length], width: 1.5, dash: "dash" as const },
      })),
    };
    return { data: traces, layout };
  }, [results]);

  if (results.length === 0) return null;
  return (
    <Plot data={data} layout={layout} config={baseConfig} style={{ width: "100%" }} useResizeHandler />
  );
}

export { PALETTE };
