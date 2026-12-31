"use client";

import * as React from "react";
import type { TenantAppReleaseEntry } from "@/lib/seo/branding-metadata";

export type PwaSurface = "storefront" | "workspace" | "platform";

export type PwaPlatformKind =
  | "chromium-prompt"
  | "ios-safari"
  | "ios-other"
  | "macos-safari"
  | "chromium-manual"
  | "firefox"
  | "other";

export type DetectedOs =
  | "windows"
  | "macos"
  | "linux"
  | "android"
  | "ios"
  | "ipados"
  | "chromeos"
  | "unknown";

export type DetectedBrowser =
  | "chrome"
  | "edge"
  | "brave"
  | "safari"
  | "firefox"
  | "samsung"
  | "opera"
  | "other";

export interface ClientEnvironment {
  os: DetectedOs;
  osLabel: string;
  browser: DetectedBrowser;
  browserLabel: string;
  isSecureContext: boolean;
}

export interface NativeDownloadOption {
  key: keyof Omit<TenantAppReleaseEntry, "version">;
  os: DetectedOs;
  osLabel: string;
  label: string;
  format: string;
  url: string;
}

export interface ResolvedDownloads {
  version?: string;
  primary: NativeDownloadOption | null;
  secondary: NativeDownloadOption[];
  others: NativeDownloadOption[];
  all: NativeDownloadOption[];
}

export interface BeforeInstallPromptEvent extends Event {
  prompt: () => Promise<void>;
  userChoice: Promise<{ outcome: "accepted" | "dismissed" }>;
}

const DISMISS_TTL_MS = 14 * 24 * 60 * 60 * 1000;

function dismissStorageKey(surface: PwaSurface): string {
  return `supermart:pwa-banner-dismissed:${surface}`;
}

export function detectClientEnvironment(
  uaRaw: string,
  maxTouchPoints = 0,
  isSecureContext = true,
  isBrave = false
): ClientEnvironment {
  const ua = uaRaw.toLowerCase();

  // 1. Detect OS
  let os: DetectedOs = "unknown";
  let osLabel = "Your Device";
  if (/iphone|ipod/.test(ua)) {
    os = "ios";
    osLabel = "iOS (iPhone)";
  } else if (/ipad/.test(ua) || (ua.includes("macintosh") && maxTouchPoints > 1)) {
    os = "ipados";
    osLabel = "iPadOS";
  } else if (ua.includes("android")) {
    os = "android";
    osLabel = "Android";
  } else if (ua.includes("cros")) {
    os = "chromeos";
    osLabel = "ChromeOS";
  } else if (ua.includes("windows")) {
    os = "windows";
    osLabel = "Windows";
  } else if (ua.includes("macintosh") || ua.includes("mac os x")) {
    os = "macos";
    osLabel = "macOS";
  } else if (ua.includes("linux") || ua.includes("x11")) {
    os = "linux";
    osLabel = ua.includes("ubuntu") ? "Linux (Ubuntu)" : "Linux";
  }

  // 2. Detect Browser
  let browser: DetectedBrowser = "other";
  let browserLabel = "Browser";
  if (isBrave || ua.includes("brave")) {
    browser = "brave";
    browserLabel = "Brave";
  } else if (/edg\/|edga\/|edgios/.test(ua)) {
    browser = "edge";
    browserLabel = "Microsoft Edge";
  } else if (/samsungbrowser/.test(ua)) {
    browser = "samsung";
    browserLabel = "Samsung Internet";
  } else if (/opr\/|opera|opios/.test(ua)) {
    browser = "opera";
    browserLabel = "Opera";
  } else if (/firefox|fxios/.test(ua) && !ua.includes("seamonkey")) {
    browser = "firefox";
    browserLabel = "Firefox";
  } else if (/chrome|chromium|crios/.test(ua)) {
    browser = "chrome";
    browserLabel = "Google Chrome";
  } else if (ua.includes("safari")) {
    browser = "safari";
    browserLabel = "Safari";
  }

  return { os, osLabel, browser, browserLabel, isSecureContext };
}

