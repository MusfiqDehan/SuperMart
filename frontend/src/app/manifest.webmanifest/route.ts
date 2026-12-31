import { NextRequest, NextResponse } from "next/server";
import {
  fetchHostBranding,
  resolveRequestHost,
} from "@/lib/seo/branding-metadata";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

type ManifestSurface = "marketing" | "platform" | "storefront" | "workspace";

function resolveSurface(
  rawSurface: string | null,
  scope: "platform" | "tenant"
): ManifestSurface {
  if (scope === "platform") {
    return rawSurface === "platform" ? "platform" : "marketing";
  }
  if (rawSurface === "workspace") return "workspace";
  return "storefront";
}

function buildShortName(name: string, suffix?: string): string {
  const clean = name.trim() || "SuperMart";
  if (!suffix) return clean.slice(0, 18);
  const full = `${clean} ${suffix}`;
  if (full.length <= 18) return full;
  const maxBase = Math.max(4, 18 - suffix.length - 1);
  return `${clean.slice(0, maxBase).trim()} ${suffix}`;
}

export async function GET(request: NextRequest) {
  const rawHost = resolveRequestHost(request.headers);
  const branding = await fetchHostBranding(rawHost);

  // Enforce the backend pwa_installable feature flag on tenant domains.
  // Apex (SuperMart marketing & Platform Admin) is always installable.
  if (branding.scope === "tenant" && !branding.pwaInstallable) {
    return NextResponse.json(
      { detail: "Installable PWA is not enabled for this store." },
      {
        status: 404,
        headers: {
          "Cache-Control": "no-store",
        },
      }
    );
  }

  const surface = resolveSurface(
    request.nextUrl.searchParams.get("surface"),
    branding.scope
  );
  const v = encodeURIComponent(branding.version);
  const iconSurface =
    surface === "marketing" || surface === "platform" ? "platform" : surface;

  const iconAny144 = `/api/favicon?format=png&size=144&purpose=standard&surface=${iconSurface}&v=${v}`;
  const iconAny192 = `/api/favicon?format=png&size=192&purpose=standard&surface=${iconSurface}&v=${v}`;
  const iconAny384 = `/api/favicon?format=png&size=384&purpose=standard&surface=${iconSurface}&v=${v}`;
  const iconAny512 = `/api/favicon?format=png&size=512&purpose=standard&surface=${iconSurface}&v=${v}`;
  const iconMask192 = `/api/favicon?format=png&size=192&purpose=maskable&surface=${iconSurface}&v=${v}`;
  const iconMask512 = `/api/favicon?format=png&size=512&purpose=maskable&surface=${iconSurface}&v=${v}`;

  const icons = [
    { src: iconAny144, sizes: "144x144", type: "image/png", purpose: "any" },
    { src: iconAny192, sizes: "192x192", type: "image/png", purpose: "any" },
    { src: iconAny384, sizes: "384x384", type: "image/png", purpose: "any" },
    { src: iconAny512, sizes: "512x512", type: "image/png", purpose: "any" },
    { src: iconMask192, sizes: "192x192", type: "image/png", purpose: "maskable" },
    { src: iconMask512, sizes: "512x512", type: "image/png", purpose: "maskable" },
  ];

  const screenshotSurface = surface === "marketing" ? "platform" : surface;
  const screenshots = [
    {
      src: `/api/pwa/screenshot?surface=${screenshotSurface}&form_factor=wide&v=${v}`,
      sizes: "1280x720",
      type: "image/png",
      form_factor: "wide",
      label:
        surface === "workspace"
          ? `${branding.name} Desktop Workspace & POS`
          : surface === "platform"
          ? "SuperMart Platform Operations Console"
          : surface === "marketing"
          ? "SuperMart Multi-Tenant Retail Cloud"
          : `${branding.name} Desktop Storefront`,
    },
    {
      src: `/api/pwa/screenshot?surface=${screenshotSurface}&form_factor=narrow&v=${v}`,
      sizes: "540x960",
      type: "image/png",
      form_factor: "narrow",
      label:
        surface === "workspace"
          ? `${branding.name} Mobile Workspace & POS`
          : surface === "platform"
          ? "SuperMart Platform Mobile Console"
          : surface === "marketing"
          ? "SuperMart Mobile Experience"
          : `${branding.name} Mobile Storefront`,
    },
  ];

  const surfaceConfig =
    surface === "platform"
      ? {
          id: "/?app=platform",
          name: "SuperMart Platform Admin",
          short_name: "SM Platform",
          description: branding.tagline,
          start_url: "/platform/dashboard?source=pwa",
          scope: "/platform",
          categories: ["business", "productivity"],
          shortcuts: [
            {
              name: "Tenants",
              short_name: "Tenants",
              url: "/platform/tenants",
              icons: [{ src: iconAny192, sizes: "192x192", type: "image/png" }],
            },
            {
              name: "Analytics",
              short_name: "Analytics",
              url: "/platform/analytics",
              icons: [{ src: iconAny192, sizes: "192x192", type: "image/png" }],
            },
            {
              name: "Billing",
              short_name: "Billing",
              url: "/platform/billing",
              icons: [{ src: iconAny192, sizes: "192x192", type: "image/png" }],
            },
          ],
        }
      : surface === "marketing"
      ? {
          id: "/?app=supermart",
          name: "SuperMart",
          short_name: "SuperMart",
          description: branding.tagline,
          start_url: "/?source=pwa",
          scope: "/",
          categories: ["business", "shopping", "productivity"],
          shortcuts: [
            {
              name: "Sign In",
              short_name: "Login",
              url: "/login",
              icons: [{ src: iconAny192, sizes: "192x192", type: "image/png" }],
            },
            {
              name: "Pricing",
              short_name: "Pricing",
              url: "/pricing",
              icons: [{ src: iconAny192, sizes: "192x192", type: "image/png" }],
            },
          ],
        }
      : surface === "workspace"
      ? {
          id: "/?app=workspace",
          name: `${branding.name} Workspace`,
          short_name: buildShortName(branding.name, "POS"),
          description: `Manage ${branding.name} POS, inventory, orders, and team operations.`,
          start_url: "/dashboard?source=pwa",
          scope: "/",
          categories: ["business", "productivity", "finance"],
          shortcuts: [
            {
              name: "Web POS",
              short_name: "POS",
              url: "/pos",
              icons: [{ src: iconAny192, sizes: "192x192", type: "image/png" }],
            },
            {
              name: "Dashboard",
              short_name: "Overview",
              url: "/dashboard/overview",
              icons: [{ src: iconAny192, sizes: "192x192", type: "image/png" }],
            },
            {
              name: "Orders",
              short_name: "Orders",
              url: "/dashboard/orders",
              icons: [{ src: iconAny192, sizes: "192x192", type: "image/png" }],
            },
            {
              name: "Inventory",
              short_name: "Inventory",
              url: "/dashboard/inventory",
              icons: [{ src: iconAny192, sizes: "192x192", type: "image/png" }],
            },
          ],
        }
      : {
          id: "/?app=storefront",
          name: branding.name,
          short_name: buildShortName(branding.name),
          description: branding.tagline,
          start_url: "/?source=pwa",
          scope: "/",
          categories: ["shopping", "lifestyle"],
          shortcuts: [
            {
              name: "Browse Catalog",
              short_name: "Catalog",
              url: "/catalog",
              icons: [{ src: iconAny192, sizes: "192x192", type: "image/png" }],
            },
            {
              name: "Shopping Cart",
              short_name: "Cart",
              url: "/cart",
              icons: [{ src: iconAny192, sizes: "192x192", type: "image/png" }],
            },
            {
              name: "My Orders",
              short_name: "Orders",
              url: "/account/orders",
              icons: [{ src: iconAny192, sizes: "192x192", type: "image/png" }],
            },
          ],
        };

  const manifest = {
    ...surfaceConfig,
    display: "standalone",
    display_override: ["standalone", "minimal-ui"],
    orientation: "any",
    dir: "ltr",
    lang: "en",
    background_color: "#f8f7fc",
    theme_color: branding.primaryColor,
    prefer_related_applications: false,
    launch_handler: {
      client_mode: ["focus-existing", "auto"],
    },
    icons,
    screenshots,
  };

  return NextResponse.json(manifest, {
    status: 200,
    headers: {
      "Content-Type": "application/manifest+json; charset=utf-8",
      "Cache-Control": "public, max-age=300, stale-while-revalidate=3600",
      Vary: "Host",
    },
  });
}
