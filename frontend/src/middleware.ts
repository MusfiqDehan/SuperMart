import { NextResponse, type NextRequest } from "next/server";
import { classifyHost } from "@/lib/tenant/host";

const BYPASS_PREFIXES = [
  "/_next",
  "/healthz",
  "/auth-handoff",
  "/tenant",
  "/api",
  "/monitoring",
  "/media",
  "/layers",
  "/icons",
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

export function middleware(request: NextRequest) {
  const { pathname } = request.nextUrl;

  if (BYPASS_PREFIXES.some((prefix) => pathname === prefix || pathname.startsWith(`${prefix}/`))) {
    return NextResponse.next();
  }

  const hostHeader =
    request.headers.get("x-forwarded-host") || request.headers.get("host");
  const classification = classifyHost(hostHeader);

  if (classification.kind === "apex") {
    // Prevent accidental navigation to tenant dashboard directly on apex
    if (pathname === "/dashboard" || pathname.startsWith("/dashboard/")) {
      const url = request.nextUrl.clone();
      url.pathname = "/login";
      url.searchParams.set("next", pathname);
      return NextResponse.redirect(url);
    }
    return NextResponse.next();
  }

  // Tenant subdomain (*.supermart.musfiqdehan.com / *.localhost) or verified custom domain
  const url = request.nextUrl.clone();
  const isTenantAdminRoute = TENANT_ADMIN_PREFIXES.some(
    (prefix) => pathname === prefix || pathname.startsWith(`${prefix}/`)
  );

  if (isTenantAdminRoute) {
    url.pathname = `/tenant/admin${pathname}`;
  } else {
    url.pathname = pathname === "/" ? "/tenant/storefront" : `/tenant/storefront${pathname}`;
  }

  const requestHeaders = new Headers(request.headers);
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
    "/((?!_next/static|_next/image|api/|monitoring|media/|layers/|icons/|healthz|sw\\.js|manifest\\.webmanifest|offline|\\.well-known|robots\\.txt|sitemap\\.xml|favicon\\.ico).*)",
  ],
};
