import { NextRequest, NextResponse } from "next/server";
import { SpanKind, SpanStatusCode, trace } from "@opentelemetry/api";
import { logger } from "@/lib/observability/logger";
import { recordProxyUpstreamDuration } from "@/lib/observability/metrics";
import { resolveRequestId } from "@/lib/observability/request-id";
import {
  extractTraceContext,
  injectTraceHeaders,
} from "@/lib/observability/tracing";

const INTERNAL_API_URL = (
  process.env.INTERNAL_API_URL || "http://localhost:8002"
).replace(/\/+$/, "");

const INTERNAL_API_ORIGIN = new URL(INTERNAL_API_URL).origin;
const MAX_PROXY_BODY_BYTES = 25 * 1024 * 1024; // 25 MiB cap for uploads
const PROXY_TIMEOUT_MS = 30_000;
const INVALID_SEGMENT_RE = /[\\/?#%\x00-\x1f]/;
const SAFE_HOST_RE = /^[a-z0-9.-]+(?::\d{1,5})?$/i;

const tracer = trace.getTracer("supermart.frontend.proxy");

const PASS_THROUGH_HEADERS = [
  "accept",
  "authorization",
  "content-length",
  "content-type",
  "cookie",
  "x-requested-with",
  "x-tenant-subdomain",
  "x-store-cart",
  "x-forwarded-for",
  "x-forwarded-proto",
  "user-agent",
  "traceparent",
  "tracestate",
  "baggage",
  "sentry-trace",
] as const;

function validateProxySegments(segments: string[]): string[] | null {
  if (!Array.isArray(segments) || segments.length === 0) return null;
  const encoded: string[] = [];
  for (const seg of segments) {
    if (!seg || seg === "." || seg === ".." || INVALID_SEGMENT_RE.test(seg)) {
      return null;
    }
    encoded.push(encodeURIComponent(seg));
  }
  return encoded;
}

function isSameOriginMutation(request: NextRequest, expectedHost: string): boolean {
  const secFetchSite = request.headers.get("sec-fetch-site");
  if (secFetchSite && secFetchSite !== "same-origin" && secFetchSite !== "none") {
    return false;
  }
  const origin = request.headers.get("origin");
  if (origin) {
    try {
      const originHost = new URL(origin).host.toLowerCase();
      if (originHost !== expectedHost.toLowerCase()) {
        return false;
      }
    } catch {
      return false;
    }
  }
  return true;
}

function lowCardinalityRoute(pathSegments: string[]): string {
  const prefix = pathSegments.slice(0, 2).join("/");
  return prefix ? `/api/v1/${prefix}/*` : "/api/v1/*";
}

async function proxyRequest(
  request: NextRequest,
  context: { params: Promise<{ path: string[] }> }
) {
  const { path } = await context.params;
  const encodedSegments = validateProxySegments(path);
  if (!encodedSegments) {
    return NextResponse.json(
      { success: false, message: "Invalid API path." },
      { status: 400 }
    );
  }
  const joined = encodedSegments.join("/");
  const trailing = joined.endsWith("/") ? "" : "/";
  const search = request.nextUrl.search || "";
  const targetUrlObj = new URL(`/api/v1/${joined}${trailing}${search}`, INTERNAL_API_URL);
  if (
    targetUrlObj.origin !== INTERNAL_API_ORIGIN ||
    !targetUrlObj.pathname.startsWith("/api/v1/")
  ) {
    return NextResponse.json(
      { success: false, message: "Invalid API path." },
      { status: 400 }
    );
  }
  const targetUrl = targetUrlObj.toString();

  const requestId = resolveRequestId(request.headers.get("x-request-id"));
  const routePattern = lowCardinalityRoute(path);

  const rawIncomingHost = (
    request.headers.get("x-forwarded-host")?.split(",")[0]?.trim() ||
    request.headers.get("host")?.trim() ||
    "localhost"
  ).toLowerCase();
  const safeHostWithPort = SAFE_HOST_RE.test(rawIncomingHost)
    ? rawIncomingHost
    : "localhost";
  const safeHost = safeHostWithPort.split(":")[0] || "localhost";

  const method = request.method.toUpperCase();
  const isMutating = !["GET", "HEAD", "OPTIONS"].includes(method);
  if (
    isMutating &&
    request.headers.has("cookie") &&
    !isSameOriginMutation(request, safeHostWithPort)
  ) {
    return NextResponse.json(
      { success: false, message: "Cross-origin mutating request rejected." },
      { status: 403, headers: { "x-request-id": requestId } }
    );
  }

  const contentLengthHeader = request.headers.get("content-length");
  if (contentLengthHeader) {
    const parsedLen = Number(contentLengthHeader);
    if (Number.isFinite(parsedLen) && parsedLen > MAX_PROXY_BODY_BYTES) {
      return NextResponse.json(
        { success: false, message: "Request payload too large." },
        { status: 413, headers: { "x-request-id": requestId } }
      );
    }
  }

  const forwardHeaders = new Headers();
  forwardHeaders.set("Host", safeHost);
  forwardHeaders.set("X-Request-ID", requestId);

  for (const header of PASS_THROUGH_HEADERS) {
    const val = request.headers.get(header);
    if (val) {
      forwardHeaders.set(header, val);
    }
  }

  const hasBody = !["GET", "HEAD"].includes(method) && request.body !== null;
  const started = performance.now();

  const parentCtx = extractTraceContext(request.headers);

  return tracer.startActiveSpan(
    "proxy /api/v1",
    {
      kind: SpanKind.CLIENT,
      attributes: {
        "http.request.method": request.method,
        "http.route": routePattern,
        "http.request_id": requestId,
      },
    },
    parentCtx,
    async (span) => {
      injectTraceHeaders(forwardHeaders);
      try {
        const fetchInit: RequestInit & { duplex?: "half" } = {
          method: request.method,
          headers: forwardHeaders,
          redirect: "manual",
          cache: "no-store",
          signal: AbortSignal.any([
            request.signal,
            AbortSignal.timeout(PROXY_TIMEOUT_MS),
          ]),
        };
        if (hasBody) {
          fetchInit.body = request.body;
          fetchInit.duplex = "half";
        }
        const upstream = await fetch(targetUrl, fetchInit);

        const durationSec = (performance.now() - started) / 1000;
        recordProxyUpstreamDuration(upstream.status, durationSec);
        span.setAttribute("http.response.status_code", upstream.status);
        if (upstream.status >= 500) {
          span.setStatus({ code: SpanStatusCode.ERROR });
        }

        const responseHeaders = new Headers();
        const contentType = upstream.headers.get("content-type");
        if (contentType) responseHeaders.set("content-type", contentType);
        const disposition = upstream.headers.get("content-disposition");
        if (disposition) responseHeaders.set("content-disposition", disposition);
        const location = upstream.headers.get("location");
        if (location) responseHeaders.set("location", location);
        const retryAfter = upstream.headers.get("retry-after");
        if (retryAfter) responseHeaders.set("retry-after", retryAfter);
        const responseTime = upstream.headers.get("x-response-time-ms");
        if (responseTime) responseHeaders.set("x-response-time-ms", responseTime);
        responseHeaders.set(
          "x-request-id",
          upstream.headers.get("x-request-id") || requestId
        );

        const setCookies =
          typeof upstream.headers.getSetCookie === "function"
            ? upstream.headers.getSetCookie()
            : [];
        for (const c of setCookies) {
          responseHeaders.append("set-cookie", c);
        }

        if (upstream.status === 204 || upstream.status === 304) {
          return new NextResponse(null, {
            status: upstream.status,
            headers: responseHeaders,
          });
        }

        return new NextResponse(upstream.body, {
          status: upstream.status,
          headers: responseHeaders,
        });
      } catch (err) {
        const durationSec = (performance.now() - started) / 1000;
        recordProxyUpstreamDuration(502, durationSec);
        span.recordException(err as Error);
        span.setStatus({ code: SpanStatusCode.ERROR, message: "Upstream unreachable" });
        logger.error(
          {
            request_id: requestId,
            route: routePattern,
            method: request.method,
            duration_ms: Math.round(durationSec * 1000),
            err: err instanceof Error ? err.message : String(err),
          },
          "proxy.upstream_error"
        );
        return NextResponse.json(
          {
            success: false,
            message: "Unable to reach backend API service.",
            error_code: "INTERNAL_SERVER_ERROR",
          },
          { status: 502, headers: { "x-request-id": requestId } }
        );
      } finally {
        span.end();
      }
    }
  );
}

export const GET = proxyRequest;
export const POST = proxyRequest;
export const PUT = proxyRequest;
export const PATCH = proxyRequest;
export const DELETE = proxyRequest;
