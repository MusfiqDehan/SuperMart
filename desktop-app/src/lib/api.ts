import { API_BASE_URL, PUBLIC_API_BASE_URL } from "./env";
import { platformFetch } from "./platform-fetch";
import { buildTenantRequestHeaders } from "./tenant-headers";
import {
  clearSession,
  getRefreshToken,
  getSessionKind,
  saveSession,
} from "./auth-session";

export function joinApiUrl(base: string, path: string): string {
  const normalizedBase = base.replace(/\/+$/, "");
  const [pathPart, queryPart] = path.split("?");
  const segments = pathPart
    .split("/")
    .map((segment) => segment.trim())
    .filter(Boolean);
  const url = `${normalizedBase}/${segments.join("/")}/`;
  return queryPart ? `${url}?${queryPart}` : url;
}

export type ApiEnvelope<T = unknown> = {
  success: boolean;
  message?: string;
  data?: T;
  error_code?: string;
  errors?: Record<string, string[]> | string[];
};

export type ApiResult<T> = {
  ok: boolean;
  status: number;
  body: ApiEnvelope<T>;
};

export type PaginationMeta = {
  has_next: boolean;
  has_previous: boolean;
  page_size: number;
  next_cursor?: string;
  previous_cursor?: string;
};

export type ListEnvelope<T> = {
  items: T[];
  pagination?: PaginationMeta;
  meta?: Record<string, unknown>;
};

export function extractListItems<T>(data: unknown): T[] {
  if (Array.isArray(data)) return data as T[];
  if (data && typeof data === "object" && "items" in data) {
    const envelope = data as ListEnvelope<T>;
    return Array.isArray(envelope.items) ? envelope.items : [];
  }
  return [];
}

export function extractPagination(data: unknown): PaginationMeta | undefined {
  if (data && typeof data === "object" && "pagination" in data) {
    return (data as ListEnvelope<unknown>).pagination;
  }
  return undefined;
}

export function collectErrorMessages(envelope: ApiEnvelope): string[] {
  const { errors, message } = envelope;
  const lines: string[] = [];

  if (errors) {
    if (Array.isArray(errors)) {
      lines.push(...errors);
    } else {
      for (const fieldErrors of Object.values(errors)) {
        if (Array.isArray(fieldErrors)) {
          lines.push(...fieldErrors);
        }
      }
    }
  }

  if (lines.length === 0 && message) {
    lines.push(message);
  }

  return lines;
}

/* ------------------------------------------------------------------ */
/*  Access-token refresh                                               */
/* ------------------------------------------------------------------ */

/**
 * Access tokens expire after 2 days. Without this, a cashier left signed in over a
 * long weekend came back to silently empty product lists rather than a sign-in
 * prompt. `/api/v1/tenancy/auth/` is force-routed to the public schema by the
 * backend's tenant middleware, so this works from a tenant host too.
 */
const REFRESH_PATH = "tenancy/auth/refresh/";

/** Shared in-flight refresh so parallel 401s trigger exactly one refresh call. */
let refreshInFlight: Promise<string | null> | null = null;

function isRefreshPath(path: string): boolean {
  return path.replace(/^\/+/, "").startsWith(REFRESH_PATH.replace(/\/+$/, ""));
}

async function performRefresh(): Promise<string | null> {
  const refresh = getRefreshToken();
  const kind = getSessionKind();
  if (!refresh || !kind) return null;

  const result = await rawPost<{ access?: string; refresh?: string }>(
    PUBLIC_API_BASE_URL,
    REFRESH_PATH,
    undefined,
    { method: "POST", body: JSON.stringify({ refresh }) },
  );

  const access = result.body.data?.access;
  if (result.ok && access) {
    saveSession({ access, refresh: result.body.data?.refresh || refresh, kind });
    return access;
  }

  // Only a definitive rejection ends the session -- going offline must never sign
  // the cashier out, since this app is expected to keep working offline.
  if (result.status === 401 || result.status === 400) {
    clearSession();
  }
  return null;
}

/** Refresh the stored access token, coalescing concurrent callers. */
export function refreshAccessToken(): Promise<string | null> {
  if (!refreshInFlight) {
    refreshInFlight = performRefresh().finally(() => {
      refreshInFlight = null;
    });
  }
  return refreshInFlight;
}

