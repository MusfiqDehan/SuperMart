import fs from "node:fs";
import path from "node:path";
import { cache } from "react";
import sharp from "sharp";
import { classifyHost, getRootDomain } from "@/lib/tenant/host";
import {
  DEFAULT_BRAND_PRIMARY,
  DEFAULT_BRAND_SECONDARY,
  normalizeBrandHex,
} from "@/lib/theme/brand-palette";
import { isValidThemeKey, type ThemeKey } from "@/themes/schema";

const INTERNAL_API_URL = (
  process.env.INTERNAL_API_URL || "http://localhost:8002"
).replace(/\/+$/, "");
const INTERNAL_API_ORIGIN = new URL(INTERNAL_API_URL).origin;
const SAFE_HOST_RE = /^[a-z0-9.-]+(?::\d{1,5})?$/i;
const MAX_ASSET_BYTES = 5 * 1024 * 1024; // 5 MiB
export const SHARP_MAX_INPUT_PIXELS = 25_000_000;
const BRANDING_CACHE_TTL_MS = 30_000;
const BRANDING_CACHE_MAX_ENTRIES = 200;

const brandingLruCache = new Map<
  string,
  { expiresAt: number; value: HostBrandingInfo }
>();

export interface TenantAppReleaseEntry {
  version?: string;
  windows?: string;
  macos?: string;
  linux_deb?: string;
  linux_appimage?: string;
  android_apk?: string;
  ios_url?: string;
}

export interface TenantAppReleases {
  storefront?: TenantAppReleaseEntry;
  workspace?: TenantAppReleaseEntry;
}

export interface HostBrandingInfo {
  scope: "platform" | "tenant";
  name: string;
  tagline: string;
  domain: string;
  primaryColor: string;
  secondaryColor: string;
  activeTheme: ThemeKey;
  faviconUrl: string | null;
  logoUrl: string | null;
  storefrontLogoUrl: string | null;
  socialCoverUrl: string | null;
  pwaInstallable: boolean;
  appReleases: TenantAppReleases;
  version: string;
}

const backdropCache = new Map<string, string>();

function hexToRgb(hex: string): [number, number, number] {
  const clean = normalizeBrandHex(hex).slice(1);
  return [
    parseInt(clean.slice(0, 2), 16),
    parseInt(clean.slice(2, 4), 16),
    parseInt(clean.slice(4, 6), 16),
  ];
}

export function readableForegroundForHex(hex: string): string {
  const [r, g, b] = hexToRgb(hex);
  const toLinear = (c: number) => {
    const s = c / 255;
    return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
  };
  const lum = 0.2126 * toLinear(r) + 0.7152 * toLinear(g) + 0.0722 * toLinear(b);
  return lum > 0.42 ? "#0f0a1e" : "#ffffff";
}

