/** The only file that talks HTTP. The access token lives in memory, never in storage. */

export interface User {
  id: string;
  email: string;
  full_name: string;
  created_at: string;
}
export interface Session {
  access_token: string;
  user: User;
}
export interface Dataset {
  id: string;
  name: string;
  row_count: number;
  created_at: string;
}

export class ApiError extends Error {
  constructor(public status: number) {
    super(`API error ${status}`);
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
  if (body !== undefined) headers["Content-Type"] = "application/json";
  return fetch(`/api/v1${path}`, {
    method,
    headers,
    credentials: "include",
    body: body === undefined ? undefined : JSON.stringify(body),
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

export async function api<T>(path: string, method = "GET", body?: unknown): Promise<T> {
  let response = await send(path, method, body);
  if (response.status === 401 && !path.startsWith("/auth/")) {
    if (await refreshSession()) response = await send(path, method, body);
    else onSessionLost();
  }
  if (!response.ok) throw new ApiError(response.status);
  return response.status === 204 ? (undefined as T) : response.json();
}
