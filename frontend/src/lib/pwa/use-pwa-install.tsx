"use client";

import * as React from "react";

export type PwaSurface = "storefront" | "workspace" | "platform";

export type PwaPlatformKind =
  | "chromium-prompt"
  | "ios-safari"
  | "ios-other"
  | "macos-safari"
  | "chromium-manual"
  | "firefox"
  | "other";

export interface BeforeInstallPromptEvent extends Event {
  prompt: () => Promise<void>;
  userChoice: Promise<{ outcome: "accepted" | "dismissed" }>;
}

const DISMISS_TTL_MS = 14 * 24 * 60 * 60 * 1000;

function dismissStorageKey(surface: PwaSurface): string {
  return `supermart:pwa-banner-dismissed:${surface}`;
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
  triggerNativeInstall: () => Promise<"accepted" | "dismissed" | "unavailable">;
  isBannerDismissed: (surface: PwaSurface) => boolean;
  dismissBanner: (surface: PwaSurface) => void;
}

const PwaInstallContext = React.createContext<PwaInstallContextValue>({
  isStandalone: false,
  hasNativePrompt: false,
  platform: "other",
  triggerNativeInstall: async () => "unavailable",
  isBannerDismissed: () => false,
  dismissBanner: () => undefined,
});

export function PwaInstallProvider({ children }: { children: React.ReactNode }) {
  const [deferred, setDeferred] = React.useState<BeforeInstallPromptEvent | null>(null);
  const [isStandalone, setIsStandalone] = React.useState(false);
  const [ua, setUa] = React.useState("");
  const [touchPoints, setTouchPoints] = React.useState(0);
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
    setDismissedMap({
      storefront: readBannerDismissed("storefront"),
      workspace: readBannerDismissed("workspace"),
      platform: readBannerDismissed("platform"),
    });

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

  const value = React.useMemo<PwaInstallContextValue>(
    () => ({
      isStandalone,
      hasNativePrompt: Boolean(deferred),
      platform,
      triggerNativeInstall,
      isBannerDismissed,
      dismissBanner,
    }),
    [dismissBanner, deferred, isBannerDismissed, isStandalone, platform, triggerNativeInstall]
  );

  return <PwaInstallContext.Provider value={value}>{children}</PwaInstallContext.Provider>;
}

export function usePwaInstall() {
  return React.useContext(PwaInstallContext);
}
