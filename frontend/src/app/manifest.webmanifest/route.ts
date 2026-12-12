import { NextRequest, NextResponse } from "next/server";
import {
  fetchHostBranding,
  resolveRequestHost,
} from "@/lib/seo/branding-metadata";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export async function GET(request: NextRequest) {
  const rawHost = resolveRequestHost(request.headers);
  const branding = await fetchHostBranding(rawHost);

  const isPlatform = branding.scope === "platform";
  const v = encodeURIComponent(branding.version);

  const manifest = {
    name: isPlatform
      ? "SuperMart — Multi-Tenant Retail & E-Commerce SaaS"
      : `${branding.name} — Online Store`,
    short_name: isPlatform ? "SuperMart" : branding.name.slice(0, 18),
    description: branding.tagline,
    start_url: "/",
    display: "standalone",
    background_color: "#f8f7fc",
    theme_color: branding.primaryColor,
    orientation: "portrait-primary",
    categories: ["shopping", "business", "productivity"],
    icons: [
      {
        src: `/api/favicon?format=png&size=192&v=${v}`,
        sizes: "192x192",
        type: "image/png",
      },
      {
        src: `/api/favicon?format=png&size=512&v=${v}`,
        sizes: "512x512",
        type: "image/png",
      },
      {
        src: `/api/favicon?format=png&size=512&v=${v}`,
        sizes: "512x512",
        type: "image/png",
        purpose: "maskable",
      },
    ],
  };

  return NextResponse.json(manifest, {
    status: 200,
    headers: {
      "Content-Type": "application/manifest+json; charset=utf-8",
      "Cache-Control": "public, max-age=300, stale-while-revalidate=3600",
    },
  });
}
