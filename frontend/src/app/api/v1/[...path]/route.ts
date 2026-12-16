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

const tracer = trace.getTracer("supermart.frontend.proxy");

const PASS_THROUGH_HEADERS = [
  "accept",
  "authorization",
  "content-type",
  "cookie",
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

function lowCardinalityRoute(pathSegments: string[]): string {
  const prefix = pathSegments.slice(0, 2).join("/");
  return prefix ? `/api/v1/${prefix}/*` : "/api/v1/*";
}

async function proxyRequest(
  request: NextRequest,
  context: { params: Promise<{ path: string[] }> }
) {
  const { path } = await context.params;
  const joined = path.join("/");
  const trailing = joined.endsWith("/") ? "" : "/";
  const search = request.nextUrl.search || "";
  const targetUrl = `${INTERNAL_API_URL}/api/v1/${joined}${trailing}${search}`;

  const requestId = resolveRequestId(request.headers.get("x-request-id"));
  const routePattern = lowCardinalityRoute(path);

  const forwardHeaders = new Headers();
  const incomingHost =
    request.headers.get("x-forwarded-host") ||
    request.headers.get("host") ||
    "localhost";
  forwardHeaders.set("Host", incomingHost.split(":")[0] || "localhost");
  forwardHeaders.set("X-Requested-With", "XMLHttpRequest");
  forwardHeaders.set("X-Request-ID", requestId);

  for (const header of PASS_THROUGH_HEADERS) {
    const val = request.headers.get(header);
    if (val) {
      forwardHeaders.set(header, val);
    }
  }

  const hasBody = !["GET", "HEAD"].includes(request.method.toUpperCase());
  const body = hasBody ? await request.arrayBuffer() : undefined;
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
        const upstream = await fetch(targetUrl, {
          method: request.method,
          headers: forwardHeaders,
          body,
          redirect: "manual",
          cache: "no-store",
        });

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
