#!/usr/bin/env node
/**
 * Per-Tenant White-Label Native App Branding Generator
 *
 * Fetches a tenant's live manifest & surface-specific 512x512 PNG icon
 * (Storefront vs Workspace/POS) and patches:
 *   - apps/desktop/src-tauri/tauri.conf.json + apps/desktop/icon.png
 *   - apps/mobile/capacitor.config.json      + apps/mobile/assets/icon-only.png
 *
 * Usage:
 *   bun scripts/brand-tenant-app.mjs --domain demo.supermart.musfiqdehan.com --surface workspace --version 1.0.0
 *   bun scripts/brand-tenant-app.mjs --domain demo.localhost:3002 --surface storefront --protocol http --dry-run
 */

import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(__dirname, "..");

export function parseCliArgs(argv) {
  const args = {};
  for (let i = 0; i < argv.length; i += 1) {
    const token = argv[i];
    if (!token.startsWith("--")) continue;
    const eq = token.indexOf("=");
    if (eq !== -1) {
      args[token.slice(2, eq)] = token.slice(eq + 1);
    } else if (argv[i + 1] && !argv[i + 1].startsWith("--")) {
      args[token.slice(2)] = argv[i + 1];
      i += 1;
    } else {
      args[token.slice(2)] = "true";
    }
  }
  return args;
}

export function buildTenantBundleId(domain, surface) {
  const hostNoPort = String(domain || "supermart")
    .trim()
    .toLowerCase()
    .split(":")[0];
  const slug = hostNoPort
    .replace(/[^a-z0-9]+/g, ".")
    .replace(/^\.+|\.+$/g, "")
    .split(".")
    .filter(Boolean)
    .slice(0, 3)
    .map((seg) => (/^[0-9]/.test(seg) ? `s${seg}` : seg))
    .join(".");
  const safeSurface = surface === "workspace" ? "workspace" : "storefront";
  return `com.supermart.tenant.${slug || "store"}.${safeSurface}`;
}