export function buildSuperMartMarkSvg(primaryColor: string, size = 64): string {
  const fill = normalizeBrandHex(primaryColor, DEFAULT_BRAND_PRIMARY);
  const fg = readableForegroundForHex(fill);
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${size}" height="${size}" viewBox="0 0 40 40" fill="none">
  <rect x="2" y="2" width="36" height="36" rx="10" fill="${fill}"/>
  <path d="M20 2H28C33.5228 2 38 6.47715 38 12V20L20 2Z" fill="#FFFFFF" fill-opacity="0.16"/>
  <path d="M27.8 11.4H16.4C13.6 11.4 11.6 13.1 11.6 15.5C11.6 17.9 13.5 19.3 16.6 19.9L23.2 21.1C24.5 21.35 25.1 21.9 25.1 22.8C25.1 23.85 24.1 24.6 22.3 24.6H12.2L10.4 28.4H22.8C26.4 28.4 29.2 26.2 29.2 22.9C29.2 19.9 27.1 18.2 23.7 17.5L17.4 16.3C16.2 16.05 15.6 15.6 15.6 14.9C15.6 14.1 16.4 13.5 17.8 13.5H26.4L27.8 11.4Z" fill="${fg}"/>
  <path d="M11.8 25.8L10.4 28.4H17.2L18.6 25.8H11.8Z" fill="${fg}" fill-opacity="0.45"/>
  <path d="M29.6 8.2L30.45 10.35L32.6 11.2L30.45 12.05L29.6 14.2L28.75 12.05L26.6 11.2L28.75 10.35L29.6 8.2Z" fill="${fg}"/>
</svg>`;
}

/**
 * Full-bleed opaque icon variant for iOS Apple Touch icons and Android adaptive maskable icons.
 * Keeps the glyph inside the central safe zone (~64% for maskable, ~80% for apple) with zero transparent corners.
 */
export function buildOpaqueSuperMartMarkSvg(
  primaryColor: string,
  size = 512,
  mode: "apple" | "maskable" = "maskable"
): string {
  const fill = normalizeBrandHex(primaryColor, DEFAULT_BRAND_PRIMARY);
  const fg = readableForegroundForHex(fill);
  const scale = mode === "maskable" ? 0.66 : 0.84;
  const offset = ((1 - scale) * 40) / 2;
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${size}" height="${size}" viewBox="0 0 40 40" fill="none">
  <rect x="0" y="0" width="40" height="40" fill="${fill}"/>
  <path d="M20 0H40V20L20 0Z" fill="#FFFFFF" fill-opacity="0.14"/>
  <g transform="translate(${offset.toFixed(2)} ${offset.toFixed(2)}) scale(${scale})">
    <path d="M27.8 11.4H16.4C13.6 11.4 11.6 13.1 11.6 15.5C11.6 17.9 13.5 19.3 16.6 19.9L23.2 21.1C24.5 21.35 25.1 21.9 25.1 22.8C25.1 23.85 24.1 24.6 22.3 24.6H12.2L10.4 28.4H22.8C26.4 28.4 29.2 26.2 29.2 22.9C29.2 19.9 27.1 18.2 23.7 17.5L17.4 16.3C16.2 16.05 15.6 15.6 15.6 14.9C15.6 14.1 16.4 13.5 17.8 13.5H26.4L27.8 11.4Z" fill="${fg}"/>
    <path d="M11.8 25.8L10.4 28.4H17.2L18.6 25.8H11.8Z" fill="${fg}" fill-opacity="0.45"/>
    <path d="M29.6 8.2L30.45 10.35L32.6 11.2L30.45 12.05L29.6 14.2L28.75 12.05L26.6 11.2L28.75 10.35L29.6 8.2Z" fill="${fg}"/>
  </g>
</svg>`;
}

function escapeXml(raw: string): string {
  return raw
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&apos;");
}

function extractInitials(name: string): string {
  const words = name
    .replace(/[^a-zA-Z0-9\s]/g, " ")
    .trim()
    .split(/\s+/)
    .filter(Boolean);
  const first = words[0];
  const second = words[1];
  if (!first) return "SM";
  if (!second) return first.slice(0, 2).toUpperCase();
  return `${first.charAt(0)}${second.charAt(0)}`.toUpperCase();
}

/**
 * Distinct per-tenant monogram icon used when a tenant has not uploaded a custom logo/favicon yet.
 * Visually differentiates Storefront (vibrant brand card) vs Workspace/POS (deep slate/secondary frame with brand accent).
 */
export function buildTenantMonogramSvg(
  name: string,
  primaryColor: string,
  secondaryColor: string,
  size = 512,
  purpose: "standard" | "apple" | "maskable" = "standard",
  surface: "storefront" | "workspace" = "storefront"
): string {
  const primary = normalizeBrandHex(primaryColor, DEFAULT_BRAND_PRIMARY);
  const secondary = normalizeBrandHex(secondaryColor, DEFAULT_BRAND_SECONDARY);
  const bg = surface === "workspace" ? secondary : primary;
  const accent = surface === "workspace" ? primary : secondary;
  const fg = readableForegroundForHex(bg);
  const initials = escapeXml(extractInitials(name));

  const isFullBleed = purpose !== "standard";
  const fontSize = purpose === "maskable" ? 13 : 16;
  const textY = surface === "workspace" ? 23.5 : 25;

  const shape = isFullBleed
    ? `<rect x="0" y="0" width="40" height="40" fill="${bg}"/>`
    : `<rect x="2" y="2" width="36" height="36" rx="10" fill="${bg}"/>`;

  const surfaceAccent =
    surface === "workspace"
      ? `<rect x="${isFullBleed ? 6 : 7}" y="${isFullBleed ? 29.5 : 30}" width="${isFullBleed ? 28 : 26}" height="3" rx="1.5" fill="${accent}"/>`
      : `<path d="M20 ${isFullBleed ? 0 : 2}H${isFullBleed ? 40 : 28}${isFullBleed ? "V20L20 0Z" : "C33.52 2 38 6.48 38 12V20L20 2Z"}" fill="#FFFFFF" fill-opacity="0.14"/>`;

  return `<svg xmlns="http://www.w3.org/2000/svg" width="${size}" height="${size}" viewBox="0 0 40 40" fill="none">
  ${shape}
  ${surfaceAccent}
  <text x="20" y="${textY}" text-anchor="middle" fill="${fg}" font-family="system-ui, -apple-system, BlinkMacSystemFont, sans-serif" font-size="${fontSize}" font-weight="800" letter-spacing="-0.5">${initials}</text>
</svg>`;
}

