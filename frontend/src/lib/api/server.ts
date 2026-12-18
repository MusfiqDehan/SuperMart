import { cache } from "react";
import { cookies, headers } from "next/headers";
import { SpanKind, trace } from "@opentelemetry/api";
import type { ApiEnvelope } from "@/lib/api/errors";
import { injectTraceHeaders } from "@/lib/observability/tracing";

const ssrTracer = trace.getTracer("supermart.frontend.ssr");

const INTERNAL_API_URL = (
  process.env.INTERNAL_API_URL || "http://localhost:8002"
).replace(/\/+$/, "");

const SAFE_HOST_RE = /^[a-z0-9.-]+(?::\d{1,5})?$/i;

function sanitizeHostHeader(raw: string | null | undefined): string {
  const first = (raw || "").split(",")[0]?.trim().toLowerCase() || "";
  if (!first || !SAFE_HOST_RE.test(first)) return "localhost";
  return first.split(":")[0] || "localhost";
}

const cachedInternalFetch = cache(
  async (
    url: string,
    host: string,
    cookieHeader: string,
    revalidate: number | false
  ): Promise<{ ok: boolean; status: number; data: unknown; message?: string }> => {
    const reqHeaders = new Headers({
      Accept: "application/json",
      Host: host || "localhost",
      "X-Requested-With": "XMLHttpRequest",
    });
    if (cookieHeader) {
      reqHeaders.set("Cookie", cookieHeader);
    }

    return ssrTracer.startActiveSpan(
      "ssr.api_fetch",
      { kind: SpanKind.CLIENT, attributes: { "http.request.method": "GET" } },
      async (span) => {
        // Only inject per-request traceparent on uncached fetches so Next.js
        // fetch Data Cache keys aren't busted on revalidate-enabled public calls.
        if (revalidate === false) {
          injectTraceHeaders(reqHeaders);
        }
        try {
          const res = await fetch(url, {
            method: "GET",
            headers: reqHeaders,
            cache: revalidate === false ? "no-store" : "force-cache",
            next: typeof revalidate === "number" ? { revalidate } : undefined,
            signal: AbortSignal.timeout(5_000),
          });
          span.setAttribute("http.response.status_code", res.status);
          const json = (await res.json().catch(() => null)) as ApiEnvelope<unknown> | null;
          return {
            ok: res.ok && json?.success !== false,
            status: res.status,
            data: (json && "data" in json ? json.data : null) ?? null,
            message: json?.message,
          };
        } catch {
          return { ok: false, status: 502, data: null, message: "Backend unreachable" };
        } finally {
          span.end();
        }
      }
    );
  }
);

export async function serverApiGet<T>(
  path: string,
  opts: {
    revalidate?: number | false;
    forwardAuth?: boolean;
    hostOverride?: string;
  } = {}
): Promise<{ ok: boolean; status: number; data: T | null; message?: string }> {
  const { forwardAuth = true, hostOverride } = opts;
  // Never cache authenticated responses across requests.
  const effectiveRevalidate = forwardAuth ? false : (opts.revalidate ?? false);
  const clean = path.replace(/^\/+/, "");
  const [rawPath, qs] = clean.split("?");
  const withSlash = rawPath?.endsWith("/") ? rawPath : `${rawPath ?? ""}/`;
  const url = `${INTERNAL_API_URL}/api/v1/${withSlash}${qs ? `?${qs}` : ""}`;

  const incomingHeaders = await headers();
  const host = sanitizeHostHeader(
    hostOverride ||
      incomingHeaders.get("x-forwarded-host") ||
      incomingHeaders.get("host")
  );

  let cookieHeader = "";
  if (forwardAuth) {
    const cookieStore = await cookies();
    cookieHeader = cookieStore
      .getAll()
      .map((c) => `${c.name}=${c.value}`)
      .join("; ");
  }

  const res = await cachedInternalFetch(url, host, cookieHeader, effectiveRevalidate);
  return {
    ok: res.ok,
    status: res.status,
    data: (res.data as T | null) ?? null,
    message: res.message,
  };
}

export async function serverApiFetch<T>(
  path: string,
  opts: {
    query?: Record<string, string | number | boolean | undefined>;
    revalidate?: number | false;
    forwardAuth?: boolean;
    hostOverride?: string;
  } = {}
): Promise<T | null> {
  let fullPath = path;
  if (opts.query) {
    const params = new URLSearchParams();
    for (const [k, v] of Object.entries(opts.query)) {
      if (v !== undefined && v !== "") params.set(k, String(v));
    }
    const qs = params.toString();
    if (qs) fullPath = `${path}?${qs}`;
  }
  const res = await serverApiGet<T>(fullPath, opts);
  return res.ok ? res.data : null;
}
