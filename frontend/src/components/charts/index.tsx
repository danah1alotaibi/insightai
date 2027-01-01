import { lazy, Suspense, useMemo } from "react";
import type { Data, Layout } from "plotly.js";
import { usePreferences } from "@/i18n/preferences";
import type { AgentChart, Analytics, Dimension, Forecast, Metric } from "@/lib/api";
import { metricKey } from "@/features/analytics/labels";
import type { ChartProps } from "./PlotlyChart";

const PlotlyChart = lazy(() => import("./PlotlyChart"));

function Chart(props: ChartProps) {
  const { t } = usePreferences();
  return (
    <Suspense
      fallback={
        <p role="status" style={{ height: props.height }}>
          {t("loading")}
        </p>
      }
    >
      <PlotlyChart {...props} />
    </Suspense>
  );
}

// Checked for colour-blind separation and contrast in both themes.
// A metric keeps its colour everywhere.
const COLORS = {
  light: { revenue: "#0b8f88", expenses: "#c2570c", profit: "#4a5fc1", surface: "#ffffff" },
  dark: { revenue: "#1fa79c", expenses: "#d9772b", profit: "#7d8df0", surface: "#111b2e" },
};

const HOVER = { hovermode: "x unified" } as const;

export function MonthlyChart({
  monthly,
  primary,
  currency,
}: {
  monthly: Analytics["monthly"];
  primary: Analytics["primary"];
  currency: string | null;
}) {
  const { t, theme } = usePreferences();
  const colors = COLORS[theme];

  const { data, layout } = useMemo(() => {
    const money = (["revenue", "expenses", "profit"] as const).filter((m) =>
      monthly.some((row) => row[m] != null),
    );
    // Units and money never share an axis.
    const series = money.length ? money : [primary];
    const data = series.map((metric): Data => {
      const color = metric in colors ? colors[metric as "revenue"] : colors.revenue;
      return {
        type: "scatter",
        mode: "lines+markers",
        name: t(metricKey(metric)),
        x: monthly.map((row) => `${row.month}-01`),
        y: monthly.map((row) => row[metric] ?? null),
        line: { color, width: 2 },
        marker: {
          size: 8,
          color: monthly.map((row) => (row.partial ? colors.surface : color)),
          line: { color, width: 2 },
        },
        hovertemplate: "%{y:,.0f}",
      };
    });
    const layout: Partial<Layout> = {
      ...HOVER,
      showlegend: series.length > 1,
      legend: { orientation: "h", y: 1.03, yanchor: "bottom", x: 0 },
      margin: { t: 56, r: 16, b: 32, l: 56 },
      xaxis: { type: "date", tickformat: "%m/%y", hoverformat: "%m/%Y", showgrid: false, nticks: 7, tickangle: 0 },
      yaxis: {
        tickformat: "~s",
        rangemode: "tozero",
        title: money.length && currency ? { text: currency } : undefined,
      },
    };
    return { data, layout };
  }, [monthly, primary, currency, colors, t]);

  return <Chart data={data} layout={layout} height={320} label={t("monthly")} />;
}

export function BreakdownChart({
  items,
  primary,
  dimension,
}: {
  items: NonNullable<Analytics["breakdowns"][Dimension]>["items"];
  primary: Analytics["primary"];
  dimension: Dimension;
}) {
  const { t, theme } = usePreferences();
  const colors = COLORS[theme];

  const { data, layout } = useMemo(() => {
    const color = primary in colors ? colors[primary as "revenue"] : colors.revenue;
    const labels = items.map((item) => item.label ?? t("unspecified"));
    const data: Data[] = [
      {
        type: "bar",
        orientation: "h",
        // Index positions, so a real "Not specified" label cannot merge with the empty group.
        y: items.map((_, i) => i),
        x: items.map((item) => item[primary] ?? 0),
        customdata: labels,
        marker: { color, cornerradius: 4 },
        hovertemplate: "%{customdata}: %{x:,.0f}<extra></extra>",
      } as Data,
    ];
    const ticks = labels.map((l) => (l.length > 20 ? `${l.slice(0, 19)}…` : l));
    const layout: Partial<Layout> = {
      bargap: 0.35,
      // Room for the longest label. Plotly's automargin loses it after a resize.
      margin: { t: 8, r: 16, b: 32, l: Math.max(...ticks.map((l) => l.length), 4) * 7 + 12 },
      xaxis: { tickformat: "~s", nticks: 5 },
      yaxis: {
        autorange: "reversed",
        tickvals: items.map((_, i) => i),
        ticktext: ticks,
        automargin: false,
        showgrid: false,
        zeroline: false,
      },
    };
    return { data, layout };
  }, [items, primary, colors, t]);

  return (
    <Chart
      data={data}
      layout={layout}
      height={Math.max(160, items.length * 32 + 48)}
      label={`${t(metricKey(primary))}: ${t(dimension)}`}
    />
  );
}