export function resolveRequestHost(hdrs: Headers): string {
  const candidates = [
    hdrs.get("x-forwarded-host")?.split(",")[0],
    hdrs.get("host"),
    getRootDomain(),
    "localhost",
  ];
  for (const candidate of candidates) {
    const cleaned = (candidate || "").trim().toLowerCase();
    if (cleaned && SAFE_HOST_RE.test(cleaned)) {
      return cleaned;
    }
  }
  return "localhost";
}

export function buildRequestOrigin(hdrs: Headers): string {
  const rawHost = resolveRequestHost(hdrs);
  const protoHeader = hdrs.get("x-forwarded-proto")?.split(",")[0]?.trim().toLowerCase();
  const isLocal =
    rawHost.startsWith("localhost") ||
    rawHost.endsWith(".localhost") ||
    rawHost.includes(".localhost:") ||
    rawHost.startsWith("127.0.0.1");
  const scheme =
    protoHeader === "http" || protoHeader === "https"
      ? protoHeader
      : isLocal
        ? "http"
        : "https";
  return `${scheme}://${rawHost}`;
}

function buildVersionHash(parts: Array<string | null | undefined>): string {
  const joined = parts.filter(Boolean).join("|");
  let hash = 2166136261;
  for (let i = 0; i < joined.length; i += 1) {
    hash ^= joined.charCodeAt(i);
    hash = Math.imul(hash, 16777619);
  }
  return (hash >>> 0).toString(36);
}

function extractAssetUrl(raw: unknown): string | null {
  if (!raw) return null;
  if (typeof raw === "string") return raw.trim() || null;
  if (typeof raw === "object" && "url" in raw) {
    const u = (raw as { url?: unknown }).url;
    return typeof u === "string" && u.trim() ? u.trim() : null;
  }
  return null;
}

