import { useMemo } from "react";
import type { Data, Layout } from "plotly.js";
import Plot, { baseConfig, chartLayout } from "./Plot";
import type { TelemetryChannels } from "../api/types";

interface Channel {
  key: keyof TelemetryChannels;
  label: string;
  transform?: (v: number) => number;
}

// Top-to-bottom stacked panels sharing the distance axis.
const CHANNELS: Channel[] = [
  { key: "speed", label: "Speed (km/h)" },
  { key: "throttle", label: "Throttle (%)" },
  { key: "brake", label: "Brake", transform: (v) => (v > 0 ? 1 : 0) },
  { key: "gear", label: "Gear" },
];

export function TelemetryChart({
  reference,
  compare,
  driverA,
  driverB,
  colorA,
  colorB,
}: {
  reference: TelemetryChannels;
  compare: TelemetryChannels;
  driverA: string;
  driverB: string;
  colorA: string;
  colorB: string;
}) {
  const { data, layout } = useMemo(() => {
    const n = CHANNELS.length + 1; // + DRS panel
    const gap = 0.06;
    const panelH = (1 - gap * (n - 1)) / n;
    // Panel i (0=top) → y-domain.
    const domain = (i: number): [number, number] => {
      const top = 1 - i * (panelH + gap);
      return [Math.max(0, top - panelH), top];
    };

    // Cast to a literal AxisName so both trace.yaxis and layout anchor typecheck;
    // the runtime value is the real axis id (e.g. "y5").
    const axisName = (i: number) => (i === 0 ? "y" : `y${i + 1}`) as "y";
    const traces: Data[] = [];

    const addChannel = (ch: Channel, i: number) => {
      const yaxis = axisName(i);
      [
        { tel: reference, drv: driverA, color: colorA },
        { tel: compare, drv: driverB, color: colorB },
      ].forEach(({ tel, drv, color }) => {
        const raw = tel[ch.key] as number[];
        traces.push({
          x: tel.distance,
          y: ch.transform ? raw.map(ch.transform) : raw,
          type: "scatter",
          mode: "lines",
          name: drv,
          legendgroup: drv,
          showlegend: i === 0,
          line: { color, width: 1.6, shape: ch.key === "gear" ? "hv" : "linear" },
          yaxis,
          xaxis: "x",
          hovertemplate: `%{y}<extra>${drv}</extra>`,
        } as Data);
      });
    };

    CHANNELS.forEach((ch, i) => addChannel(ch, i));

    // DRS panel (bottom): active = 1, else 0, drawn as filled steps.
    const drsIdx = CHANNELS.length;
    const drsAxis = axisName(drsIdx);
    [
      { tel: reference, drv: driverA, color: colorA },
      { tel: compare, drv: driverB, color: colorB },
    ].forEach(({ tel, drv, color }) => {
      traces.push({
        x: tel.distance,
        y: tel.drs_active.map((a) => (a ? 1 : 0)),
        type: "scatter",
        mode: "lines",
        name: drv,
        legendgroup: drv,
        showlegend: false,
        line: { color, width: 1.4, shape: "hv" },
        fill: "tozeroy",
        fillcolor: color + "22",
        yaxis: drsAxis,
        xaxis: "x",
        hovertemplate: `DRS %{y}<extra>${drv}</extra>`,
      } as Data);
    });

    const layout: Partial<Layout> = {
      ...chartLayout,
      height: 560,
      hovermode: "x unified",
      margin: { l: 60, r: 16, t: 10, b: 40 },
      legend: { orientation: "h", y: 1.08, bgcolor: "rgba(0,0,0,0)" },
      xaxis: {
        ...chartLayout.xaxis,
        title: { text: "Distance (m)" },
        anchor: drsAxis,
      },
    };

    const labels = [...CHANNELS.map((c) => c.label), "DRS"];
    labels.forEach((label, i) => {
      const key = i === 0 ? "yaxis" : `yaxis${i + 1}`;
      (layout as Record<string, unknown>)[key] = {
        ...chartLayout.yaxis,
        domain: domain(i),
        title: { text: label, font: { size: 10 } },
        ...(label === "DRS" ? { range: [-0.1, 1.1], tickvals: [0, 1] } : {}),
      };
    });

    return { data: traces, layout };
  }, [reference, compare, driverA, driverB, colorA, colorB]);

  return (
    <Plot
      data={data}
      layout={layout}
      config={baseConfig}
      style={{ width: "100%" }}
      useResizeHandler
    />
  );
}