/** A chart the assistant attached to an answer. */
export function AnswerChart({ chart }: { chart: AgentChart }) {
  const { t, theme } = usePreferences();
  const colors = COLORS[theme];
  const { data, layout, height } = useMemo(() => {
    const color = chart.metric in colors ? colors[chart.metric as "revenue"] : colors.revenue;
    const format = chart.metric === "margin" ? ".0%" : "~s";
    if (chart.type === "line") {
      const line: Data = {
        type: "scatter",
        mode: "lines",
        x: chart.x,
        y: chart.y,
        line: { color, width: 2 },
        hovertemplate: "%{x|%Y-%m-%d}: %{y:,.0f}<extra></extra>",
      };
      const layout: Partial<Layout> = {
        xaxis: { type: "date", nticks: 5, tickangle: 0, showgrid: false },
        yaxis: { tickformat: format, rangemode: "tozero" },
      };
      return { data: [line], layout, height: 220 };
    }
    const bars: Data = {
      type: "bar",
      orientation: "h",
      x: chart.y,
      y: chart.x.map((_, i) => i),
      customdata: chart.x,
      marker: { color, cornerradius: 4 },
      hovertemplate: `%{customdata}: %{x:${chart.metric === "margin" ? ".1%" : ",.0f"}}<extra></extra>`,
    } as Data;
    const ticks = chart.x.map((l) => (l.length > 20 ? `${l.slice(0, 19)}…` : l));
    const layout: Partial<Layout> = {
      bargap: 0.35,
      margin: { t: 8, r: 16, b: 32, l: Math.max(...ticks.map((l) => l.length), 4) * 7 + 12 },
      xaxis: { tickformat: format, nticks: 5 },
      yaxis: {
        autorange: "reversed",
        tickvals: chart.x.map((_, i) => i),
        ticktext: ticks,
        automargin: false,
        showgrid: false,
        zeroline: false,
      },
    };
    return { data: [bars], layout, height: chart.x.length * 32 + 48 };
  }, [chart, colors]);
  return <Chart data={data} layout={layout} height={height} label={t(metricKey(chart.metric))} />;
}

export function ForecastChart({
  forecast,
  metric,
  currency,
}: {
  forecast: Extract<Forecast, { status: "ok" }>;
  metric: Metric;
  currency: string | null;
}) {
  const { t, theme } = usePreferences();
  const colors = COLORS[theme];
  const { data, layout } = useMemo(() => {
    const future = forecast.forecast.map((p) => p.date);
    const line = (name: string, points: { date: string; value: number }[], style: object): Data => ({
      type: "scatter",
      mode: "lines",
      name,
      x: points.map((p) => p.date),
      y: points.map((p) => p.value),
      line: { width: 2, ...style },
      hovertemplate: "%{y:,.0f}",
    });
    const edge = (y: number[], fill: boolean): Data => ({
      type: "scatter",
      mode: "lines",
      name: t("rangeLabel"),
      showlegend: fill,
      x: future,
      y,
      line: { width: 0, color: colors.expenses },
      fillcolor: `${colors.expenses}2e`,
      fill: fill ? "tonexty" : "none",
      hovertemplate: "%{y:,.0f}",
    });
    const data: Data[] = [
      edge(forecast.forecast.map((p) => p.low), false),
      edge(forecast.forecast.map((p) => p.high), true),
      line(t("actual"), forecast.history, { color: colors.revenue, width: 1.5 }),
      line(t("testPrediction"), forecast.test.predicted, { color: colors.profit, dash: "dash" }),
      line(t("predicted"), forecast.forecast, { color: colors.expenses }),
    ];
    const isMoney = metric !== "units" && currency;
    const layout: Partial<Layout> = {
      ...HOVER,
      legend: { orientation: "h", y: 1.03, yanchor: "bottom", x: 0 },
      margin: { t: 64, r: 16, b: 32, l: 56 },
      xaxis: { type: "date", tickformat: "%d/%m/%y", hoverformat: "%Y-%m-%d", nticks: 5, tickangle: 0, showgrid: false },
      yaxis: { tickformat: "~s", title: isMoney ? { text: currency } : undefined },
    };
    return { data, layout };
  }, [forecast, metric, currency, colors, t]);
  return <Chart data={data} layout={layout} height={360} label={t("forecastChart")} />;
}
