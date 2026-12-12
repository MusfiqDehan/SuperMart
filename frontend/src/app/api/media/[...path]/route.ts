import { NextRequest, NextResponse } from "next/server";

const INTERNAL_API_URL = (
  process.env.INTERNAL_API_URL || "http://localhost:8002"
).replace(/\/+$/, "");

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

  try {
    const upstream = await fetch(targetUrl, {
      headers: { Host: incomingHost.split(":")[0] || "localhost" },
    });
    if (!upstream.ok) {
      return new NextResponse("Not found", { status: upstream.status });
    }
    const headers = new Headers();
    const ct = upstream.headers.get("content-type");
    if (ct) headers.set("content-type", ct);
    const etag = upstream.headers.get("etag");
    if (etag) headers.set("etag", etag);
    headers.set("cache-control", "public, max-age=31536000, immutable");
    return new NextResponse(upstream.body, { status: upstream.status, headers });
  } catch {
    return new NextResponse("Not found", { status: 404 });
  }
}
