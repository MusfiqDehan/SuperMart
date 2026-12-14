"use client";

import * as React from "react";
import { Download, MonitorDown, Share, Smartphone, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import {
  usePwaInstall,
  type PwaPlatformKind,
  type PwaSurface,
} from "@/lib/pwa/use-pwa-install";
import { cn } from "@/lib/utils/cn";

function InstallGuideDialog({
  open,
  onOpenChange,
  appName,
  platform,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  appName: string;
  platform: PwaPlatformKind;
}) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-md">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            {platform === "ios-safari" || platform === "ios-other" ? (
              <Smartphone className="h-5 w-5 text-primary" />
            ) : (
              <MonitorDown className="h-5 w-5 text-primary" />
            )}
            Install {appName}
          </DialogTitle>
          <DialogDescription>
            Run {appName} in its own standalone window with quick launch from your Home Screen,
            Dock, or Taskbar.
          </DialogDescription>
        </DialogHeader>

        {platform === "ios-safari" ? (
          <ol className="list-decimal space-y-2.5 pl-5 text-sm text-foreground-secondary">
            <li>
              Tap the <Share className="mx-0.5 inline h-4 w-4 text-primary" />{" "}
              <strong>Share</strong> button in Safari&apos;s toolbar.
            </li>
            <li>
              Scroll down and tap <strong>Add to Home Screen</strong>.
            </li>
            <li>
              Tap <strong>Add</strong> in the top-right corner to finish installing {appName}.
            </li>
          </ol>
        ) : platform === "ios-other" ? (
          <div className="space-y-2.5 text-sm text-foreground-secondary">
            <p>
              iOS only supports installing Home Screen web apps from <strong>Safari</strong>.
            </p>
            <ol className="list-decimal space-y-2 pl-5">
              <li>Open this page in <strong>Safari</strong>.</li>
              <li>
                Tap <Share className="mx-0.5 inline h-4 w-4 text-primary" /> <strong>Share</strong>{" "}
                &rarr; <strong>Add to Home Screen</strong>.
              </li>
            </ol>
          </div>
        ) : platform === "macos-safari" ? (
          <ol className="list-decimal space-y-2.5 pl-5 text-sm text-foreground-secondary">
            <li>
              In Safari&apos;s top menu bar, click <strong>File</strong> &rarr;{" "}
              <strong>Add to Dock...</strong>
            </li>
            <li>
              Confirm the app name and click <strong>Add</strong> to pin {appName} to your macOS
              Dock.
            </li>
          </ol>
        ) : platform === "firefox" ? (
          <div className="space-y-2.5 text-sm text-foreground-secondary">
            <p>
              Desktop Firefox doesn&apos;t natively install standalone web apps. For a native
              desktop/mobile app experience on Windows, macOS, Linux, or Android, open this link in{" "}
              <strong>Google Chrome</strong>, <strong>Microsoft Edge</strong>, or{" "}
              <strong>Safari 17+</strong> (macOS) and click <strong>Install</strong>.
            </p>
          </div>
        ) : (
          <ol className="list-decimal space-y-2.5 pl-5 text-sm text-foreground-secondary">
            <li>
              Look for the <strong>Install app</strong> icon in your browser&apos;s address bar
              (right side), or open the browser menu (<strong>&vellip;</strong>).
            </li>
            <li>
              Choose <strong>Install {appName}</strong> (or{" "}
              <strong>Apps &rarr; Install this site as an app</strong>).
            </li>
            <li>
              Confirm to launch {appName} as a standalone app on your desktop or device.
            </li>
          </ol>
        )}
      </DialogContent>
    </Dialog>
  );
}

export function PwaInstallButton({
  surface,
  appName = "SuperMart",
  enabled = true,
  variant = "header",
  className,
}: {
  surface: PwaSurface;
  appName?: string;
  enabled?: boolean;
  variant?: "header" | "sidebar" | "inline";
  className?: string;
}) {
  const { isStandalone, hasNativePrompt, platform, triggerNativeInstall } = usePwaInstall();
  const [guideOpen, setGuideOpen] = React.useState(false);

  if (!enabled || isStandalone) return null;

  const label =
    surface === "workspace"
      ? "Install App"
      : surface === "platform"
      ? "Install App"
      : "Install App";

  const handleClick = async () => {
    if (hasNativePrompt) {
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
        platform={platform}
      />
    </>
  );
}

export function PwaInstallBanner({
  surface,
  appName = "SuperMart",
  enabled = true,
  className,
}: {
  surface: PwaSurface;
  appName?: string;
  enabled?: boolean;
  className?: string;
}) {
  const {
    isStandalone,
    hasNativePrompt,
    platform,
    triggerNativeInstall,
    isBannerDismissed,
    dismissBanner,
  } = usePwaInstall();
  const [guideOpen, setGuideOpen] = React.useState(false);

  // Only show the banner automatically on platforms where installation is supported directly
  const bannerEligible =
    hasNativePrompt ||
    platform === "ios-safari" ||
    platform === "macos-safari";

  if (!enabled || isStandalone || !bannerEligible || isBannerDismissed(surface)) {
    return null;
  }

  const description =
    surface === "workspace"
      ? `Install ${appName} as a standalone desktop or tablet POS app`
      : surface === "platform"
      ? `Install ${appName} for dedicated desktop access`
      : `Install ${appName} for faster browsing and offline cart support`;

  const handleInstall = async () => {
    if (hasNativePrompt) {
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
            variant={hasNativePrompt ? "default" : "outline"}
            onClick={() => void handleInstall()}
          >
            {hasNativePrompt ? "Install" : "How to install"}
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
        platform={platform}
      />
    </>
  );
}

/** Backward-compatible alias */
export function PwaInstallPrompt({
  appName = "SuperMart",
  surface = "storefront",
  enabled = true,
}: {
  appName?: string;
  surface?: PwaSurface;
  enabled?: boolean;
}) {
  return <PwaInstallBanner surface={surface} appName={appName} enabled={enabled} />;
}
