import { NextRequest, NextResponse } from "next/server";
import sharp from "sharp";
import {
  buildSuperMartMarkSvg,
  fetchHostBranding,
  fetchInternalAssetBuffer,
  resolveRequestHost,
} from "@/lib/seo/branding-metadata";
import { normalizeBrandHex } from "@/lib/theme/brand-palette";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

const ALLOWED_SIZES = new Set([16, 32, 48, 64, 128, 180, 192, 512]);

export async function GET(request: NextRequest) {
  const url = request.nextUrl;
  const format = url.searchParams.get("format") === "png" ? "png" : "svg";
  const requestedSize = Number(url.searchParams.get("size") || (format === "png" ? 192 : 64));
  const size = ALLOWED_SIZES.has(requestedSize) ? requestedSize : format === "png" ? 192 : 64;
  const colorOverride = url.searchParams.get("color");
  const scopeOverride =
    url.searchParams.get("scope") === "platform"
      ? "platform"
      : url.searchParams.get("scope") === "tenant"
      ? "tenant"
      : undefined;
  const isPreview = Boolean(colorOverride || scopeOverride);

  const rawHost = resolveRequestHost(request.headers);
  const branding = await fetchHostBranding(rawHost, scopeOverride);

  const primaryColor = colorOverride
    ? normalizeBrandHex(colorOverride, branding.primaryColor)
    : branding.primaryColor;

  const cacheHeader = isPreview
    ? "no-store"
    : "public, max-age=3600, stale-while-revalidate=86400";

  // Priority chain:
  // Platform: uploaded platform_favicon -> live-tinted SuperMartMark
  // Tenant:   uploaded storefront_favicon -> uploaded company_logo -> live-tinted SuperMartMark
  const customAssetUrl =
    !colorOverride && (branding.faviconUrl || (branding.scope === "tenant" ? branding.logoUrl : null));

  if (customAssetUrl) {
    const rawBuf = await fetchInternalAssetBuffer(customAssetUrl, rawHost);
    if (rawBuf) {
      try {
        const pngSize = format === "png" ? size : 64;
        const padding = Math.max(2, Math.round(pngSize * 0.08));
        const inner = Math.max(12, pngSize - padding * 2);
        const radius = Math.round(pngSize * 0.22);

        const maskSvg = Buffer.from(
          `<svg width="${pngSize}" height="${pngSize}" xmlns="http://www.w3.org/2000/svg"><rect x="0" y="0" width="${pngSize}" height="${pngSize}" rx="${radius}" ry="${radius}" fill="#ffffff"/></svg>`
        );

        const iconPng = await sharp(rawBuf)
          .resize(inner, inner, {
            fit: "contain",
            background: { r: 255, g: 255, b: 255, alpha: 0 },
          })
          .extend({
            top: padding,
            bottom: padding,
            left: padding,
            right: padding,
            background: { r: 255, g: 255, b: 255, alpha: 1 },
          })
          .composite([{ input: maskSvg, blend: "dest-in" }])
          .png({ compressionLevel: 8 })
          .toBuffer();

        return new NextResponse(new Uint8Array(iconPng), {
          status: 200,
          headers: {
            "Content-Type": "image/png",
            "Cache-Control": cacheHeader,
          },
        });
      } catch {
        // Fall through to crisp SuperMartMark vector if uploaded file fails decode
      }
    }
  }

  const svg = buildSuperMartMarkSvg(primaryColor, size);

  if (format === "png") {
    const pngBuf = await sharp(Buffer.from(svg))
      .resize(size, size)
      .png({ compressionLevel: 8 })
      .toBuffer();
    return new NextResponse(new Uint8Array(pngBuf), {
      status: 200,
      headers: {
        "Content-Type": "image/png",
        "Cache-Control": cacheHeader,
      },
    });
  }

  return new NextResponse(svg, {
    status: 200,
    headers: {
      "Content-Type": "image/svg+xml; charset=utf-8",
      "Cache-Control": cacheHeader,
    },
  });
}
