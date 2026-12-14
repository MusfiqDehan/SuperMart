"use client";

import {
  ApiError,
  extractListItems,
  extractPagination,
  normalizeFieldErrors,
  type ApiEnvelope,
  type ListPayload,
} from "@/lib/api/errors";

export type AuthRealm = "tenant" | "platform" | "storefront" | "public";

const refreshPromises: Partial<Record<"tenant" | "platform", Promise<boolean>>> = {};

function normalizeApiPath(path: string, query?: Record<string, string | number | boolean | null | undefined>): string {
  const clean = path.replace(/^\/+/, "");
  const [rawPath, existingQuery] = clean.split("?");
  const withSlash = rawPath?.endsWith("/") ? rawPath : `${rawPath ?? ""}/`;
  const params = new URLSearchParams(existingQuery || "");
  if (query) {
    for (const [key, val] of Object.entries(query)) {
      if (val !== undefined && val !== null && val !== "") {
        params.set(key, String(val));
      }
    }
  }
  const qs = params.toString();
  return `/api/v1/${withSlash}${qs ? `?${qs}` : ""}`;
}

async function performSingleFlightRefresh(realm: "tenant" | "platform"): Promise<boolean> {
  const existing = refreshPromises[realm];
  if (existing) return existing;

  const endpoint =
    realm === "platform"
      ? "/api/v1/platform-owner/auth/refresh/"
      : "/api/v1/tenancy/auth/refresh/";

  const promise = fetch(endpoint, {
    method: "POST",
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      "X-Requested-With": "XMLHttpRequest",
    },
    body: JSON.stringify({}),
  })
    .then((res) => res.ok)
    .catch(() => false)
    .finally(() => {
      delete refreshPromises[realm];
    });

  refreshPromises[realm] = promise;
  return promise;
}

export interface RequestOptions {
  method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  body?: unknown;
  query?: Record<string, string | number | boolean | null | undefined>;
  realm?: AuthRealm;
  signal?: AbortSignal;
  headers?: Record<string, string>;
  isFormData?: boolean;
}

export async function apiRequest<T = unknown>(
  path: string,
  options: RequestOptions = {}
): Promise<T> {
  const {
    method = "GET",
    body,
    query,
    realm = "tenant",
    signal,
    headers: extraHeaders = {},
    isFormData = false,
  } = options;

  const url = normalizeApiPath(path, query);
  const headers: Record<string, string> = {
    Accept: "application/json",
    "X-Requested-With": "XMLHttpRequest",
    ...extraHeaders,
  };
  if (!isFormData && body !== undefined) {
    headers["Content-Type"] = "application/json";
  }

  const execute = () =>
    fetch(url, {
      method,
      credentials: "include",
      headers,
      signal,
      body:
        body === undefined
          ? undefined
          : isFormData
          ? (body as FormData)
          : JSON.stringify(body),
    });

  let res = await execute();

  const isRefreshPath =
    path.includes("auth/refresh") || path.includes("auth/login");
  if (
    res.status === 401 &&
    !isRefreshPath &&
    (realm === "tenant" || realm === "platform")
  ) {
    const refreshed = await performSingleFlightRefresh(realm);
    if (refreshed) {
      res = await execute();
    }
  }

  if (res.status === 204) {
    return undefined as T;
  }

  let envelope: ApiEnvelope<T> | null = null;
  try {
    envelope = (await res.json()) as ApiEnvelope<T>;
  } catch {
    envelope = null;
  }

  if (!res.ok || (envelope && envelope.success === false)) {
    throw new ApiError(
      envelope?.message || `Request failed with status ${res.status}`,
      res.status,
      envelope?.error_code || "INTERNAL_SERVER_ERROR",
      normalizeFieldErrors(envelope?.errors)
    );
  }

  if (envelope && "data" in envelope) {
    return envelope.data as T;
  }
  return (envelope ?? {}) as T;
}

export async function apiList<T>(
  path: string,
  options: Omit<RequestOptions, "method"> = {}
): Promise<ListPayload<T>> {
  const raw = await apiRequest<unknown>(path, { ...options, method: "GET" });
  return {
    items: extractListItems<T>(raw),
    pagination: extractPagination(raw),
    meta:
      raw && typeof raw === "object" && "meta" in raw
        ? ((raw as { meta?: Record<string, unknown> }).meta ?? undefined)
        : undefined,
  };
}

export async function apiDownloadBlob(
  path: string,
  query?: Record<string, string | number | boolean | null | undefined>,
  fallbackFilename = "download.pdf"
): Promise<void> {
  const url = normalizeApiPath(path, query);
  const res = await fetch(url, {
    credentials: "include",
    headers: { "X-Requested-With": "XMLHttpRequest" },
  });
  if (!res.ok) {
    throw new ApiError("Failed to download file.", res.status);
  }
  const blob = await res.blob();
  const disposition = res.headers.get("content-disposition") || "";
  const match = disposition.match(/filename="?([^"]+)"?/i);
  const filename = match?.[1] || fallbackFilename;
  const objectUrl = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = objectUrl;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  URL.revokeObjectURL(objectUrl);
}
