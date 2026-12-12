import { NextRequest, NextResponse } from "next/server";

const INTERNAL_API_URL = (
  process.env.INTERNAL_API_URL || "http://localhost:8002"
).replace(/\/+$/, "");

async function proxyRequest(
  request: NextRequest,
  context: { params: Promise<{ path: string[] }> }
) {
  const { path } = await context.params;
  const joined = path.join("/");
  const trailing = joined.endsWith("/") ? "" : "/";
  const search = request.nextUrl.search || "";
  const targetUrl = `${INTERNAL_API_URL}/api/v1/${joined}${trailing}${search}`;

  const forwardHeaders = new Headers();
  const incomingHost =
    request.headers.get("x-forwarded-host") ||
    request.headers.get("host") ||
    "localhost";
  forwardHeaders.set("Host", incomingHost.split(":")[0] || "localhost");
  forwardHeaders.set("X-Requested-With", "XMLHttpRequest");

  const passThrough = [
    "accept",
    "authorization",
    "content-type",
    "cookie",
    "x-tenant-subdomain",
    "x-store-cart",
    "x-forwarded-for",
    "x-forwarded-proto",
    "user-agent",
  ];
  for (const header of passThrough) {
    const val = request.headers.get(header);
    if (val) {
      forwardHeaders.set(header, val);
    }
  }

  const hasBody = !["GET", "HEAD"].includes(request.method.toUpperCase());
  const body = hasBody ? await request.arrayBuffer() : undefined;

  try {
    const upstream = await fetch(targetUrl, {
      method: request.method,
      headers: forwardHeaders,
      body,
      redirect: "manual",
      cache: "no-store",
    });

    const responseHeaders = new Headers();
    const contentType = upstream.headers.get("content-type");
    if (contentType) responseHeaders.set("content-type", contentType);
    const disposition = upstream.headers.get("content-disposition");
    if (disposition) responseHeaders.set("content-disposition", disposition);
    const location = upstream.headers.get("location");
    if (location) responseHeaders.set("location", location);
    const retryAfter = upstream.headers.get("retry-after");
    if (retryAfter) responseHeaders.set("retry-after", retryAfter);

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
  } catch {
    return NextResponse.json(
      {
        success: false,
        message: "Unable to reach backend API service.",
        error_code: "INTERNAL_SERVER_ERROR",
      },
      { status: 502 }
    );
  }
}

export const GET = proxyRequest;
export const POST = proxyRequest;
export const PUT = proxyRequest;
export const PATCH = proxyRequest;
export const DELETE = proxyRequest;
