import { NextRequest, NextResponse } from "next/server";
import { resolveRequestId } from "@/lib/observability/request-id";
import { injectTraceHeaders } from "@/lib/observability/tracing";

const INTERNAL_API_URL = (
  process.env.INTERNAL_API_URL || "http://localhost:8002"
).replace(/\/+$/, "");

const TRACE_HEADERS = ["traceparent", "tracestate", "baggage", "sentry-trace"] as const;

export async function GET(
  request: NextRequest,
  context: { params: Promise<{ path: string[] }> }
) {
  const { path } = await context.params;
  const targetUrl = `${INTERNAL_API_URL}/media/${path.join("/")}`;
  const incomingHost =
    request.headers.get("x-forwarded-host") ||
    request.headers.get("host") ||
    "localhost";

  const requestId = resolveRequestId(request.headers.get("x-request-id"));
  const forwardHeaders = new Headers({
    Host: incomingHost.split(":")[0] || "localhost",
    "X-Request-ID": requestId,
  });
  for (const header of TRACE_HEADERS) {
    const val = request.headers.get(header);
    if (val) forwardHeaders.set(header, val);
  }
  if (!forwardHeaders.has("traceparent")) {
    injectTraceHeaders(forwardHeaders);
  }

  try {
    const upstream = await fetch(targetUrl, {
      headers: forwardHeaders,
    });
    if (!upstream.ok) {
      return new NextResponse("Not found", {
        status: upstream.status,
        headers: { "x-request-id": requestId },
      });
    }
    const headers = new Headers();
    const ct = upstream.headers.get("content-type");
    if (ct) headers.set("content-type", ct);
    const etag = upstream.headers.get("etag");
    if (etag) headers.set("etag", etag);
    headers.set("cache-control", "public, max-age=31536000, immutable");
    headers.set("x-request-id", upstream.headers.get("x-request-id") || requestId);
    return new NextResponse(upstream.body, { status: upstream.status, headers });
  } catch {
    return new NextResponse("Not found", {
      status: 404,
      headers: { "x-request-id": requestId },
    });
  }
}