async function fetchHostBrandingUncached(
  rawHost: string,
  forceScope?: "platform" | "tenant"
): Promise<HostBrandingInfo> {
  const hostNoPort = rawHost.split(":")[0]?.trim().toLowerCase() || "localhost";
  const classification = classifyHost(rawHost);
  const effectiveScope: "platform" | "tenant" =
    forceScope ?? (classification.kind === "tenant" ? "tenant" : "platform");

  const cacheKey = `${effectiveScope}:${hostNoPort}`;
  const cached = brandingLruCache.get(cacheKey);
  if (cached && cached.expiresAt > Date.now()) {
    return cached.value;
  }

  if (effectiveScope === "platform") {
    let primaryColor = DEFAULT_BRAND_PRIMARY;
    let secondaryColor = DEFAULT_BRAND_SECONDARY;
    let faviconUrl: string | null = null;
    let socialCoverUrl: string | null = null;

    try {
      const res = await fetch(`${INTERNAL_API_URL}/api/v1/tenancy/public/branding/`, {
        headers: { Accept: "application/json", Host: hostNoPort },
        cache: "no-store",
        signal: AbortSignal.timeout(5_000),
      });
      if (res.ok) {
        const json = (await res.json().catch(() => null)) as {
          data?: Record<string, unknown>;
        } | null;
        const d = json?.data;
        if (d) {
          primaryColor = normalizeBrandHex(String(d.primary_color ?? ""), DEFAULT_BRAND_PRIMARY);
          secondaryColor = normalizeBrandHex(
            String(d.secondary_color ?? ""),
            DEFAULT_BRAND_SECONDARY
          );
          faviconUrl = extractAssetUrl(d.favicon);
          socialCoverUrl = extractAssetUrl(d.social_cover);
        }
      }
    } catch {
      // Fallback gracefully during static builds or transient backend downtime
    }

    const displayDomain =
      hostNoPort === "localhost" || hostNoPort === "127.0.0.1"
        ? "supermart.musfiqdehan.com"
        : hostNoPort;

    const platformInfo: HostBrandingInfo = {
      scope: "platform",
      name: "SuperMart",
      tagline: "Multi-Tenant Retail, POS & Storefront Cloud",
      domain: displayDomain,
      primaryColor,
      secondaryColor,
      activeTheme: "supermarket",
      faviconUrl,
      logoUrl: null,
      storefrontLogoUrl: null,
      socialCoverUrl,
      pwaInstallable: true,
      appReleases: {},
      version: buildVersionHash([primaryColor, secondaryColor, faviconUrl, socialCoverUrl]),
    };
    if (brandingLruCache.size >= BRANDING_CACHE_MAX_ENTRIES) {
      const oldestKey = brandingLruCache.keys().next().value;
      if (oldestKey) brandingLruCache.delete(oldestKey);
    }
    brandingLruCache.set(cacheKey, {
      expiresAt: Date.now() + BRANDING_CACHE_TTL_MS,
      value: platformInfo,
    });
    return platformInfo;
  }

  // Tenant scope: fetch public/resolve + storefront config in parallel
  let name = "SuperMart Store";
  let tagline = "Fresh groceries, pantry staples, and everyday essentials delivered fast.";
  let primaryColor = DEFAULT_BRAND_PRIMARY;
  let secondaryColor = DEFAULT_BRAND_SECONDARY;
  let activeTheme: ThemeKey = "supermarket";
  let faviconUrl: string | null = null;
  let logoUrl: string | null = null;
  let storefrontLogoUrl: string | null = null;
  let socialCoverUrl: string | null = null;
  let pwaInstallable = false;
  let appReleases: TenantAppReleases = {};

  try {
    const [resolveRes, cfgRes] = await Promise.all([
      fetch(
        `${INTERNAL_API_URL}/api/v1/tenancy/public/resolve/?host=${encodeURIComponent(hostNoPort)}`,
        {
          headers: { Accept: "application/json", Host: hostNoPort },
          cache: "no-store",
          signal: AbortSignal.timeout(5_000),
        }
      ).catch(() => null),
      fetch(`${INTERNAL_API_URL}/api/v1/ecommerce/storefront/config/`, {
        headers: { Accept: "application/json", Host: hostNoPort },
        cache: "no-store",
        signal: AbortSignal.timeout(5_000),
      }).catch(() => null),
    ]);

    if (resolveRes?.ok) {
      const json = (await resolveRes.json().catch(() => null)) as {
        data?: Record<string, unknown>;
      } | null;
      const d = json?.data;
      if (d && d.resolved !== false) {
        if (d.name) name = String(d.name);
        if (d.primary_color) {
          primaryColor = normalizeBrandHex(String(d.primary_color), DEFAULT_BRAND_PRIMARY);
        }
        if (d.secondary_color) {
          secondaryColor = normalizeBrandHex(String(d.secondary_color), DEFAULT_BRAND_SECONDARY);
        }
        if (isValidThemeKey(d.active_theme)) activeTheme = d.active_theme;
        faviconUrl = extractAssetUrl(d.favicon);
        logoUrl = extractAssetUrl(d.company_logo);
        storefrontLogoUrl = extractAssetUrl(d.storefront_logo);
        socialCoverUrl = extractAssetUrl(d.social_cover);
        pwaInstallable = Boolean(d.pwa_installable);
        if (d.app_releases && typeof d.app_releases === "object") {
          appReleases = d.app_releases as TenantAppReleases;
        }
      }
    }

    if (cfgRes?.ok) {
      const json = (await cfgRes.json().catch(() => null)) as {
        data?: Record<string, unknown>;
      } | null;
      const d = json?.data;
      if (d) {
        const themeCfg = (d.theme_config ?? d.published_config) as
          | Record<string, unknown>
          | undefined;
        if (typeof themeCfg?.tagline === "string" && themeCfg.tagline.trim()) {
          tagline = themeCfg.tagline.trim();
        } else if (typeof d.announcement === "string" && d.announcement.trim()) {
          tagline = d.announcement.trim();
        }
        if (isValidThemeKey(d.active_theme)) activeTheme = d.active_theme;
        if (!faviconUrl) faviconUrl = extractAssetUrl(d.favicon);
        if (!logoUrl) logoUrl = extractAssetUrl(d.company_logo);
        if (!storefrontLogoUrl) storefrontLogoUrl = extractAssetUrl(d.storefront_logo);
        if (!socialCoverUrl) socialCoverUrl = extractAssetUrl(d.social_cover);
      }
    }
  } catch {
    // Graceful fallback
  }

  const tenantInfo: HostBrandingInfo = {
    scope: "tenant",
    name,
    tagline,
    domain: hostNoPort,
    primaryColor,
    secondaryColor,
    activeTheme,
    faviconUrl,
    logoUrl,
    storefrontLogoUrl,
    socialCoverUrl,
    pwaInstallable,
    appReleases,
    version: buildVersionHash([
      name,
      primaryColor,
      secondaryColor,
      activeTheme,
      faviconUrl,
      logoUrl,
      storefrontLogoUrl,
      socialCoverUrl,
      String(pwaInstallable),
    ]),
  };
  if (brandingLruCache.size >= BRANDING_CACHE_MAX_ENTRIES) {
    const oldestKey = brandingLruCache.keys().next().value;
    if (oldestKey) brandingLruCache.delete(oldestKey);
  }
  brandingLruCache.set(cacheKey, {
    expiresAt: Date.now() + BRANDING_CACHE_TTL_MS,
    value: tenantInfo,
  });
  return tenantInfo;
}

