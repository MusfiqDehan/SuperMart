import { NextRequest, NextResponse } from "next/server";
import { resolveRequestId } from "@/lib/observability/request-id";
import { injectTraceHeaders } from "@/lib/observability/tracing";

const INTERNAL_API_URL = (
  process.env.INTERNAL_API_URL || "http://localhost:8002"
).replace(/\/+$/, "");
const INTERNAL_API_ORIGIN = new URL(INTERNAL_API_URL).origin;
const MEDIA_TIMEOUT_MS = 15_000;
const INVALID_SEGMENT_RE = /[\\/?#%\x00-\x1f]/;
const SAFE_HOST_RE = /^[a-z0-9.-]+(?::\d{1,5})?$/i;

const TRACE_HEADERS = ["traceparent", "tracestate", "baggage", "sentry-trace"] as const;
const CONDITIONAL_HEADERS = ["if-none-match", "if-modified-since", "range"] as const;

const SAFE_INLINE_MEDIA_TYPES = new Set([
  "image/png",
  "image/jpeg",
  "image/jpg",
  "image/webp",
  "image/avif",
  "image/gif",
  "image/x-icon",
  "image/vnd.microsoft.icon",
]);

function isSafeInlineContentType(contentType: string): boolean {
  const base = contentType.split(";")[0]?.trim().toLowerCase() || "";
  if (SAFE_INLINE_MEDIA_TYPES.has(base)) return true;
  if (base.startsWith("video/") || base.startsWith("audio/")) return true;
  return false;
}

export async function GET(
  request: NextRequest,
  context: { params: Promise<{ path: string[] }> }
) {
  const { path } = await context.params;
  const requestId = resolveRequestId(request.headers.get("x-request-id"));

  if (!Array.isArray(path) || path.length === 0) {
    return new NextResponse("Not found", {
      status: 404,
      headers: { "x-request-id": requestId },
    });
  }

  const encodedSegments: string[] = [];
  for (const seg of path) {
    if (!seg || seg === "." || seg === ".." || INVALID_SEGMENT_RE.test(seg)) {
      return new NextResponse("Invalid path", {
        status: 400,
        headers: { "x-request-id": requestId },
      });
    }
    encodedSegments.push(encodeURIComponent(seg));
  }

  const targetUrlObj = new URL(`/media/${encodedSegments.join("/")}`, INTERNAL_API_URL);
  if (
    targetUrlObj.origin !== INTERNAL_API_ORIGIN ||
    !targetUrlObj.pathname.startsWith("/media/")
  ) {
    return new NextResponse("Invalid path", {
      status: 400,
      headers: { "x-request-id": requestId },
    });
  }

  const rawHost = (
    request.headers.get("x-forwarded-host")?.split(",")[0]?.trim() ||
    request.headers.get("host")?.trim() ||
    "localhost"
  ).toLowerCase();
  const safeHost = (SAFE_HOST_RE.test(rawHost) ? rawHost : "localhost").split(":")[0] || "localhost";

  const forwardHeaders = new Headers({
    Host: safeHost,
    "X-Request-ID": requestId,
  });
  for (const header of TRACE_HEADERS) {
    const val = request.headers.get(header);
    if (val) forwardHeaders.set(header, val);
  }
  for (const header of CONDITIONAL_HEADERS) {
    const val = request.headers.get(header);
    if (val) forwardHeaders.set(header, val);
  }
  if (!forwardHeaders.has("traceparent")) {
    injectTraceHeaders(forwardHeaders);
  }

  try {
    const upstream = await fetch(targetUrlObj.toString(), {
      headers: forwardHeaders,
      redirect: "manual",
      signal: AbortSignal.any([
        request.signal,
        AbortSignal.timeout(MEDIA_TIMEOUT_MS),
      ]),
    });

    const responseHeaders = new Headers();
    responseHeaders.set("x-request-id", upstream.headers.get("x-request-id") || requestId);
    responseHeaders.set("x-content-type-options", "nosniff");
    responseHeaders.set("content-security-policy", "default-src 'none'; sandbox");

    if (upstream.status === 304) {
      const etag = upstream.headers.get("etag");
      if (etag) responseHeaders.set("etag", etag);
      const lastModified = upstream.headers.get("last-modified");
      if (lastModified) responseHeaders.set("last-modified", lastModified);
      return new NextResponse(null, { status: 304, headers: responseHeaders });
    }

    if (!upstream.ok && upstream.status !== 206) {
      return new NextResponse("Not found", {
        status: upstream.status,
        headers: { "x-request-id": requestId },
      });
    }

    const ct = upstream.headers.get("content-type") || "application/octet-stream";
    responseHeaders.set("content-type", ct);
    if (!isSafeInlineContentType(ct)) {
      responseHeaders.set("content-disposition", "attachment");
    }

    for (const h of ["etag", "last-modified", "content-length", "accept-ranges", "content-range"]) {
      const val = upstream.headers.get(h);
      if (val) responseHeaders.set(h, val);
    }

    const upstreamCacheControl = upstream.headers.get("cache-control");
    responseHeaders.set(
      "cache-control",
      upstreamCacheControl || "public, max-age=31536000, immutable"
    );

    return new NextResponse(upstream.body, {
      status: upstream.status,
      headers: responseHeaders,
    });
  } catch {
    return new NextResponse("Not found", {
      status: 404,
      headers: { "x-request-id": requestId },
    });
  }
}
