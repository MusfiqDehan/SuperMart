import { NextRequest, NextResponse } from "next/server";
import sharp from "sharp";
import {
  buildOpaqueSuperMartMarkSvg,
  buildSuperMartMarkSvg,
  buildTenantMonogramSvg,
  fetchHostBranding,
  fetchInternalAssetBuffer,
  resolveRequestHost,
  SHARP_MAX_INPUT_PIXELS,
} from "@/lib/seo/branding-metadata";
import { normalizeBrandHex } from "@/lib/theme/brand-palette";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

const ALLOWED_SIZES = new Set([16, 32, 48, 64, 128, 144, 180, 192, 384, 512]);

function hasAdminPreviewSession(request: NextRequest): boolean {
  return Boolean(
    request.cookies.get("supermart_access")?.value ||
      request.cookies.get("supermart_platform_access")?.value
  );
}

export async function GET(request: NextRequest) {
  const url = request.nextUrl;
  const format = url.searchParams.get("format") === "png" ? "png" : "svg";
  const purposeParam = url.searchParams.get("purpose");
  const purpose: "standard" | "apple" | "maskable" =
    purposeParam === "apple"
      ? "apple"
      : purposeParam === "maskable"
      ? "maskable"
      : "standard";
  const surfaceParam = url.searchParams.get("surface");
  const requestedSize = Number(url.searchParams.get("size") || (format === "png" ? 192 : 64));
  const size = ALLOWED_SIZES.has(requestedSize) ? requestedSize : format === "png" ? 192 : 64;
  const allowPreview = hasAdminPreviewSession(request);
  const colorOverride = allowPreview ? url.searchParams.get("color") : null;
  const scopeOverride = allowPreview
    ? url.searchParams.get("scope") === "platform"
      ? "platform"
      : url.searchParams.get("scope") === "tenant"
        ? "tenant"
        : undefined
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

  const effectiveSurface: "platform" | "storefront" | "workspace" =
    branding.scope === "platform" || surfaceParam === "platform" || surfaceParam === "marketing"
      ? "platform"
      : surfaceParam === "workspace"
      ? "workspace"
      : "storefront";

  // Surface-aware icon priority chain:
  // Platform:   uploaded platform_favicon -> live-tinted SuperMartMark
  // Workspace:  uploaded company_logo -> distinct Tenant Workspace Monogram
  // Storefront: uploaded storefront_favicon -> uploaded storefront_logo -> company_logo -> distinct Tenant Storefront Monogram
  const customAssetUrl = colorOverride
    ? null
    : effectiveSurface === "platform"
    ? branding.faviconUrl
    : effectiveSurface === "workspace"
    ? branding.logoUrl
    : branding.faviconUrl || branding.storefrontLogoUrl || branding.logoUrl;

  if (customAssetUrl) {
    const rawBuf = await fetchInternalAssetBuffer(customAssetUrl, rawHost);
    if (rawBuf) {
      try {
        const pngSize = format === "png" ? size : 64;
        const padRatio = purpose === "maskable" ? 0.2 : purpose === "apple" ? 0.1 : 0.08;
        const padding = Math.max(2, Math.round(pngSize * padRatio));
        const inner = Math.max(12, pngSize - padding * 2);

        let pipeline = sharp(rawBuf, { limitInputPixels: SHARP_MAX_INPUT_PIXELS })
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
          .flatten({ background: { r: 255, g: 255, b: 255 } });

        if (purpose === "standard") {
          const radius = Math.round(pngSize * 0.22);
          const maskSvg = Buffer.from(
            `<svg width="${pngSize}" height="${pngSize}" xmlns="http://www.w3.org/2000/svg"><rect x="0" y="0" width="${pngSize}" height="${pngSize}" rx="${radius}" ry="${radius}" fill="#ffffff"/></svg>`
          );
          pipeline = pipeline.ensureAlpha().composite([{ input: maskSvg, blend: "dest-in" }]);
        }

        const iconPng = await pipeline.png({ compressionLevel: 8 }).toBuffer();

        return new NextResponse(new Uint8Array(iconPng), {
          status: 200,
          headers: {
            "Content-Type": "image/png",
            "Cache-Control": cacheHeader,
            Vary: "Host",
          },
        });
      } catch {
        // Fall through to crisp SuperMartMark vector if uploaded file fails decode
      }
    }
  }

  const svg =
    effectiveSurface === "platform"
      ? purpose === "standard"
        ? buildSuperMartMarkSvg(primaryColor, size)
        : buildOpaqueSuperMartMarkSvg(primaryColor, size, purpose)
      : buildTenantMonogramSvg(
          branding.name,
          primaryColor,
          branding.secondaryColor,
          size,
          purpose,
          effectiveSurface
        );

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
        Vary: "Host",
      },
    });
  }

  return new NextResponse(svg, {
    status: 200,
    headers: {
      "Content-Type": "image/svg+xml; charset=utf-8",
      "Cache-Control": cacheHeader,
      Vary: "Host",
    },
  });
}