export const fetchHostBranding = cache(fetchHostBrandingUncached);

export async function fetchInternalAssetBuffer(
  assetUrl: string,
  host: string
): Promise<Buffer | null> {
  if (!assetUrl) return null;
  const trimmed = assetUrl.trim();
  // Restrict server-side asset fetches strictly to internal /media/ paths
  // (preventing SSRF against internal services or arbitrary remote origins).
  let relativeMediaPath: string | null = null;
  if (trimmed.startsWith("/api/media/")) {
    relativeMediaPath = `/media/${trimmed.slice("/api/media/".length)}`;
  } else if (trimmed.startsWith("/media/")) {
    relativeMediaPath = trimmed;
  } else {
    return null;
  }

  let targetUrlObj: URL;
  try {
    targetUrlObj = new URL(relativeMediaPath, INTERNAL_API_URL);
  } catch {
    return null;
  }
  if (
    targetUrlObj.origin !== INTERNAL_API_ORIGIN ||
    !targetUrlObj.pathname.startsWith("/media/") ||
    relativeMediaPath.includes("..") ||
    relativeMediaPath.includes("\\")
  ) {
    return null;
  }

  const safeHost = (host.split(",")[0]?.trim().split(":")[0] || "localhost").toLowerCase();
  try {
    const res = await fetch(targetUrlObj.toString(), {
      headers: { Host: SAFE_HOST_RE.test(safeHost) ? safeHost : "localhost" },
      cache: "no-store",
      redirect: "manual",
      signal: AbortSignal.timeout(5_000),
    });
    if (!res.ok) return null;
    const ct = (res.headers.get("content-type") || "").split(";")[0]?.trim().toLowerCase() || "";
    if (ct && !ct.startsWith("image/")) {
      return null;
    }
    const contentLen = Number(res.headers.get("content-length") || "0");
    if (Number.isFinite(contentLen) && contentLen > MAX_ASSET_BYTES) {
      return null;
    }
    if (!res.body) {
      const arr = await res.arrayBuffer();
      return arr.byteLength <= MAX_ASSET_BYTES ? Buffer.from(arr) : null;
    }
    const reader = res.body.getReader();
    const chunks: Uint8Array[] = [];
    let total = 0;
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      if (value) {
        total += value.byteLength;
        if (total > MAX_ASSET_BYTES) {
          await reader.cancel().catch(() => {});
          return null;
        }
        chunks.push(value);
      }
    }
    return Buffer.concat(chunks, total);
  } catch {
    return null;
  }
}

export async function bufferToPngDataUrl(
  buf: Buffer,
  opts: { width?: number; height?: number; fit?: "contain" | "cover" } = {}
): Promise<string | null> {
  try {
    let pipeline = sharp(buf, { limitInputPixels: SHARP_MAX_INPUT_PIXELS });
    if (opts.width || opts.height) {
      pipeline = pipeline.resize(opts.width, opts.height, {
        fit: opts.fit ?? "contain",
        background: { r: 255, g: 255, b: 255, alpha: 0 },
      });
    }
    const png = await pipeline.png({ compressionLevel: 7 }).toBuffer();
    return `data:image/png;base64,${png.toString("base64")}`;
  } catch {
    return null;
  }
}

export function loadLocalOgBackdropDataUrl(plate: string): string | null {
  const safeName = plate.replace(/[^a-z0-9-]/gi, "");
  const cached = backdropCache.get(safeName);
  if (cached) return cached;

  const filePath = path.join(process.cwd(), "public", "og", `${safeName}.jpg`);
  try {
    const raw = fs.readFileSync(filePath);
    const dataUrl = `data:image/jpeg;base64,${raw.toString("base64")}`;
    backdropCache.set(safeName, dataUrl);
    return dataUrl;
  } catch {
    return null;
  }
}

export function ogBackdropForTheme(theme: ThemeKey): string {
  switch (theme) {
    case "minimal":
      return "og-theme-minimal";
    case "boutique":
      return "og-theme-boutique";
    case "marketplace":
      return "og-theme-marketplace";
    case "supermarket":
    default:
      return "og-theme-supermarket";
  }
}
