import createPlotlyComponent from "react-plotly.js/factory";
import Plotly from "plotly.js/dist/plotly-basic.min.js";
import type { Layout, Config } from "plotly.js";

// This project only uses cartesian scatter and bar traces. The basic bundle
// keeps maps, 3D, finance, and other unused Plotly modules off the network.
const Plot = createPlotlyComponent(Plotly);

export default Plot;

const CHART_FONT = "'IBM Plex Sans', 'Segoe UI', sans-serif";

/** Shared Lapline dark-console theme applied to every analytical chart. */
export const chartLayout: Partial<Layout> = {
  paper_bgcolor: "rgba(0,0,0,0)",
  plot_bgcolor: "rgba(0,0,0,0)",
  font: { color: "#d7dde2", family: CHART_FONT, size: 12 },
  margin: { l: 56, r: 20, t: 36, b: 44 },
  xaxis: {
    gridcolor: "rgba(255,255,255,0.08)",
    zerolinecolor: "rgba(255,255,255,0.14)",
    linecolor: "rgba(255,255,255,0.14)",
    tickfont: { color: "#7f8a94" },
  },
  yaxis: {
    gridcolor: "rgba(255,255,255,0.08)",
    zerolinecolor: "rgba(255,255,255,0.14)",
    linecolor: "rgba(255,255,255,0.14)",
    tickfont: { color: "#7f8a94" },
  },
  legend: { orientation: "h", y: -0.2, bgcolor: "rgba(0,0,0,0)" },
  hovermode: "x unified",
  hoverlabel: {
    bgcolor: "#10161d",
    bordercolor: "#2a3540",
    font: { color: "#f4f7f5", family: CHART_FONT },
  },
};

export const baseConfig: Partial<Config> = {
  displayModeBar: false,
  responsive: true,
};
