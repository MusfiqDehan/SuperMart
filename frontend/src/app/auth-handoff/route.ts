import { NextRequest, NextResponse } from "next/server";

const INTERNAL_API_URL = (
  process.env.INTERNAL_API_URL || "http://localhost:8002"
).replace(/\/+$/, "");

/**
 * Single-use cross-subdomain login handoff handler.
 * Lives at `/auth-handoff` (outside `/api/*`) so Traefik routes it to Next.js.
 * Handles both standard apex tenant login handoffs AND Google OAuth handoffs
 * (`source=google`, `portal=storefront|tenant_staff|platform`).
 */
export async function GET(request: NextRequest) {
  const code = request.nextUrl.searchParams.get("code") || "";
  const source = request.nextUrl.searchParams.get("source") || "";
  const portal = request.nextUrl.searchParams.get("portal") || "tenant_staff";
  const defaultNext =
    portal === "storefront"
      ? "/account"
      : portal === "platform"
        ? "/platform/dashboard"
        : "/dashboard/overview";
  const rawNext = request.nextUrl.searchParams.get("next") || defaultNext;
  const baseUrl = new URL(request.url);
  let redirectDestination = new URL(defaultNext, baseUrl);
  if (
    rawNext.startsWith("/") &&
    !rawNext.startsWith("//") &&
    !rawNext.includes("\\") &&
    !/[\r\n\t\x00-\x1f]/.test(rawNext)
  ) {
    try {
      const candidate = new URL(rawNext, baseUrl);
      if (candidate.origin === baseUrl.origin) {
        redirectDestination = candidate;
      }
    } catch {
      // Fall back to defaultNext
    }
  }

  const fallbackLogin =
    portal === "storefront"
      ? "/account/login"
      : portal === "platform"
        ? "/platform/login"
        : "/login";

  if (!code) {
    return NextResponse.redirect(
      new URL(`${fallbackLogin}?error=missing_handoff`, request.url)
    );
  }

  const incomingHost =
    request.headers.get("x-forwarded-host") ||
    request.headers.get("host") ||
    "localhost:3002";

  const exchangeEndpoint =
    source === "google"
      ? `${INTERNAL_API_URL}/api/v1/integrations/google/handoff/exchange/`
      : source === "meta"
        ? `${INTERNAL_API_URL}/api/v1/integrations/meta-auth/handoff/exchange/`
        : `${INTERNAL_API_URL}/api/v1/tenancy/auth/handoff/exchange/`;

  let upstream: Response;
  try {
    upstream = await fetch(exchangeEndpoint, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Host: incomingHost.split(",")[0]?.trim().split(":")[0] || "localhost",
        "X-Requested-With": "XMLHttpRequest",
      },
      body: JSON.stringify({ code }),
      cache: "no-store",
      signal: AbortSignal.timeout(5_000),
    });
  } catch {
    return NextResponse.redirect(
      new URL(`${fallbackLogin}?error=handoff_unavailable`, baseUrl)
    );
  }

  if (!upstream.ok) {
    return NextResponse.redirect(
      new URL(`${fallbackLogin}?error=invalid_handoff`, baseUrl)
    );
  }

  const redirect = NextResponse.redirect(redirectDestination);
  const setCookies =
    typeof upstream.headers.getSetCookie === "function"
      ? upstream.headers.getSetCookie()
      : [];

  for (const cookieStr of setCookies) {
    redirect.headers.append("set-cookie", cookieStr);
  }

  return redirect;
}
