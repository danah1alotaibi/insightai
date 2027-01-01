import type { Key } from "@/i18n/translations";
import type { Metric } from "@/lib/api";

export const metricKey = (metric: Metric): Key => (metric === "rows" ? "rowsMetric" : metric);
