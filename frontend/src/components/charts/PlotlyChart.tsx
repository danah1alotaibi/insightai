/** Thin wrapper around Plotly. Loaded lazily, because the library is over 1 MB. */
import Plotly from "plotly.js-basic-dist-min";
import { useEffect, useRef } from "react";
import type { Data, Layout } from "plotly.js";
import { usePreferences } from "@/i18n/preferences";

export interface ChartProps {
  data: Data[];
  layout?: Partial<Layout>;
  height: number;
  label: string;
}

// Written out rather than read from CSS: a child effect runs before the parent
// has switched the theme class, so reading CSS here would give the old colours.
const INK = {
  light: { text: "#526077", strong: "#0f1b2d", line: "#dde3ec", card: "#ffffff" },
  dark: { text: "#9aa8bf", strong: "#e6ebf4", line: "#24314a", card: "#111b2e" },
};

export default function PlotlyChart({ data, layout, height, label }: ChartProps) {
  const box = useRef<HTMLDivElement>(null);
  const { theme } = usePreferences();

  useEffect(() => {
    const ink = INK[theme];
    const axis = { gridcolor: ink.line, zerolinecolor: ink.line, automargin: true };
    Plotly.react(
      box.current!,
      data,
      {
        height,
        margin: { t: 8, r: 16, b: 32, l: 48 },
        paper_bgcolor: "transparent",
        plot_bgcolor: "transparent",
        font: { family: "Inter, Segoe UI, Tahoma, sans-serif", size: 12, color: ink.text },
        hoverlabel: {
          bgcolor: ink.card,
          bordercolor: ink.line,
          font: { color: ink.strong },
        },
        ...layout,
        xaxis: { ...axis, ...layout?.xaxis },
        yaxis: { ...axis, ...layout?.yaxis },
      },
      { responsive: true, displayModeBar: false },
    );
  }, [data, layout, height, theme]);

  useEffect(() => {
    const element = box.current!;
    // Also resize when the container changes without a window resize.
    const observer = new ResizeObserver(() => {
      const visible = element.isConnected && element.clientWidth > 0;
      if (visible && element.classList.contains("js-plotly-plot")) Plotly.Plots.resize(element);
    });
    observer.observe(element);
    return () => {
      observer.disconnect();
      Plotly.purge(element);
    };
  }, []);

  return <div ref={box} dir="ltr" role="img" aria-label={label} style={{ height }} />;
}
