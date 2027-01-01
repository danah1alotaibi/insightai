/** The only file that talks HTTP. The access token lives in memory, never in storage. */

export interface User {
  id: string;
  email: string;
  full_name: string;
  llm_consent: boolean;
  created_at: string;
}
export interface Session {
  access_token: string;
  user: User;
}
export type ColumnType = "numeric" | "date" | "category" | "text" | "identifier";
export interface Column {
  name: string;
  type: ColumnType;
  invalid: number;
}
export type Measure = "revenue" | "expenses" | "profit" | "units";
export type Dimension = "product" | "category" | "region" | "branch" | "department" | "segment";
export type Role = "date" | Measure | Dimension;
export interface Cleaning {
  drop_duplicates: boolean;
  numeric_missing: "keep" | "drop" | "median";
  text_missing: "keep" | "label";
}
export interface Dataset {
  id: string;
  name: string;
  row_count: number;
  is_synthetic: boolean;
  currency: string | null;
  columns: Column[];
  mapping: Partial<Record<Role, string>>;
  cleaning: Cleaning;
  warnings: string[];
  created_at: string;
}
export interface Profile {
  rows: number;
  duplicate_rows: number;
  missing_cells: number;
  invalid_cells: number;
  quality: Record<"completeness" | "uniqueness" | "validity" | "overall", number>;
  columns: (Column & {
    missing: number;
    unique: number;
    stats: {
      min?: number;
      median?: number;
      mean?: number;
      max?: number;
      std?: number | null;
      first?: string;
      last?: string;
      top?: { value: string; count: number }[];
    };
  })[];
  correlation: { columns: string[]; values: (number | null)[][] } | null;
  preview: (string | number | null)[][];
}
export type Metric = Measure | "margin" | "rows";
type Totals = Partial<Record<Metric, number | null>>;
export interface Kpi {
  key: Metric;
  value: number | null;
  previous: number | null | undefined;
  change: number | null;
}
export interface Analytics {
  period: { start: string; end: string } | null;
  comparison: { start: string; end: string } | null;
  kpis: Kpi[];
  primary: Measure | "rows";
  monthly: (Totals & { month: string; partial: boolean })[];
  breakdowns: Partial<
    Record<
      Dimension,
      { items: (Totals & { label: string | null; change: number | null })[]; total_groups: number }
    >
  >;
  notes: string[];
}
export interface Options {
  date_min: string | null;
  date_max: string | null;
  dimensions: Partial<Record<Dimension, string[]>>;
}

export type Severity = "high" | "medium" | "low";
export interface Anomaly {
  kind: "transaction" | "volume_drop" | "volume_surge" | "cost_spike" | "excess_cost";
  severity: Severity;
  title: string;
  when: string;
  row: number | null;
  facts: string[];
  hypotheses: string[];
  steps: string[];
}
export interface Anomalies {
  status: "ok" | "not_enough_data";
  items: Anomaly[];
  total_transactions: number;
}
export type ModelName = "baseline" | "ridge" | "ridge_yearly" | "boosting";
interface Point {
  date: string;
  value: number;
}
export type Forecast =
  | { status: "not_enough_data" | "too_sparse"; days: number; needed: number }
  | { status: "not_supported" }
  | {
      status: "ok";
      horizon: number;
      model: ModelName;
      beats_baseline: boolean;
      scores: Record<ModelName, { validation_mae: number; test_mae: number; test_rmse: number }>;
      test: { coverage: number; predicted: Point[] };
      history: Point[];
      forecast: (Point & { low: number; high: number })[];
      total: { value: number; low: number; high: number; previous: number };
    };
export interface Recommendation {
  category: "risk" | "growth" | "cost" | "performance";
  priority: Severity;
  finding: string;
  recommendation: string;
  assumption: string;
  actions: string[];
  metrics: { label: string; value: string }[];
}
export interface AgentChart {
  type: "line" | "bar";
  metric: Metric;
  dimension?: Dimension;
  x: string[];
  y: number[];
}
export interface Answer {
  lang: "en" | "ar";
  mode: "demo" | "llm";
  notice: "llm_failed" | "answer_replaced" | null;
  parts: { kind: "fact" | "hypothesis" | "action" | "limit" | "answer"; text: string }[];
  steps: { tool: string }[];
  charts: AgentChart[];
}
export interface ApiKey {
  id: string;
  name: string;
  created_at: string;
  last_used_at: string | null;
}

export class ApiError extends Error {
  /** `code` is the server's machine-readable reason, translated in errors.ts. */
  constructor(
    public status: number,
    public code = "",
  ) {
    super(`API error ${status} ${code}`);
  }
}

let accessToken: string | null = null;
let refreshing: Promise<Session | null> | null = null;
let onSessionLost: () => void = () => {};

export const setAccessToken = (token: string | null) => void (accessToken = token);
export const setSessionLostHandler = (handler: () => void) => void (onSessionLost = handler);

function send(path: string, method = "GET", body?: unknown) {
  const headers: Record<string, string> = {};
  if (accessToken) headers.Authorization = `Bearer ${accessToken}`;
  const isForm = body instanceof FormData; // the browser sets the type for uploads
  if (body !== undefined && !isForm) headers["Content-Type"] = "application/json";
  return fetch(`/api/v1${path}`, {
    method,
    headers,
    credentials: "include",
    body: body === undefined || isForm ? body : JSON.stringify(body),
  }).catch(() => {
    throw new ApiError(0); // network failure
  });
}

/**
 * Refresh tokens work once, so two simultaneous refreshes would look like theft.
 * `refreshing` shares one request inside a tab; the Web Lock queues other tabs.
 */
export function refreshSession(): Promise<Session | null> {
  const run = async () => {
    const response = await send("/auth/refresh", "POST");
    if (!response.ok) return null;
    const session: Session = await response.json();
    accessToken = session.access_token;
    return session;
  };
  refreshing ??= (
    navigator.locks ? navigator.locks.request("insightai-refresh", run) : run()
  ).finally(() => (refreshing = null)) as Promise<Session | null>;
  return refreshing;
}

async function request(path: string, method: string, body?: unknown): Promise<Response> {
  let response = await send(path, method, body);
  if (response.status === 401 && !path.startsWith("/auth/")) {
    if (await refreshSession()) response = await send(path, method, body);
    else onSessionLost();
  }
  if (!response.ok) {
    const detail = await response
      .json()
      .then((data) => data.detail)
      .catch(() => "");
    throw new ApiError(response.status, typeof detail === "string" ? detail : "");
  }
  return response;
}

export async function api<T>(path: string, method = "GET", body?: unknown): Promise<T> {
  const response = await request(path, method, body);
  return response.status === 204 ? (undefined as T) : response.json();
}

/** Fetches a file with the session token, then hands it to the browser to save. */
export async function download(path: string, filename: string, method = "GET", body?: unknown) {
  const blob = await (await request(path, method, body)).blob();
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = filename;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 10_000);
}
