"use client";

import * as React from "react";
import {
  AlertTriangle,
  ChevronDown,
  Download,
  ExternalLink,
  MonitorDown,
  Share,
  Smartphone,
  X,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import {
  resolveRecommendedDownload,
  usePwaInstall,
  type ClientEnvironment,
  type PwaPlatformKind,
  type PwaSurface,
} from "@/lib/pwa/use-pwa-install";
import type { TenantAppReleaseEntry } from "@/lib/seo/branding-metadata";
import { cn } from "@/lib/utils/cn";

function surfaceIconUrl(surface: PwaSurface): string {
  const s = surface === "platform" ? "platform" : surface;
  return `/api/favicon?format=png&size=192&purpose=standard&surface=${s}`;
}

function InstallGuideDialog({
  open,
  onOpenChange,
  appName,
  surface,
  platform,
  env,
  hasNativePrompt,
  onTriggerPwa,
  releases,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  appName: string;
  surface: PwaSurface;
  platform: PwaPlatformKind;
  env: ClientEnvironment;
  hasNativePrompt: boolean;
  onTriggerPwa: () => Promise<void>;
  releases?: TenantAppReleaseEntry | null;
}) {
  const [showOtherOs, setShowOtherOs] = React.useState(false);
  const downloads = React.useMemo(
    () => resolveRecommendedDownload(env.os, releases),
    [env.os, releases]
  );
  const iconSrc = surfaceIconUrl(surface);
  const isMobileOs = env.os === "ios" || env.os === "ipados" || env.os === "android";

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-md">
        <DialogHeader>
          <div className="flex items-center gap-3">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src={iconSrc}
              alt={`${appName} icon`}
              width={48}
              height={48}
              className="h-12 w-12 shrink-0 rounded-xl border border-border bg-card object-contain p-0.5 shadow-xs"
            />
            <div className="min-w-0">
              <DialogTitle className="flex items-center gap-2 truncate">
                {isMobileOs ? (
                  <Smartphone className="h-4 w-4 shrink-0 text-primary" />
                ) : (
                  <MonitorDown className="h-4 w-4 shrink-0 text-primary" />
                )}
                <span className="truncate">Install {appName}</span>
              </DialogTitle>
              <div className="mt-1 flex flex-wrap items-center gap-1.5">
                <Badge variant="outline" className="text-[11px] font-medium">
                  Detected: {env.osLabel} · {env.browserLabel}
                </Badge>
                {downloads.version ? (
                  <Badge variant="default" className="text-[11px]">
                    v{downloads.version}
                  </Badge>
                ) : null}
              </div>
            </div>
          </div>
          <DialogDescription className="pt-1">
            Run {appName} as its own standalone application with its separate app logo in your
            Application List, Dock, Taskbar, or Home Screen.
          </DialogDescription>
        </DialogHeader>

        {/* 1. Native OS Installer (when published for this tenant & detected OS) */}
        {downloads.primary ? (
          <div
            data-testid="pwa-native-download-section"
            className="space-y-2.5 rounded-xl border border-primary/25 bg-primary-soft/20 p-3.5"
          >
            <div className="text-xs font-semibold text-foreground">
              Recommended Native App for {downloads.primary.osLabel}
            </div>
            <p className="text-xs text-muted-foreground">
              Installs directly into your OS Application List with its own window and separate
              logo — no browser required.
            </p>
            <div className="flex flex-wrap gap-2 pt-0.5">
              <a
                href={downloads.primary.url}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex h-9 items-center gap-1.5 rounded-md bg-primary px-3.5 text-xs font-semibold text-primary-foreground hover:bg-primary-hover"
              >
                <Download className="h-3.5 w-3.5" />
                {downloads.primary.label}
              </a>
              {downloads.secondary.map((alt) => (
                <a
                  key={alt.key}
                  href={alt.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex h-9 items-center gap-1.5 rounded-md border border-border bg-card px-3 text-xs font-medium text-foreground hover:bg-muted"
                >
                  <ExternalLink className="h-3.5 w-3.5" />
                  {alt.format}
                </a>
              ))}
            </div>
          </div>
        ) : null}

        {/* 2. Instant Standalone Web App (PWA) Section */}
        <div className="space-y-3">
          {downloads.primary ? (
            <div className="text-xs font-semibold text-muted-foreground uppercase tracking-wider">
              Or install instantly as Web App (PWA)
            </div>
          ) : null}

          {!env.isSecureContext ? (
            <div className="flex items-start gap-2 rounded-lg border border-warning/35 bg-warning/10 p-2.5 text-xs text-foreground">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-warning" />
              <span>
                This page is loaded over plain HTTP. Standalone PWA install requires{" "}
                <strong>HTTPS</strong> (or <code>localhost</code>) so your browser can register a
                dedicated app and logo.
              </span>
            </div>
          ) : null}

          {hasNativePrompt ? (
            <Button
              type="button"
              variant={downloads.primary ? "outline" : "default"}
              className="w-full gap-2"
              onClick={() => void onTriggerPwa()}
            >
              <Download className="h-4 w-4" />
              Install {appName} Web App Now
            </Button>
          ) : platform === "ios-safari" ? (
            <ol className="list-decimal space-y-2 pl-5 text-sm text-foreground-secondary">
              <li>
                Tap the <Share className="mx-0.5 inline h-4 w-4 text-primary" />{" "}
                <strong>Share</strong> button in Safari&apos;s toolbar.
              </li>
              <li>
                Scroll down and tap <strong>Add to Home Screen</strong>.
              </li>
              <li>
                Tap <strong>Add</strong> in the top-right corner to install {appName} with its
                own Home Screen logo.
              </li>
            </ol>
          ) : platform === "ios-other" ? (
            <div className="space-y-2 text-sm text-foreground-secondary">
              <p>
                iOS only creates standalone Home Screen apps from <strong>Safari</strong>.
              </p>
              <ol className="list-decimal space-y-1.5 pl-5">
                <li>Open this link in <strong>Safari</strong>.</li>
                <li>
                  Tap <Share className="mx-0.5 inline h-4 w-4 text-primary" />{" "}
                  <strong>Share</strong> &rarr; <strong>Add to Home Screen</strong>.
                </li>
              </ol>
            </div>
          ) : platform === "macos-safari" ? (
            <ol className="list-decimal space-y-2 pl-5 text-sm text-foreground-secondary">
              <li>
                In Safari&apos;s top menu bar, click <strong>File</strong> &rarr;{" "}
                <strong>Add to Dock...</strong>
              </li>
              <li>
                Confirm the name and click <strong>Add</strong> to pin {appName} to your macOS
                Dock as a standalone app.
              </li>
            </ol>
          ) : platform === "firefox" ? (
            <p className="text-sm text-foreground-secondary">
              Desktop Firefox doesn&apos;t natively install standalone web apps. Open this page in{" "}
              <strong>Google Chrome</strong>, <strong>Microsoft Edge</strong>, or{" "}
              <strong>Safari 17+</strong> (macOS), or use a native OS download above when
              available.
            </p>
          ) : (
            <ol className="list-decimal space-y-2 pl-5 text-sm text-foreground-secondary">
              <li>
                Click the <strong>Install app</strong> icon on the right side of your browser
                address bar, or open the browser menu (<strong>&vellip;</strong>).
              </li>
              <li>
                Select <strong>Install {appName}</strong> (do not use &ldquo;Create shortcut&rdquo;
                unless <em>Open as window</em> is checked).
              </li>
              <li>
                Confirm to launch {appName} in its own standalone window with its separate logo.
              </li>
            </ol>
          )}

          {env.os === "linux" ? (
            <div
              data-testid="pwa-linux-tip"
              className="rounded-lg border border-border bg-muted/40 p-2.5 text-[11px] leading-relaxed text-muted-foreground"
            >
              <strong className="text-foreground">Ubuntu / Linux tip:</strong> Snap or Flatpak
              builds of Chrome/Chromium/Brave can block desktop <code>.desktop</code> app-list
              registration and custom dock icons. For a guaranteed entry in your Ubuntu Application
              Grid, use the native <strong>.deb</strong> installer above (when published) or
              official <code>.deb</code> Google Chrome / Microsoft Edge.
            </div>
          ) : null}
        </div>

        {/* 3. Other Operating Systems Switcher */}
        {downloads.others.length > 0 ? (
          <div className="border-t border-border pt-2.5">
            <button
              type="button"
              onClick={() => setShowOtherOs((prev) => !prev)}
              className="flex w-full items-center justify-between text-xs font-medium text-muted-foreground hover:text-foreground cursor-pointer"
            >
              <span>Other operating systems ({downloads.others.length})</span>
              <ChevronDown
                className={cn("h-3.5 w-3.5 transition-transform", showOtherOs && "rotate-180")}
              />
            </button>
            {showOtherOs ? (
              <div className="mt-2 grid gap-1.5">
                {downloads.others.map((item) => (
                  <a
                    key={item.key}
                    href={item.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="flex items-center justify-between rounded-md border border-border bg-card px-2.5 py-1.5 text-xs hover:bg-muted"
                  >
                    <span className="font-medium text-foreground">{item.osLabel}</span>
                    <span className="inline-flex items-center gap-1 text-primary">
                      {item.format} <ExternalLink className="h-3 w-3" />
                    </span>
                  </a>
                ))}
              </div>
            ) : null}
          </div>
        ) : null}
      </DialogContent>
    </Dialog>
  );
}

export function PwaInstallButton({
  surface,
  appName = "SuperMart",
  enabled = true,
  releases,
  variant = "header",
  className,
}: {
  surface: PwaSurface;
  appName?: string;
  enabled?: boolean;
  releases?: TenantAppReleaseEntry | null;
  variant?: "header" | "sidebar" | "inline";
  className?: string;
}) {
  const { isStandalone, hasNativePrompt, platform, env, triggerNativeInstall } = usePwaInstall();
  const [guideOpen, setGuideOpen] = React.useState(false);

  const downloads = React.useMemo(
    () => resolveRecommendedDownload(env.os, releases),
    [env.os, releases]
  );

  if (!enabled || isStandalone) return null;

  const label = downloads.primary ? `Get ${env.os === "unknown" ? "App" : env.osLabel.split(" ")[0]} App` : "Install App";

  const handleClick = async () => {
    // If a native OS download exists for this OS, open the OS-aware modal so the user can choose
    // native download OR instant PWA install. Otherwise trigger the 1-click Chromium prompt directly.
    if (!downloads.primary && hasNativePrompt) {
      const outcome = await triggerNativeInstall();
      if (outcome !== "unavailable") return;
    }
    setGuideOpen(true);
  };

  return (
    <>
      <Button
        type="button"
        variant={variant === "inline" ? "default" : "outline"}
        size="sm"
        onClick={() => void handleClick()}
        title={`Install ${appName} as a standalone app`}
        data-testid={`pwa-install-btn-${surface}`}
        className={cn(
          "gap-1.5",
          variant === "sidebar" && "w-full justify-start",
          className
        )}
      >
        <Download className="h-3.5 w-3.5 shrink-0" />
        <span className={variant === "header" ? "hidden sm:inline" : undefined}>{label}</span>
      </Button>

      <InstallGuideDialog
        open={guideOpen}
        onOpenChange={setGuideOpen}
        appName={appName}
        surface={surface}
        platform={platform}
        env={env}
        hasNativePrompt={hasNativePrompt}
        onTriggerPwa={async () => {
          const outcome = await triggerNativeInstall();
          if (outcome === "accepted") setGuideOpen(false);
        }}
        releases={releases}
      />
    </>
  );
}

export function PwaInstallBanner({
  surface,
  appName = "SuperMart",
  enabled = true,
  releases,
  className,
}: {
  surface: PwaSurface;
  appName?: string;
  enabled?: boolean;
  releases?: TenantAppReleaseEntry | null;
  className?: string;
}) {
  const {
    isStandalone,
    hasNativePrompt,
    platform,
    env,
    triggerNativeInstall,
    isBannerDismissed,
    dismissBanner,
  } = usePwaInstall();
  const [guideOpen, setGuideOpen] = React.useState(false);

  const downloads = React.useMemo(
    () => resolveRecommendedDownload(env.os, releases),
    [env.os, releases]
  );

  // Show banner automatically when a native download matches the detected OS OR direct PWA install is supported
  const bannerEligible =
    Boolean(downloads.primary) ||
    hasNativePrompt ||
    platform === "ios-safari" ||
    platform === "macos-safari";

  if (!enabled || isStandalone || !bannerEligible || isBannerDismissed(surface)) {
    return null;
  }

  const description = downloads.primary
    ? `Get the ${appName} standalone app for ${downloads.primary.osLabel}`
    : surface === "workspace"
    ? `Install ${appName} as a standalone desktop or tablet POS app`
    : surface === "platform"
    ? `Install ${appName} for dedicated desktop access`
    : `Install ${appName} for faster browsing and offline cart support`;

  const handleInstall = async () => {
    if (!downloads.primary && hasNativePrompt) {
      const outcome = await triggerNativeInstall();
      if (outcome !== "unavailable") return;
    }
    setGuideOpen(true);
  };

  return (
    <>
      <div
        role="region"
        aria-label={`Install ${appName}`}
        data-testid={`pwa-install-banner-${surface}`}
        className={cn(
          "flex items-center justify-between gap-3 rounded-lg border border-border bg-card px-3.5 py-2.5 text-xs shadow-xs",
          className
        )}
      >
        <div className="flex min-w-0 items-center gap-2">
          <Download className="h-4 w-4 shrink-0 text-primary" />
          <span className="truncate font-medium text-foreground">{description}</span>
        </div>
        <div className="flex shrink-0 items-center gap-1.5">
          <Button
            type="button"
            size="sm"
            variant={downloads.primary || hasNativePrompt ? "default" : "outline"}
            onClick={() => void handleInstall()}
          >
            {downloads.primary ? `Download (${downloads.primary.format})` : hasNativePrompt ? "Install" : "How to install"}
          </Button>
          <button
            type="button"
            aria-label="Dismiss install prompt"
            onClick={() => dismissBanner(surface)}
            className="p-1 text-muted-foreground hover:text-foreground cursor-pointer"
          >
            <X className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>

      <InstallGuideDialog
        open={guideOpen}
        onOpenChange={setGuideOpen}
        appName={appName}
        surface={surface}
        platform={platform}
        env={env}
        hasNativePrompt={hasNativePrompt}
        onTriggerPwa={async () => {
          const outcome = await triggerNativeInstall();
          if (outcome === "accepted") setGuideOpen(false);
        }}
        releases={releases}
      />
    </>
  );
}

/** Backward-compatible alias */
export function PwaInstallPrompt({
  appName = "SuperMart",
  surface = "storefront",
  enabled = true,
  releases,
}: {
  appName?: string;
  surface?: PwaSurface;
  enabled?: boolean;
  releases?: TenantAppReleaseEntry | null;
}) {
  return (
    <PwaInstallBanner
      surface={surface}
      appName={appName}
      enabled={enabled}
      releases={releases}
    />
  );
}
