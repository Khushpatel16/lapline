// Type shims for modules without bundled types.
declare module "react-plotly.js/factory" {
  import type { ComponentType } from "react";
  import type { PlotParams } from "react-plotly.js";
  const createPlotlyComponent: (plotly: unknown) => ComponentType<PlotParams>;
  export default createPlotlyComponent;
}

declare module "plotly.js/dist/plotly-basic.min.js" {
  const Plotly: unknown;
  export default Plotly;
}