/**
 * Run `send`; if it 401s on an authenticated call, refresh once and retry.
 * 403 is not retried -- that is a real permission/plan answer, not a stale token.
 */
async function withTokenRefresh<T>(
  path: string,
  accessToken: string | undefined,
  send: (token?: string) => Promise<ApiResult<T>>,
): Promise<ApiResult<T>> {
  const result = await send(accessToken);
  if (result.status !== 401 || !accessToken || isRefreshPath(path)) {
    return result;
  }
  const renewed = await refreshAccessToken();
  return renewed ? send(renewed) : result;
}

export async function apiGet<T = unknown>(
  path: string,
  accessToken?: string,
): Promise<ApiResult<T>> {
  return withTokenRefresh(path, accessToken, (token) =>
    rawGet(API_BASE_URL, path, token, buildTenantRequestHeaders()),
  );
}

export async function publicApiGet<T = unknown>(
  path: string,
  accessToken?: string,
): Promise<ApiResult<T>> {
  return withTokenRefresh(path, accessToken, (token) =>
    rawGet(PUBLIC_API_BASE_URL, path, token),
  );
}

export async function apiPost<T = unknown>(
  path: string,
  payload: unknown,
  accessToken?: string,
): Promise<ApiResult<T>> {
  return withTokenRefresh(path, accessToken, (token) =>
    rawPost(API_BASE_URL, path, token, {
      method: "POST",
      body: JSON.stringify(payload),
    }, buildTenantRequestHeaders()),
  );
}

export async function apiPatch<T = unknown>(
  path: string,
  payload: unknown,
  accessToken?: string,
): Promise<ApiResult<T>> {
  return withTokenRefresh(path, accessToken, (token) =>
    rawPost(API_BASE_URL, path, token, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }, buildTenantRequestHeaders()),
  );
}

export async function apiDelete<T = unknown>(
  path: string,
  accessToken?: string,
): Promise<ApiResult<T>> {
  return withTokenRefresh(path, accessToken, (token) =>
    rawPost(API_BASE_URL, path, token, {
      method: "DELETE",
    }, buildTenantRequestHeaders()),
  );
}

export async function publicApiPost<T = unknown>(
  path: string,
  payload: unknown,
  accessToken?: string,
): Promise<ApiResult<T>> {
  return withTokenRefresh(path, accessToken, (token) =>
    rawPost(PUBLIC_API_BASE_URL, path, token, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  );
}

async function rawGet<T>(
  base: string,
  path: string,
  accessToken?: string,
  extraHeaders?: Record<string, string>,
): Promise<ApiResult<T>> {
  const url = joinApiUrl(base, path);
  const headers: Record<string, string> = {
    Accept: "application/json",
    ...extraHeaders,
  };
  if (accessToken) {
    headers.Authorization = `Bearer ${accessToken}`;
  }

  let response: Response;
  try {
    response = await platformFetch(url, { method: "GET", headers });
  } catch {
    return {
      ok: false,
      status: 0,
      body: {
        success: false,
        message: "Unable to reach the server. Please check your connection and try again.",
      },
    };
  }

  let body: ApiEnvelope<T>;
  try {
    body = (await response.json()) as ApiEnvelope<T>;
  } catch {
    body = {
      success: response.ok,
      message: response.ok ? undefined : "Unexpected response from the server.",
    };
  }

  return { ok: response.ok, status: response.status, body };
}

async function rawPost<T>(
  base: string,
  path: string,
  accessToken?: string,
  init?: RequestInit,
  extraHeaders?: Record<string, string>,
): Promise<ApiResult<T>> {
  const url = joinApiUrl(base, path);
  const headers: Record<string, string> = {
    Accept: "application/json",
    "Content-Type": "application/json",
    ...extraHeaders,
  };
  if (accessToken) {
    headers.Authorization = `Bearer ${accessToken}`;
  }

  let response: Response;
  try {
    response = await platformFetch(url, { ...init, headers });
  } catch {
    return {
      ok: false,
      status: 0,
      body: {
        success: false,
        message: "Unable to reach the server. Please check your connection and try again.",
      },
    };
  }

  let body: ApiEnvelope<T>;
  try {
    body = (await response.json()) as ApiEnvelope<T>;
  } catch {
    body = {
      success: response.ok,
      message: response.ok ? undefined : "Unexpected response from the server.",
    };
  }

  return { ok: response.ok, status: response.status, body };
}
