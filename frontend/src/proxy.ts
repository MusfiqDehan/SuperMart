import { NextResponse, type NextRequest } from "next/server";
import { classifyHost } from "@/lib/tenant/host";

const BYPASS_PREFIXES = [
  "/_next",
  "/healthz",
  "/auth-handoff",
  "/api",
  "/monitoring",
  "/media",
  "/layers",
  "/icons",
  "/og",
  "/themes",
  "/sw.js",
  "/manifest.webmanifest",
  "/offline",
  "/.well-known",
  "/robots.txt",
  "/sitemap.xml",
  "/favicon.ico",
];

const TENANT_ADMIN_PREFIXES = [
  "/dashboard",
  "/pos",
  "/login",
  "/setup-password",
  "/forgot-password",
  "/invite",
];

function stripInternalHeaders(headers: Headers): Headers {
  const cleaned = new Headers(headers);
  cleaned.delete("x-supermart-host");
  cleaned.delete("x-supermart-subdomain");
  cleaned.delete("x-supermart-custom-domain");
  return cleaned;
}

export function proxy(request: NextRequest) {
  const { pathname } = request.nextUrl;

  // Block direct external access to internal App Router rewrite segments.
  if (pathname === "/tenant" || pathname.startsWith("/tenant/")) {
    return new NextResponse(null, { status: 404 });
  }

  const requestHeaders = stripInternalHeaders(request.headers);

  if (
    BYPASS_PREFIXES.some(
      (prefix) => pathname === prefix || pathname.startsWith(`${prefix}/`)
    )
  ) {
    return NextResponse.next({ request: { headers: requestHeaders } });
  }

  const rawForwardedHost = request.headers.get("x-forwarded-host");
  const hostHeader =
    (rawForwardedHost ? rawForwardedHost.split(",")[0]?.trim() : null) ||
    request.headers.get("host");
  const classification = classifyHost(hostHeader);

  if (classification.kind === "apex") {
    // Prevent accidental navigation to tenant dashboard directly on apex
    if (pathname === "/dashboard" || pathname.startsWith("/dashboard/")) {
      const url = request.nextUrl.clone();
      url.pathname = "/login";
      url.searchParams.set("next", pathname);
      return NextResponse.redirect(url);
    }
    return NextResponse.next({ request: { headers: requestHeaders } });
  }

  // Tenant subdomain (*.supermart.musfiqdehan.com / *.localhost) or verified custom domain
  const url = request.nextUrl.clone();
  const isTenantAdminRoute = TENANT_ADMIN_PREFIXES.some(
    (prefix) => pathname === prefix || pathname.startsWith(`${prefix}/`)
  );

  if (isTenantAdminRoute) {
    url.pathname = `/tenant/admin${pathname}`;
  } else {
    url.pathname =
      pathname === "/" ? "/tenant/storefront" : `/tenant/storefront${pathname}`;
  }

  requestHeaders.set("x-supermart-host", classification.host);
  if (classification.subdomain) {
    requestHeaders.set("x-supermart-subdomain", classification.subdomain);
  }
  requestHeaders.set(
    "x-supermart-custom-domain",
    classification.isCustomDomain ? "1" : "0"
  );

  return NextResponse.rewrite(url, {
    request: { headers: requestHeaders },
  });
}

export const config = {
  matcher: [
    "/((?!_next/static|_next/image|api(?:/|$)|monitoring(?:/|$)|media(?:/|$)|layers(?:/|$)|icons(?:/|$)|og(?:/|$)|themes(?:/|$)|auth-handoff(?:/|$)|healthz(?:/|$)|sw\\.js$|manifest\\.webmanifest$|offline(?:/|$)|\\.well-known(?:/|$)|robots\\.txt$|sitemap\\.xml$|favicon\\.ico$).*)",
  ],
};
