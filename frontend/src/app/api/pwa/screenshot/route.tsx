import { ImageResponse } from "next/og";
import { NextRequest } from "next/server";
import {
  bufferToPngDataUrl,
  buildSuperMartMarkSvg,
  fetchHostBranding,
  fetchInternalAssetBuffer,
  loadLocalOgBackdropDataUrl,
  ogBackdropForTheme,
  readableForegroundForHex,
  resolveRequestHost,
} from "@/lib/seo/branding-metadata";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

type ScreenshotSurface = "storefront" | "workspace" | "platform";

function truncate(str: string, max: number): string {
  const clean = str.trim();
  return clean.length > max ? `${clean.slice(0, max - 1)}…` : clean;
}

export async function GET(request: NextRequest) {
  const sp = request.nextUrl.searchParams;
  const rawHost = resolveRequestHost(request.headers);
  const branding = await fetchHostBranding(rawHost);

  const surfaceParam = sp.get("surface");
  const surface: ScreenshotSurface =
    branding.scope === "platform" || surfaceParam === "platform"
      ? "platform"
      : surfaceParam === "workspace"
      ? "workspace"
      : "storefront";

  const formFactor = sp.get("form_factor") === "narrow" ? "narrow" : "wide";
  const width = formFactor === "narrow" ? 540 : 1280;
  const height = formFactor === "narrow" ? 960 : 720;

  const primaryColor = branding.primaryColor;
  const secondaryColor = branding.secondaryColor;
  const primaryFg = readableForegroundForHex(primaryColor);

  let markDataUrl: string | null = null;
  if (branding.scope === "tenant" && branding.logoUrl) {
    const logoBuf = await fetchInternalAssetBuffer(branding.logoUrl, rawHost);
    if (logoBuf) {
      markDataUrl = await bufferToPngDataUrl(logoBuf, {
        width: 96,
        height: 96,
        fit: "contain",
      });
    }
  }
  if (!markDataUrl) {
    const markSvg = buildSuperMartMarkSvg(primaryColor, 96);
    markDataUrl = await bufferToPngDataUrl(Buffer.from(markSvg), {
      width: 96,
      height: 96,
    });
  }

  const backdropPlate =
    surface === "storefront" ? ogBackdropForTheme(branding.activeTheme) : "og-platform";
  const backdropDataUrl = loadLocalOgBackdropDataUrl(backdropPlate);

  const title =
    surface === "platform"
      ? "SuperMart Platform"
      : surface === "workspace"
      ? `${truncate(branding.name, 26)} Workspace`
      : truncate(branding.name, 28);

  const badge =
    surface === "platform"
      ? "PLATFORM ADMIN APP"
      : surface === "workspace"
      ? "WORKSPACE & POS APP"
      : "ONLINE STORE APP";

  const subtitle =
    surface === "platform"
      ? "Monitor tenants, subscriptions, billing, and global feature flags in a dedicated app."
      : surface === "workspace"
      ? "Fast standalone POS terminal, live inventory control, and RBAC-scoped team workspace."
      : truncate(branding.tagline, 110);

  const highlights =
    surface === "platform"
      ? ["Live Tenant Control", "Package & Feature Flags", "Real-Time Alerts"]
      : surface === "workspace"
      ? ["Instant Web POS", "Role-Scoped Access", "Live Order Alerts"]
      : ["Instant Checkout", "Offline-Safe Cart", "Order Updates"];

  const isNarrow = formFactor === "narrow";

  return new ImageResponse(
    (
      <div
        style={{
          width: "100%",
          height: "100%",
          display: "flex",
          flexDirection: "column",
          justifyContent: "space-between",
          position: "relative",
          background: `linear-gradient(135deg, ${secondaryColor} 0%, #141124 55%, ${primaryColor} 100%)`,
          color: "#ffffff",
          padding: isNarrow ? "44px 36px" : "56px 68px",
          fontFamily: "sans-serif",
          overflow: "hidden",
        }}
      >
        {backdropDataUrl ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img
            src={backdropDataUrl}
            alt=""
            style={{
              position: "absolute",
              inset: 0,
              width: "100%",
              height: "100%",
              objectFit: "cover",
              opacity: 0.22,
            }}
          />
        ) : null}

        {/* Top Bar */}
        <div
          style={{
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            position: "relative",
          }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: 16 }}>
            {markDataUrl ? (
              <div
                style={{
                  width: 68,
                  height: 68,
                  borderRadius: 18,
                  background: "#ffffff",
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  padding: 8,
                }}
              >
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img
                  src={markDataUrl}
                  alt=""
                  style={{ width: "100%", height: "100%", objectFit: "contain" }}
                />
              </div>
            ) : null}
            <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
              <div
                style={{
                  fontSize: 14,
                  fontWeight: 700,
                  letterSpacing: 1.5,
                  color: "#e2dff5",
                }}
              >
                {badge}
              </div>
              <div style={{ fontSize: 18, color: "#cbd5e1" }}>{branding.domain}</div>
            </div>
          </div>

          {!isNarrow ? (
            <div
              style={{
                display: "flex",
                alignItems: "center",
                padding: "10px 18px",
                borderRadius: 999,
                background: primaryColor,
                color: primaryFg,
                fontSize: 16,
                fontWeight: 700,
              }}
            >
              Standalone App
            </div>
          ) : null}
        </div>

        {/* Hero Center */}
        <div
          style={{
            display: "flex",
            flexDirection: "column",
            gap: isNarrow ? 22 : 24,
            position: "relative",
            maxWidth: isNarrow ? "100%" : 860,
          }}
        >
          <div
            style={{
              fontSize: isNarrow ? 46 : 64,
              fontWeight: 800,
              lineHeight: 1.08,
              letterSpacing: -1,
            }}
          >
            {title}
          </div>
          <div
            style={{
              fontSize: isNarrow ? 22 : 26,
              lineHeight: 1.4,
              color: "#e2e8f0",
            }}
          >
            {subtitle}
          </div>

          {/* Mock App Cards */}
          <div
            style={{
              display: "flex",
              flexDirection: isNarrow ? "column" : "row",
              gap: 16,
              marginTop: 12,
            }}
          >
            {highlights.map((item) => (
              <div
                key={item}
                style={{
                  display: "flex",
                  alignItems: "center",
                  gap: 12,
                  padding: isNarrow ? "18px 20px" : "18px 24px",
                  borderRadius: 16,
                  background: "rgba(255, 255, 255, 0.12)",
                  border: "1px solid rgba(255, 255, 255, 0.2)",
                  fontSize: isNarrow ? 20 : 20,
                  fontWeight: 600,
                }}
              >
                <div
                  style={{
                    width: 12,
                    height: 12,
                    borderRadius: 999,
                    background: primaryColor,
                    border: "2px solid #ffffff",
                  }}
                />
                <span>{item}</span>
              </div>
            ))}
          </div>
        </div>

        {/* Bottom Footer */}
        <div
          style={{
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            position: "relative",
            borderTop: "1px solid rgba(255,255,255,0.18)",
            paddingTop: 20,
            fontSize: 16,
            color: "#cbd5e1",
          }}
        >
          <span>Windows · macOS · Linux · Android · iOS</span>
          <span>Installable PWA</span>
        </div>
      </div>
    ),
    {
      width,
      height,
      headers: {
        "Cache-Control": "public, max-age=3600, stale-while-revalidate=86400",
        Vary: "Host",
      },
    }
  );
}
