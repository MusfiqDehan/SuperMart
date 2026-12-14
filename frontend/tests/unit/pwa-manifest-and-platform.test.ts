import { beforeEach, describe, expect, it, vi } from "vitest";
import { NextRequest } from "next/server";
import { detectPwaPlatform } from "@/lib/pwa/use-pwa-install";

const mockFetchHostBranding = vi.fn();

vi.mock("@/lib/seo/branding-metadata", async () => {
  const actual = await vi.importActual<typeof import("@/lib/seo/branding-metadata")>(
    "@/lib/seo/branding-metadata"
  );
  return {
    ...actual,
    fetchHostBranding: (...args: unknown[]) => mockFetchHostBranding(...args),
  };
});

import { GET as getManifest } from "@/app/manifest.webmanifest/route";

describe("detectPwaPlatform", () => {
  it("detects deferred Chromium install prompt first", () => {
    expect(detectPwaPlatform("Mozilla/5.0 Chrome/125.0", true)).toBe("chromium-prompt");
  });

  it("distinguishes iOS Safari vs iOS Chrome and iPadOS desktop UA", () => {
    expect(
      detectPwaPlatform(
        "Mozilla/5.0 (iPhone; CPU iPhone OS 17_4 like Mac OS X) AppleWebKit/605.1.15 Version/17.4 Mobile/15E148 Safari/604.1",
        false
      )
    ).toBe("ios-safari");

    expect(
      detectPwaPlatform(
        "Mozilla/5.0 (iPhone; CPU iPhone OS 17_4 like Mac OS X) AppleWebKit/605.1.15 CriOS/125.0 Mobile/15E148 Safari/604.1",
        false
      )
    ).toBe("ios-other");

    expect(
      detectPwaPlatform(
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 Version/17.4 Safari/605.1.15",
        false,
        5
      )
    ).toBe("ios-safari");
  });

  it("detects macOS Safari, desktop Firefox, and manual Chromium", () => {
    expect(
      detectPwaPlatform(
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 Version/17.4 Safari/605.1.15",
        false,
        0
      )
    ).toBe("macos-safari");

    expect(
      detectPwaPlatform(
        "Mozilla/5.0 (X11; Linux x86_64; rv:126.0) Gecko/20100101 Firefox/126.0",
        false
      )
    ).toBe("firefox");

    expect(
      detectPwaPlatform(
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/125.0.0.0 Safari/537.36",
        false
      )
    ).toBe("chromium-manual");
  });
});

describe("GET /manifest.webmanifest", () => {
  beforeEach(() => {
    mockFetchHostBranding.mockReset();
  });

  it("returns 404 when pwa_installable is false for a tenant", async () => {
    mockFetchHostBranding.mockResolvedValue({
      scope: "tenant",
      name: "Starter Shop",
      tagline: "Everyday goods",
      domain: "starter.localhost",
      primaryColor: "#7c3aed",
      secondaryColor: "#1e1b4b",
      activeTheme: "supermarket",
      faviconUrl: null,
      logoUrl: null,
      socialCoverUrl: null,
      pwaInstallable: false,
      version: "abc123",
    });

    const req = new NextRequest("http://starter.localhost/manifest.webmanifest?surface=storefront", {
      headers: { host: "starter.localhost" },
    });
    const res = await getManifest(req);
    expect(res.status).toBe(404);
  });

  it("emits distinct PWABuilder-ready manifests for storefront, workspace, and platform", async () => {
    mockFetchHostBranding.mockResolvedValue({
      scope: "tenant",
      name: "FreshMart",
      tagline: "Organic groceries",
      domain: "fresh.localhost",
      primaryColor: "#0f766e",
      secondaryColor: "#134e4a",
      activeTheme: "supermarket",
      faviconUrl: null,
      logoUrl: null,
      socialCoverUrl: null,
      pwaInstallable: true,
      version: "v42",
    });

    const sfRes = await getManifest(
      new NextRequest("http://fresh.localhost/manifest.webmanifest?surface=storefront", {
        headers: { host: "fresh.localhost" },
      })
    );
    expect(sfRes.status).toBe(200);
    const sf = await sfRes.json();
    expect(sf.id).toBe("/?app=storefront");
    expect(sf.start_url).toBe("/?source=pwa");
    expect(sf.orientation).toBe("any");
    expect(sf.icons.some((i: { purpose: string; src: string }) => i.purpose === "maskable" && i.src.includes("purpose=maskable"))).toBe(true);
    expect(sf.screenshots).toHaveLength(2);

    const wsRes = await getManifest(
      new NextRequest("http://fresh.localhost/manifest.webmanifest?surface=workspace", {
        headers: { host: "fresh.localhost" },
      })
    );
    expect(wsRes.status).toBe(200);
    const ws = await wsRes.json();
    expect(ws.id).toBe("/?app=workspace");
    expect(ws.start_url).toBe("/dashboard?source=pwa");
    expect(ws.shortcuts.some((s: { url: string }) => s.url === "/pos")).toBe(true);

    mockFetchHostBranding.mockResolvedValue({
      scope: "platform",
      name: "SuperMart",
      tagline: "Multi-Tenant Retail Cloud",
      domain: "supermart.musfiqdehan.com",
      primaryColor: "#7c3aed",
      secondaryColor: "#1e1b4b",
      activeTheme: "supermarket",
      faviconUrl: null,
      logoUrl: null,
      socialCoverUrl: null,
      pwaInstallable: true,
      version: "plat1",
    });

    const platRes = await getManifest(
      new NextRequest("http://localhost/manifest.webmanifest?surface=platform", {
        headers: { host: "localhost" },
      })
    );
    expect(platRes.status).toBe(200);
    const plat = await platRes.json();
    expect(plat.id).toBe("/?app=platform");
    expect(plat.start_url).toBe("/platform/dashboard?source=pwa");
    expect(plat.scope).toBe("/platform");
  });
});
