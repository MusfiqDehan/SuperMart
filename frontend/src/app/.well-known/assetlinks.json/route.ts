import { NextRequest, NextResponse } from "next/server";
import { resolveRequestHost } from "@/lib/seo/branding-metadata";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

/**
 * Android Digital Asset Links (/.well-known/assetlinks.json) for future Play Store TWA packaging.
 *
 * Configure either:
 * - PWA_ANDROID_ASSETLINKS_MAP_JSON='{"store.example.com": [{...}]}' (per-tenant / host map)
 * - PWA_ANDROID_ASSETLINKS_JSON='[{...}]' (global fallback array)
 */
export async function GET(request: NextRequest) {
  const rawHost = resolveRequestHost(request.headers);
  const hostNoPort = rawHost.split(":")[0]?.trim().toLowerCase() || "localhost";

  let statements: unknown[] = [];

  const mapRaw = process.env.PWA_ANDROID_ASSETLINKS_MAP_JSON;
  if (mapRaw) {
    try {
      const parsed = JSON.parse(mapRaw) as Record<string, unknown>;
      const match = parsed[hostNoPort] ?? parsed[rawHost];
      if (Array.isArray(match)) {
        statements = match;
      }
    } catch {
      // Ignore malformed env JSON and fall back cleanly
    }
  }

  if (statements.length === 0 && process.env.PWA_ANDROID_ASSETLINKS_JSON) {
    try {
      const parsed = JSON.parse(process.env.PWA_ANDROID_ASSETLINKS_JSON) as unknown;
      if (Array.isArray(parsed)) {
        statements = parsed;
      }
    } catch {
      // Ignore malformed env JSON
    }
  }

  return NextResponse.json(statements, {
    status: 200,
    headers: {
      "Content-Type": "application/json; charset=utf-8",
      "Cache-Control": "public, max-age=300, stale-while-revalidate=3600",
      Vary: "Host",
    },
  });
}