export function detectPwaPlatform(
  uaRaw: string,
  hasDeferredPrompt: boolean,
  maxTouchPoints = 0
): PwaPlatformKind {
  if (hasDeferredPrompt) return "chromium-prompt";

  const ua = uaRaw.toLowerCase();
  const isIpadOsDesktopUa = ua.includes("macintosh") && maxTouchPoints > 1;
  const isIos = /iphone|ipad|ipod/.test(ua) || isIpadOsDesktopUa;

  if (isIos) {
    const isNonSafariIos = /crios|fxios|edgios|opios|duckduckgo/.test(ua);
    return isNonSafariIos ? "ios-other" : "ios-safari";
  }

  const isFirefox = ua.includes("firefox") && !ua.includes("seamonkey");
  if (isFirefox) return "firefox";

  const isChromium = /chrome|chromium|edg\/|opr\/|brave/.test(ua);
  if (isChromium) return "chromium-manual";

  const isMacSafari = ua.includes("macintosh") && ua.includes("safari") && !isChromium;
  if (isMacSafari) return "macos-safari";

  return "other";
}

export function resolveRecommendedDownload(
  os: DetectedOs,
  releases?: TenantAppReleaseEntry | null
): ResolvedDownloads {
  if (!releases) {
    return { primary: null, secondary: [], others: [], all: [] };
  }

  const all: NativeDownloadOption[] = [];
  if (releases.linux_deb) {
    all.push({
      key: "linux_deb",
      os: "linux",
      osLabel: "Linux (Ubuntu / Debian)",
      label: "Download for Ubuntu / Debian (.deb)",
      format: ".deb",
      url: releases.linux_deb,
    });
  }
  if (releases.linux_appimage) {
    all.push({
      key: "linux_appimage",
      os: "linux",
      osLabel: "Linux (Universal)",
      label: "Download Linux AppImage",
      format: ".AppImage",
      url: releases.linux_appimage,
    });
  }
  if (releases.windows) {
    all.push({
      key: "windows",
      os: "windows",
      osLabel: "Windows",
      label: "Download for Windows",
      format: ".msi / .exe",
      url: releases.windows,
    });
  }
  if (releases.macos) {
    all.push({
      key: "macos",
      os: "macos",
      osLabel: "macOS",
      label: "Download for macOS",
      format: ".dmg",
      url: releases.macos,
    });
  }
  if (releases.android_apk) {
    all.push({
      key: "android_apk",
      os: "android",
      osLabel: "Android",
      label: "Download Android App",
      format: ".apk",
      url: releases.android_apk,
    });
  }
  if (releases.ios_url) {
    all.push({
      key: "ios_url",
      os: "ios",
      osLabel: "iOS / iPadOS",
      label: "Get on iPhone / iPad",
      format: "iOS",
      url: releases.ios_url,
    });
  }

  const normalizedOs: DetectedOs = os === "ipados" ? "ios" : os;
  const matching = all.filter((item) => item.os === normalizedOs);
  const others = all.filter((item) => item.os !== normalizedOs);

  return {
    version: releases.version,
    primary: matching[0] ?? null,
    secondary: matching.slice(1),
    others,
    all,
  };
}

export function readBannerDismissed(surface: PwaSurface, now = Date.now()): boolean {
  if (typeof window === "undefined") return false;
  try {
    const raw = window.localStorage.getItem(dismissStorageKey(surface));
    if (!raw) return false;
    const ts = Number(raw);
    if (!Number.isFinite(ts)) return false;
    return now - ts < DISMISS_TTL_MS;
  } catch {
    return false;
  }
}

export function persistBannerDismissed(surface: PwaSurface, now = Date.now()): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.setItem(dismissStorageKey(surface), String(now));
  } catch {
    // ignore storage quota / private mode errors
  }
}

interface PwaInstallContextValue {
  isStandalone: boolean;
  hasNativePrompt: boolean;
  platform: PwaPlatformKind;
  env: ClientEnvironment;
  triggerNativeInstall: () => Promise<"accepted" | "dismissed" | "unavailable">;
  isBannerDismissed: (surface: PwaSurface) => boolean;
  dismissBanner: (surface: PwaSurface) => void;
}

const DEFAULT_ENV: ClientEnvironment = {
  os: "unknown",
  osLabel: "Your Device",
  browser: "other",
  browserLabel: "Browser",
  isSecureContext: true,
};

