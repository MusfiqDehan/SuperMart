import { beforeEach, describe, expect, it, vi } from "vitest";
import { NextRequest } from "next/server";
import {
  detectClientEnvironment,
  detectPwaPlatform,
  resolveRecommendedDownload,
} from "@/lib/pwa/use-pwa-install";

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

describe("detectPwaPlatform & detectClientEnvironment", () => {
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

  it("detects OS & browser accurately across Ubuntu Linux, Windows, macOS, Android, iOS", () => {
    const linux = detectClientEnvironment(
      "Mozilla/5.0 (X11; Ubuntu; Linux x86_64) AppleWebKit/537.36 Chrome/125.0.0.0 Safari/537.36",
      0,
      true
    );
    expect(linux.os).toBe("linux");
    expect(linux.osLabel).toBe("Linux (Ubuntu)");
    expect(linux.browser).toBe("chrome");

    const win = detectClientEnvironment(
      "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/125.0.0.0 Safari/537.36 Edg/125.0.0.0",
      0,
      true
    );
    expect(win.os).toBe("windows");
    expect(win.browser).toBe("edge");

    const mac = detectClientEnvironment(
      "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_5) AppleWebKit/605.1.15 Version/17.5 Safari/605.1.15",
      0,
      true
    );
    expect(mac.os).toBe("macos");
    expect(mac.browser).toBe("safari");

    const android = detectClientEnvironment(
      "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 Chrome/125.0.0.0 Mobile Safari/537.36",
      5,
      true
    );
    expect(android.os).toBe("android");
    expect(android.browser).toBe("chrome");
  });

  it("resolves primary & secondary native downloads for detected OS", () => {
    const releases = {
      version: "1.0.0",
      linux_deb: "https://dl.example.com/app.deb",
      linux_appimage: "https://dl.example.com/app.AppImage",
      windows: "https://dl.example.com/app.msi",
      macos: "https://dl.example.com/app.dmg",
      android_apk: "https://dl.example.com/app.apk",
    };

    const linuxResolved = resolveRecommendedDownload("linux", releases);
    expect(linuxResolved.primary?.key).toBe("linux_deb");
    expect(linuxResolved.secondary).toHaveLength(1);
    expect(linuxResolved.secondary[0]?.key).toBe("linux_appimage");
    expect(linuxResolved.others.map((o) => o.os)).toEqual(["windows", "macos", "android"]);

    const winResolved = resolveRecommendedDownload("windows", releases);
    expect(winResolved.primary?.key).toBe("windows");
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
      storefrontLogoUrl: null,
      socialCoverUrl: null,
      pwaInstallable: false,
      appReleases: {},
      version: "abc123",
    });

    const req = new NextRequest("http://starter.localhost/manifest.webmanifest?surface=storefront", {
      headers: { host: "starter.localhost" },
    });
    const res = await getManifest(req);
    expect(res.status).toBe(404);
  });

  it("emits distinct surface icons, standalone-first display_override, and proper apex scopes", async () => {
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
      storefrontLogoUrl: null,
      socialCoverUrl: null,
      pwaInstallable: true,
      appReleases: {},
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
    expect(sf.display_override).toEqual(["standalone", "minimal-ui"]);
    expect(sf.icons.every((i: { src: string }) => i.src.includes("surface=storefront"))).toBe(true);

    const wsRes = await getManifest(
      new NextRequest("http://fresh.localhost/manifest.webmanifest?surface=workspace", {
        headers: { host: "fresh.localhost" },
      })
    );
    expect(wsRes.status).toBe(200);
    const ws = await wsRes.json();
    expect(ws.id).toBe("/?app=workspace");
    expect(ws.start_url).toBe("/dashboard?source=pwa");
    expect(ws.icons.every((i: { src: string }) => i.src.includes("surface=workspace"))).toBe(true);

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
      storefrontLogoUrl: null,
      socialCoverUrl: null,
      pwaInstallable: true,
      appReleases: {},
      version: "plat1",
    });

    // Apex marketing root has scope="/" (not "/platform")
    const mktRes = await getManifest(
      new NextRequest("http://localhost/manifest.webmanifest?surface=marketing", {
        headers: { host: "localhost" },
      })
    );
    expect(mktRes.status).toBe(200);
    const mkt = await mktRes.json();
    expect(mkt.scope).toBe("/");
    expect(mkt.start_url).toBe("/?source=pwa");

    // Platform Admin stays scoped to "/platform"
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
