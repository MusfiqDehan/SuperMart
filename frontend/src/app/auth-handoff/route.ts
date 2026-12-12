import { NextRequest, NextResponse } from "next/server";

const INTERNAL_API_URL = (
  process.env.INTERNAL_API_URL || "http://localhost:8002"
).replace(/\/+$/, "");

/**
 * Single-use cross-subdomain login handoff handler.
 * Lives at `/auth-handoff` (outside `/api/*`) so Traefik routes it to Next.js.
 */
export async function GET(request: NextRequest) {
  const code = request.nextUrl.searchParams.get("code") || "";
  const nextPath = request.nextUrl.searchParams.get("next") || "/dashboard";
  const safeNext =
    nextPath.startsWith("/") && !nextPath.startsWith("//")
      ? nextPath
      : "/dashboard";

  if (!code) {
    return NextResponse.redirect(new URL("/login?error=missing_handoff", request.url));
  }

  const incomingHost =
    request.headers.get("x-forwarded-host") ||
    request.headers.get("host") ||
    "localhost:3002";

  const upstream = await fetch(
    `${INTERNAL_API_URL}/api/v1/tenancy/auth/handoff/exchange/`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Host: incomingHost.split(":")[0] || "localhost",
        "X-Requested-With": "XMLHttpRequest",
      },
      body: JSON.stringify({ code }),
      cache: "no-store",
    }
  );

  if (!upstream.ok) {
    return NextResponse.redirect(
      new URL("/login?error=invalid_handoff", request.url)
    );
  }

  const redirect = NextResponse.redirect(new URL(safeNext, request.url));
  const setCookies =
    typeof upstream.headers.getSetCookie === "function"
      ? upstream.headers.getSetCookie()
      : [];

  for (const cookieStr of setCookies) {
    redirect.headers.append("set-cookie", cookieStr);
  }

  return redirect;
}