export function buildNativeAppConfigs({
  domain,
  surface,
  version = "1.0.0",
  appName,
  protocol = "https",
  themeColor = "#7C3AED",
  backgroundColor = "#f8f7fc",
  bundleId,
}) {
  const safeSurface = surface === "workspace" ? "workspace" : "storefront";
  const cleanDomain = domain.trim().replace(/^https?:\/\//i, "").replace(/\/+$/, "");
  const hostNoPort = cleanDomain.split(":")[0];
  const origin = `${protocol}://${cleanDomain}`;
  const startPath =
    safeSurface === "workspace" ? "/dashboard?source=native" : "/?source=native";
  const identifier = bundleId || buildTenantBundleId(cleanDomain, safeSurface);
  const productName =
    (appName || "").trim() ||
    (safeSurface === "workspace" ? "SuperMart Workspace" : "SuperMart Store");

  const tauriConfig = {
    $schema: "https://schema.tauri.app/config/2",
    productName,
    version,
    identifier,
    build: {
      frontendDist: "../dist",
    },
    app: {
      windows: [
        {
          label: "main",
          title: productName,
          url: `${origin}${startPath}`,
          width: 1280,
          height: 840,
          minWidth: 420,
          minHeight: 640,
          resizable: true,
          center: true,
        },
      ],
      security: {
        csp: null,
      },
    },
    bundle: {
      active: true,
      targets: "all",
      icon: [
        "icons/32x32.png",
        "icons/128x128.png",
        "icons/128x128@2x.png",
        "icons/icon.icns",
        "icons/icon.ico",
      ],
      linux: {
        deb: {
          section: "web",
          depends: [],
        },
        appimage: {
          bundleMediaFramework: false,
        },
      },
    },
  };

  const capacitorConfig = {
    appId: identifier,
    appName: productName,
    webDir: "www",
    server: {
      url: `${origin}${startPath}`,
      cleartext: protocol === "http",
      allowNavigation: [hostNoPort],
    },
    android: {
      backgroundColor,
    },
    ios: {
      contentInset: "automatic",
      backgroundColor,
    },
    plugins: {
      SplashScreen: {
        backgroundColor: themeColor,
      },
    },
  };

  return { identifier, productName, origin, tauriConfig, capacitorConfig };
}

async function main() {
  const args = parseCliArgs(process.argv.slice(2));
  const domain = args.domain;
  const surface = args.surface === "workspace" ? "workspace" : "storefront";
  const version = args.version || "1.0.0";
  const protocol =
    args.protocol ||
    (domain && (domain.includes("localhost") || domain.startsWith("127.0.0.1"))
      ? "http"
      : "https");
  const dryRun = args["dry-run"] === "true";

  if (!domain) {
    console.error(
      "Usage: bun scripts/brand-tenant-app.mjs --domain <tenant-host> --surface <storefront|workspace> [--version 1.0.0] [--name 'My Store'] [--dry-run]"
    );
    process.exit(1);
  }

  const cleanDomain = domain.trim().replace(/^https?:\/\//i, "").replace(/\/+$/, "");
  const origin = `${protocol}://${cleanDomain}`;

  let manifest = null;
  if (!args["skip-fetch"]) {
    const manifestUrl = `${origin}/manifest.webmanifest?surface=${surface}`;
    console.log(`Fetching manifest: ${manifestUrl}`);
    const res = await fetch(manifestUrl);
    if (!res.ok) {
      throw new Error(
        `Failed to fetch tenant manifest (${res.status}). Ensure pwa_installable is enabled for ${cleanDomain}.`
      );
    }
    manifest = await res.json();
  }

  const resolvedName = args.name || manifest?.name || cleanDomain;
  const themeColor = manifest?.theme_color || "#7C3AED";
  const backgroundColor = manifest?.background_color || "#f8f7fc";

  const { identifier, productName, tauriConfig, capacitorConfig } = buildNativeAppConfigs({
    domain: cleanDomain,
    surface,
    version,
    appName: resolvedName,
    protocol,
    themeColor,
    backgroundColor,
    bundleId: args["bundle-id"],
  });

  if (dryRun) {
    console.log(JSON.stringify({ identifier, productName, tauriConfig, capacitorConfig }, null, 2));
    return;
  }

  const desktopConfPath = path.join(REPO_ROOT, "apps/desktop/src-tauri/tauri.conf.json");
  const mobileConfPath = path.join(REPO_ROOT, "apps/mobile/capacitor.config.json");
  fs.writeFileSync(desktopConfPath, `${JSON.stringify(tauriConfig, null, 2)}\n`, "utf8");
  fs.writeFileSync(mobileConfPath, `${JSON.stringify(capacitorConfig, null, 2)}\n`, "utf8");

  if (!args["skip-fetch"]) {
    const iconUrl = `${origin}/api/favicon?format=png&size=512&purpose=standard&surface=${surface}`;
    const maskableUrl = `${origin}/api/favicon?format=png&size=512&purpose=maskable&surface=${surface}`;
    console.log(`Fetching 512x512 app icons for surface=${surface}...`);

    const [stdRes, maskRes] = await Promise.all([fetch(iconUrl), fetch(maskableUrl)]);
    if (!stdRes.ok) {
      throw new Error(`Failed to fetch app icon (${stdRes.status}) from ${iconUrl}`);
    }
    const stdBuf = Buffer.from(await stdRes.arrayBuffer());
    const maskBuf = maskRes.ok ? Buffer.from(await maskRes.arrayBuffer()) : stdBuf;

    const desktopIconPath = path.join(REPO_ROOT, "apps/desktop/icon.png");
    const mobileAssetsDir = path.join(REPO_ROOT, "apps/mobile/assets");
    fs.mkdirSync(mobileAssetsDir, { recursive: true });

    fs.writeFileSync(desktopIconPath, stdBuf);
    fs.writeFileSync(path.join(mobileAssetsDir, "icon-only.png"), stdBuf);
    fs.writeFileSync(path.join(mobileAssetsDir, "icon-foreground.png"), maskBuf);
    fs.writeFileSync(path.join(mobileAssetsDir, "icon-background.png"), maskBuf);
  }

  console.log(`Branded native templates for ${productName} (${identifier})`);
  console.log(`  Desktop: ${desktopConfPath}`);
  console.log(`  Mobile:  ${mobileConfPath}`);
}

const isDirectRun =
  process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url);
if (isDirectRun) {
  main().catch((err) => {
    console.error(err instanceof Error ? err.message : err);
    process.exit(1);
  });
}
