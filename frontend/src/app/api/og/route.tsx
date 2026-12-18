import { ImageResponse } from "next/og";
import { NextRequest, NextResponse } from "next/server";
import sharp from "sharp";
import {
  bufferToPngDataUrl,
  buildSuperMartMarkSvg,
  fetchHostBranding,
  fetchInternalAssetBuffer,
  loadLocalOgBackdropDataUrl,
  ogBackdropForTheme,
  readableForegroundForHex,
  resolveRequestHost,
  SHARP_MAX_INPUT_PIXELS,
} from "@/lib/seo/branding-metadata";
import { normalizeBrandHex } from "@/lib/theme/brand-palette";
import { isValidThemeKey } from "@/themes/schema";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

const INTERNAL_API_URL = (
  process.env.INTERNAL_API_URL || "http://localhost:8002"
).replace(/\/+$/, "");

const WIDTH = 1200;
const HEIGHT = 630;

function truncate(str: string, max: number): string {
  const clean = str.trim();
  return clean.length > max ? `${clean.slice(0, max - 1)}…` : clean;
}

export async function GET(request: NextRequest) {
  const sp = request.nextUrl.searchParams;
  const rawHost = resolveRequestHost(request.headers);
  const hostNoPort = rawHost.split(":")[0]?.trim().toLowerCase() || "localhost";

  const allowPreview = Boolean(
    request.cookies.get("supermart_access")?.value ||
      request.cookies.get("supermart_platform_access")?.value
  );

  const mode = sp.get("mode") || "auto";
  const slug = sp.get("slug") || "";
  const forceDynamic = allowPreview && sp.get("dynamic") === "1";
  const colorOverride = allowPreview ? sp.get("color") : null;
  const titleOverride = allowPreview ? sp.get("title") : null;
  const subtitleOverride = allowPreview ? sp.get("subtitle") : null;
  const themeOverride = allowPreview ? sp.get("theme") : null;
  const scopeOverride = allowPreview
    ? sp.get("scope") === "platform"
      ? "platform"
      : sp.get("scope") === "tenant"
        ? "tenant"
        : undefined
    : undefined;

  const isPreview = Boolean(
    colorOverride || titleOverride || subtitleOverride || themeOverride || scopeOverride || forceDynamic
  );
  const cacheHeader = isPreview
    ? "no-store"
    : "public, max-age=3600, stale-while-revalidate=86400";

  const branding = await fetchHostBranding(rawHost, scopeOverride);
  const primaryColor = colorOverride
    ? normalizeBrandHex(colorOverride, branding.primaryColor)
    : branding.primaryColor;
  const primaryFg = readableForegroundForHex(primaryColor);
  const activeTheme = isValidThemeKey(themeOverride) ? themeOverride : branding.activeTheme;

  // 1. If not a product card and not forced dynamic, serve custom uploaded social cover directly (normalized 1200x630)
  if (mode !== "product" && !forceDynamic && !colorOverride && !themeOverride && branding.socialCoverUrl) {
    const customBuf = await fetchInternalAssetBuffer(branding.socialCoverUrl, rawHost);
    if (customBuf) {
      try {
        const fitted = await sharp(customBuf, {
          limitInputPixels: SHARP_MAX_INPUT_PIXELS,
        })
          .resize(WIDTH, HEIGHT, { fit: "cover", position: "centre" })
          .jpeg({ quality: 86, mozjpeg: true })
          .toBuffer();
        return new NextResponse(new Uint8Array(fitted), {
          status: 200,
          headers: {
            "Content-Type": "image/jpeg",
            "Cache-Control": cacheHeader,
            Vary: "Host",
          },
        });
      } catch {
        // Fall back to dynamic composited card
      }
    }
  }

  // Prepare brand mark (tenant uploaded logo if present, else live-tinted SuperMartMark PNG data URL)
  let markDataUrl: string | null = null;
  if (branding.scope === "tenant" && branding.logoUrl) {
    const logoBuf = await fetchInternalAssetBuffer(branding.logoUrl, rawHost);
    if (logoBuf) {
      markDataUrl = await bufferToPngDataUrl(logoBuf, { width: 120, height: 120, fit: "contain" });
    }
  }
  if (!markDataUrl) {
    const markSvg = buildSuperMartMarkSvg(primaryColor, 96);
    markDataUrl = await bufferToPngDataUrl(Buffer.from(markSvg), { width: 96, height: 96 });
  }

  // 2. Product Detail Dynamic OG Card
  if (mode === "product" && slug) {
    let prodName = truncate(titleOverride || "Featured Product", 60);
    let prodPrice = "";
    let prodCategory = "In Stock";
    let inStock = true;
    let prodImgDataUrl: string | null = null;

    try {
      const isUuid =
        /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(slug);
      const queryParam = isUuid
        ? `id=${encodeURIComponent(slug)}`
        : `slug=${encodeURIComponent(slug)}`;
      const prodRes = await fetch(
        `${INTERNAL_API_URL}/api/v1/ecommerce/storefront/product/?${queryParam}`,
        {
          headers: { Accept: "application/json", Host: hostNoPort },
          cache: "no-store",
          signal: AbortSignal.timeout(5_000),
        }
      );
      if (prodRes.ok) {
        const json = (await prodRes.json().catch(() => null)) as {
          data?: Record<string, unknown>;
        } | null;
        const p = json?.data;
        if (p) {
          prodName = truncate(String(p.name ?? prodName), 60);
          const rawPrice = Number(p.selling_price ?? p.price ?? 0);
          if (rawPrice > 0) prodPrice = `$${rawPrice.toFixed(2)}`;
          const catObj = p.category as { name?: string } | string | null | undefined;
          if (typeof catObj === "object" && catObj?.name) {
            prodCategory = String(catObj.name);
          } else if (typeof p.category_name === "string" && p.category_name) {
            prodCategory = p.category_name;
          }
          const stockQty = Number(p.quantity_available ?? p.stock_quantity ?? 1);
          inStock = p.in_stock !== false && stockQty > 0;

          const images = Array.isArray(p.images) ? p.images : [];
          const first = images[0];
          const firstUrl =
            typeof first === "string"
              ? first
              : first && typeof first === "object" && "url" in first
              ? String((first as { url?: unknown }).url ?? "")
              : "";
          if (firstUrl) {
            const imgBuf = await fetchInternalAssetBuffer(firstUrl, rawHost);
            if (imgBuf) {
              prodImgDataUrl = await bufferToPngDataUrl(imgBuf, {
                width: 460,
                height: 460,
                fit: "contain",
              });
            }
          }
        }
      }
    } catch {
      // Render fallback product card gracefully
    }

    const backdrop = loadLocalOgBackdropDataUrl(ogBackdropForTheme(activeTheme));

    return new ImageResponse(
      (
        <div
          style={{
            width: "100%",
            height: "100%",
            display: "flex",
            position: "relative",
            backgroundColor: "#0e0b1c",
            fontFamily: "sans-serif",
            overflow: "hidden",
          }}
        >
          {backdrop ? (
            // eslint-disable-next-line @next/next/no-img-element
            <img
              src={backdrop}
              alt=""
              width={WIDTH}
              height={HEIGHT}
              style={{
                position: "absolute",
                inset: 0,
                width: "100%",
                height: "100%",
                objectFit: "cover",
                opacity: 0.42,
              }}
            />
          ) : null}

          {/* Left-to-right obsidian gradient */}
          <div
            style={{
              position: "absolute",
              inset: 0,
              background:
                "linear-gradient(95deg, rgba(12,9,24,0.96) 0%, rgba(15,11,30,0.88) 54%, rgba(15,11,30,0.58) 100%)",
            }}
          />

          {/* Top accent bar */}
          <div
            style={{
              position: "absolute",
              top: 0,
              left: 0,
              right: 0,
              height: 8,
              backgroundColor: primaryColor,
            }}
          />

          {/* Main split content */}
          <div
            style={{
              position: "relative",
              display: "flex",
              width: "100%",
              height: "100%",
              padding: "56px 64px",
              justifyContent: "space-between",
              alignItems: "center",
              gap: 48,
            }}
          >
            {/* Left column */}
            <div
              style={{
                display: "flex",
                flexDirection: "column",
                justifyContent: "space-between",
                height: "100%",
                width: 610,
              }}
            >
              {/* Brand header */}
              <div style={{ display: "flex", alignItems: "center", gap: 16 }}>
                {markDataUrl ? (
                  <div
                    style={{
                      display: "flex",
                      alignItems: "center",
                      justifyContent: "center",
                      width: 56,
                      height: 56,
                      borderRadius: 14,
                      backgroundColor: "rgba(255,255,255,0.96)",
                      padding: 6,
                    }}
                  >
                    {/* eslint-disable-next-line @next/next/no-img-element */}
                    <img src={markDataUrl} alt="" width={44} height={44} style={{ objectFit: "contain" }} />
                  </div>
                ) : null}
                <div style={{ display: "flex", flexDirection: "column" }}>
                  <span style={{ color: "#ffffff", fontSize: 24, fontWeight: 700 }}>
                    {truncate(branding.name, 28)}
                  </span>
                  <span style={{ color: "#b6aed1", fontSize: 16 }}>{branding.domain}</span>
                </div>
              </div>

              {/* Product Details */}
              <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
                <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
                  <span
                    style={{
                      display: "flex",
                      padding: "8px 16px",
                      borderRadius: 999,
                      backgroundColor: `${primaryColor}33`,
                      border: `1.5px solid ${primaryColor}`,
                      color: "#f4f0ff",
                      fontSize: 16,
                      fontWeight: 700,
                      letterSpacing: "0.08em",
                      textTransform: "uppercase",
                    }}
                  >
                    {truncate(prodCategory, 24)}
                  </span>
                  <span
                    style={{
                      display: "flex",
                      padding: "8px 16px",
                      borderRadius: 999,
                      backgroundColor: inStock ? "rgba(16,185,129,0.2)" : "rgba(239,68,68,0.22)",
                      border: inStock ? "1px solid rgba(52,211,153,0.6)" : "1px solid rgba(248,113,113,0.6)",
                      color: inStock ? "#6ee7b7" : "#fca5a5",
                      fontSize: 15,
                      fontWeight: 700,
                    }}
                  >
                    {inStock ? "In Stock" : "Out of Stock"}
                  </span>
                </div>

                <div
                  style={{
                    color: "#ffffff",
                    fontSize: 54,
                    fontWeight: 800,
                    lineHeight: 1.08,
                    letterSpacing: "-0.02em",
                  }}
                >
                  {prodName}
                </div>

                {prodPrice ? (
                  <div style={{ display: "flex", alignItems: "center", gap: 20, marginTop: 6 }}>
                    <span
                      style={{
                        display: "flex",
                        padding: "12px 28px",
                        borderRadius: 14,
                        backgroundColor: primaryColor,
                        color: primaryFg,
                        fontSize: 38,
                        fontWeight: 800,
                      }}
                    >
                      {prodPrice}
                    </span>
                    <span style={{ color: "#c9c2e0", fontSize: 20, fontWeight: 500 }}>
                      Order online for fast delivery
                    </span>
                  </div>
                ) : null}
              </div>

              <div style={{ display: "flex", color: "#9c93ba", fontSize: 16 }}>
                Shop directly at {branding.domain}
              </div>
            </div>

            {/* Right column: Product Photo Showcase Card */}
            <div
              style={{
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                width: 420,
                height: 460,
                borderRadius: 28,
                backgroundColor: "#ffffff",
                border: `4px solid ${primaryColor}`,
                boxShadow: "0 24px 60px rgba(0,0,0,0.45)",
                padding: 28,
              }}
            >
              {prodImgDataUrl ? (
                // eslint-disable-next-line @next/next/no-img-element
                <img
                  src={prodImgDataUrl}
                  alt=""
                  width={360}
                  height={360}
                  style={{ objectFit: "contain" }}
                />
              ) : (
                <div style={{ color: "#64748b", fontSize: 24, fontWeight: 700 }}>
                  {truncate(branding.name, 20)}
                </div>
              )}
            </div>
          </div>
        </div>
      ),
      {
        width: WIDTH,
        height: HEIGHT,
        headers: { "Cache-Control": cacheHeader, Vary: "Host" },
      }
    );
  }

  // 3. Platform Flagship OR Tenant Storefront Hybrid Nano Banana + Dynamic Cover
  const isPlatform = branding.scope === "platform";
  const plateName = isPlatform ? "og-platform" : ogBackdropForTheme(activeTheme);
  const backdrop = loadLocalOgBackdropDataUrl(plateName);

  const eyebrow = isPlatform
    ? "MULTI-TENANT RETAIL & SUPERMARKET OS"
    : `${activeTheme.toUpperCase()} ONLINE STOREFRONT`;
  const headline = truncate(titleOverride || (isPlatform ? "SuperMart" : branding.name), 38);
  const subtitle = truncate(
    subtitleOverride ||
      (isPlatform
        ? "Run modern supermarkets, multi-warehouse inventory, Web POS, and customizable storefronts in one retail cloud."
        : branding.tagline),
    125
  );

  return new ImageResponse(
    (
      <div
        style={{
          width: "100%",
          height: "100%",
          display: "flex",
          position: "relative",
          backgroundColor: "#0e0b1d",
          fontFamily: "sans-serif",
          overflow: "hidden",
        }}
      >
        {/* Bespoke Nano Banana 1200x630 Backdrop */}
        {backdrop ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img
            src={backdrop}
            alt=""
            width={WIDTH}
            height={HEIGHT}
            style={{
              position: "absolute",
              inset: 0,
              width: "100%",
              height: "100%",
              objectFit: "cover",
            }}
          />
        ) : null}

        {/* Directional dark-slate scrim preserving crisp left-side typography while letting right Nano Banana art shine */}
        <div
          style={{
            position: "absolute",
            inset: 0,
            background:
              "linear-gradient(92deg, rgba(11,8,23,0.93) 0%, rgba(13,10,28,0.82) 48%, rgba(13,10,28,0.18) 78%, rgba(13,10,28,0.06) 100%)",
          }}
        />

        {/* Subtle brand-colored ambient radial aura behind headline */}
        <div
          style={{
            position: "absolute",
            top: -120,
            left: -80,
            width: 560,
            height: 560,
            borderRadius: 999,
            background: `radial-gradient(circle, ${primaryColor}44 0%, rgba(0,0,0,0) 70%)`,
          }}
        />

        {/* Top primary accent hairline */}
        <div
          style={{
            position: "absolute",
            top: 0,
            left: 0,
            right: 0,
            height: 8,
            backgroundColor: primaryColor,
          }}
        />

        {/* Editorial Left Content Column */}
        <div
          style={{
            position: "relative",
            display: "flex",
            flexDirection: "column",
            justifyContent: "space-between",
            width: 720,
            height: "100%",
            padding: "56px 64px",
          }}
        >
          {/* Top Brand Lockup */}
          <div style={{ display: "flex", alignItems: "center", gap: 18 }}>
            {markDataUrl ? (
              <div
                style={{
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  width: 68,
                  height: 68,
                  borderRadius: 18,
                  backgroundColor:
                    branding.scope === "tenant" && branding.logoUrl
                      ? "rgba(255,255,255,0.96)"
                      : "rgba(255,255,255,0.06)",
                  border: `1.5px solid ${primaryColor}88`,
                  padding: branding.scope === "tenant" && branding.logoUrl ? 8 : 0,
                }}
              >
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img
                  src={markDataUrl}
                  alt=""
                  width={branding.scope === "tenant" && branding.logoUrl ? 52 : 64}
                  height={branding.scope === "tenant" && branding.logoUrl ? 52 : 64}
                  style={{ objectFit: "contain" }}
                />
              </div>
            ) : null}

            <div
              style={{
                display: "flex",
                padding: "8px 18px",
                borderRadius: 999,
                backgroundColor: `${primaryColor}2e`,
                border: `1.5px solid ${primaryColor}`,
                color: "#f4f1ff",
                fontSize: 15,
                fontWeight: 700,
                letterSpacing: "0.14em",
              }}
            >
              {eyebrow}
            </div>
          </div>

          {/* Monumental Title + Subtitle */}
          <div style={{ display: "flex", flexDirection: "column", gap: 20 }}>
            <div
              style={{
                color: isPlatform ? primaryColor : "#ffffff",
                fontSize: isPlatform ? 84 : 68,
                fontWeight: 800,
                lineHeight: 1.02,
                letterSpacing: "-0.03em",
              }}
            >
              {headline}
            </div>
            <div
              style={{
                color: "#d9d3ec",
                fontSize: 25,
                fontWeight: 500,
                lineHeight: 1.4,
                maxWidth: 620,
              }}
            >
              {subtitle}
            </div>
          </div>

          {/* Bottom Domain + Live CTA Pill */}
          <div style={{ display: "flex", alignItems: "center", gap: 16 }}>
            <div
              style={{
                display: "flex",
                alignItems: "center",
                gap: 10,
                padding: "12px 22px",
                borderRadius: 12,
                backgroundColor: primaryColor,
                color: primaryFg,
                fontSize: 19,
                fontWeight: 700,
              }}
            >
              {isPlatform ? "Launch Your Store" : "Shop Online Now"}
            </div>
            <div
              style={{
                display: "flex",
                padding: "12px 20px",
                borderRadius: 12,
                backgroundColor: "rgba(255,255,255,0.08)",
                border: "1px solid rgba(255,255,255,0.18)",
                color: "#f4f1ff",
                fontSize: 18,
                fontWeight: 600,
              }}
            >
              {branding.domain}
            </div>
          </div>
        </div>
      </div>
    ),
    {
      width: WIDTH,
      height: HEIGHT,
      headers: { "Cache-Control": cacheHeader, Vary: "Host" },
    }
  );
}