const PwaInstallContext = React.createContext<PwaInstallContextValue>({
  isStandalone: false,
  hasNativePrompt: false,
  platform: "other",
  env: DEFAULT_ENV,
  triggerNativeInstall: async () => "unavailable",
  isBannerDismissed: () => false,
  dismissBanner: () => undefined,
});

export function PwaInstallProvider({ children }: { children: React.ReactNode }) {
  const [deferred, setDeferred] = React.useState<BeforeInstallPromptEvent | null>(null);
  const [isStandalone, setIsStandalone] = React.useState(false);
  const [ua, setUa] = React.useState("");
  const [touchPoints, setTouchPoints] = React.useState(0);
  const [isBrave, setIsBrave] = React.useState(false);
  const [secureContext, setSecureContext] = React.useState(true);
  const [dismissedMap, setDismissedMap] = React.useState<Record<PwaSurface, boolean>>({
    storefront: false,
    workspace: false,
    platform: false,
  });

  React.useEffect(() => {
    const checkStandalone = () =>
      window.matchMedia("(display-mode: standalone)").matches ||
      window.matchMedia("(display-mode: window-controls-overlay)").matches ||
      (window.navigator as Navigator & { standalone?: boolean }).standalone === true;

    setIsStandalone(checkStandalone());
    setUa(window.navigator.userAgent || "");
    setTouchPoints(window.navigator.maxTouchPoints || 0);
    setSecureContext(Boolean(window.isSecureContext));
    setDismissedMap({
      storefront: readBannerDismissed("storefront"),
      workspace: readBannerDismissed("workspace"),
      platform: readBannerDismissed("platform"),
    });

    const navBrave = (
      window.navigator as Navigator & { brave?: { isBrave?: () => Promise<boolean> } }
    ).brave;
    if (navBrave?.isBrave) {
      navBrave
        .isBrave()
        .then((res) => setIsBrave(Boolean(res)))
        .catch(() => undefined);
    }

    const onBeforeInstall = (e: Event) => {
      e.preventDefault();
      setDeferred(e as BeforeInstallPromptEvent);
    };

    const onInstalled = () => {
      setIsStandalone(true);
      setDeferred(null);
    };

    window.addEventListener("beforeinstallprompt", onBeforeInstall);
    window.addEventListener("appinstalled", onInstalled);

    const mql = window.matchMedia("(display-mode: standalone)");
    const onDisplayChange = (ev: MediaQueryListEvent) => {
      if (ev.matches) setIsStandalone(true);
    };
    mql.addEventListener?.("change", onDisplayChange);

    return () => {
      window.removeEventListener("beforeinstallprompt", onBeforeInstall);
      window.removeEventListener("appinstalled", onInstalled);
      mql.removeEventListener?.("change", onDisplayChange);
    };
  }, []);

  const triggerNativeInstall = React.useCallback(async () => {
    if (!deferred) return "unavailable" as const;
    try {
      await deferred.prompt();
      const choice = await deferred.userChoice;
      if (choice.outcome === "accepted") {
        setDeferred(null);
      }
      return choice.outcome;
    } catch {
      return "unavailable" as const;
    }
  }, [deferred]);

  const dismissBanner = React.useCallback((surface: PwaSurface) => {
    persistBannerDismissed(surface);
    setDismissedMap((prev) => ({ ...prev, [surface]: true }));
  }, []);

  const isBannerDismissed = React.useCallback(
    (surface: PwaSurface) => Boolean(dismissedMap[surface]),
    [dismissedMap]
  );

  const platform = React.useMemo(
    () => detectPwaPlatform(ua, Boolean(deferred), touchPoints),
    [deferred, touchPoints, ua]
  );

  const env = React.useMemo(
    () => detectClientEnvironment(ua, touchPoints, secureContext, isBrave),
    [isBrave, secureContext, touchPoints, ua]
  );

  const value = React.useMemo<PwaInstallContextValue>(
    () => ({
      isStandalone,
      hasNativePrompt: Boolean(deferred),
      platform,
      env,
      triggerNativeInstall,
      isBannerDismissed,
      dismissBanner,
    }),
    [dismissBanner, deferred, env, isBannerDismissed, isStandalone, platform, triggerNativeInstall]
  );

  return <PwaInstallContext.Provider value={value}>{children}</PwaInstallContext.Provider>;
}

export function usePwaInstall() {
  return React.useContext(PwaInstallContext);
}
