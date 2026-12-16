import { cache } from "react";
import { cookies, headers } from "next/headers";
import { SpanKind, trace } from "@opentelemetry/api";
import type { ApiEnvelope } from "@/lib/api/errors";
import { injectTraceHeaders } from "@/lib/observability/tracing";

const ssrTracer = trace.getTracer("supermart.frontend.ssr");

const INTERNAL_API_URL = (
  process.env.INTERNAL_API_URL || "http://localhost:8002"
).replace(/\/+$/, "");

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
        injectTraceHeaders(reqHeaders);
        try {
          const res = await fetch(url, {
            method: "GET",
            headers: reqHeaders,
            cache: revalidate === false ? "no-store" : "force-cache",
            next: typeof revalidate === "number" ? { revalidate } : undefined,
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
  const { revalidate = false, forwardAuth = true, hostOverride } = opts;
  const clean = path.replace(/^\/+/, "");
  const [rawPath, qs] = clean.split("?");
  const withSlash = rawPath?.endsWith("/") ? rawPath : `${rawPath ?? ""}/`;
  const url = `${INTERNAL_API_URL}/api/v1/${withSlash}${qs ? `?${qs}` : ""}`;

  const incomingHeaders = await headers();
  const host = (
    hostOverride ||
    incomingHeaders.get("x-supermart-host") ||
    incomingHeaders.get("x-forwarded-host") ||
    incomingHeaders.get("host") ||
    "localhost"
  )
    .split(":")[0]
    ?.trim()
    .toLowerCase();

  let cookieHeader = "";
  if (forwardAuth) {
    const cookieStore = await cookies();
    cookieHeader = cookieStore
      .getAll()
      .map((c) => `${c.name}=${c.value}`)
      .join("; ");
  }

  const res = await cachedInternalFetch(url, host || "localhost", cookieHeader, revalidate);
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
