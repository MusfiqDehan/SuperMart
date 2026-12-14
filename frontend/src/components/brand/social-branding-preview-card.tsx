"use client";

import { useState } from "react";
import { Globe, Image as ImageIcon, Lock, RotateCcw, Sparkles, Upload } from "lucide-react";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { mediaUrl } from "@/lib/utils/format";

interface SocialBrandingPreviewCardProps {
  scope: "platform" | "tenant";
  title: string;
  ogTitle?: string;
  subtitle: string;
  domain: string;
  primaryColor: string;
  activeTheme?: string;
  customFaviconUrl?: string | null;
  customSocialCoverUrl?: string | null;
  locked?: boolean;
  lockedMessage?: string;
  onUploadFavicon: (file: File) => Promise<void>;
  onRemoveFavicon: () => Promise<void>;
  onUploadSocialCover: (file: File) => Promise<void>;
  onRemoveSocialCover: () => Promise<void>;
}

export function SocialBrandingPreviewCard({
  scope,
  title,
  ogTitle,
  subtitle,
  domain,
  primaryColor,
  activeTheme,
  customFaviconUrl,
  customSocialCoverUrl,
  locked = false,
  lockedMessage,
  onUploadFavicon,
  onRemoveFavicon,
  onUploadSocialCover,
  onRemoveSocialCover,
}: SocialBrandingPreviewCardProps) {
  const [busy, setBusy] = useState<"fav" | "cover" | null>(null);
  const [cacheTick, setCacheTick] = useState(0);

  const safeColor = /^#[0-9A-Fa-f]{6}$/.test(primaryColor) ? primaryColor : "#7C3AED";
  const favPreviewSrc = customFaviconUrl
    ? mediaUrl(customFaviconUrl)
    : `/api/favicon?scope=${scope}&format=svg&color=${encodeURIComponent(safeColor)}&t=${cacheTick}`;

  const dynamicOgParams = new URLSearchParams({
    scope,
    color: safeColor,
    title: ogTitle || title || (scope === "platform" ? "SuperMart" : "Your Store"),
    subtitle: subtitle || "",
    dynamic: "1",
    t: String(cacheTick),
  });
  if (activeTheme) dynamicOgParams.set("theme", activeTheme);

  const ogPreviewSrc = customSocialCoverUrl
    ? mediaUrl(customSocialCoverUrl)
    : `/api/og?${dynamicOgParams.toString()}`;

  async function handleFile(kind: "fav" | "cover", e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    setBusy(kind);
    try {
      if (kind === "fav") await onUploadFavicon(file);
      else await onUploadSocialCover(file);
      setCacheTick((n) => n + 1);
    } finally {
      setBusy(null);
    }
  }

  async function handleRemove(kind: "fav" | "cover") {
    setBusy(kind);
    try {
      if (kind === "fav") await onRemoveFavicon();
      else await onRemoveSocialCover();
      setCacheTick((n) => n + 1);
    } finally {
      setBusy(null);
    }
  }

  return (
    <Card className="xl:col-span-12">
      <CardHeader>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <CardTitle className="flex items-center gap-2">
              <ImageIcon className="h-4 w-4 text-primary" />
              Dynamic Favicon &amp; Social Media Cover (OpenGraph / X)
            </CardTitle>
            <CardDescription className="mt-1">
              Automatically generated with Nano Banana backdrop art and your live primary color, or
              upload custom overrides below.
            </CardDescription>
          </div>
          <Badge variant="default" className="gap-1">
            <Sparkles className="h-3 w-3" />
            {customSocialCoverUrl ? "Custom Cover Active" : "Dynamic Nano Banana Cover"}
          </Badge>
        </div>
      </CardHeader>

      <CardContent className="grid gap-6 lg:grid-cols-12">
        {/* Left: Live Browser Tab & Favicon Control */}
        <div className="space-y-4 lg:col-span-5">
          <div className="space-y-2">
            <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
              Browser Tab &amp; PWA Icon Preview
            </p>
            <div className="rounded-xl border border-border bg-surface-subtle p-3">
              {/* Mock Chrome Tab */}
              <div className="flex items-center gap-2 rounded-lg border border-border bg-card px-3 py-2 shadow-xs">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img
                  src={favPreviewSrc}
                  alt="Favicon preview"
                  className="h-5 w-5 shrink-0 rounded-xs object-contain"
                />
                <span className="truncate text-xs font-medium text-foreground">
                  {title || "SuperMart"}
                </span>
                <span className="ml-auto text-[10px] text-muted-foreground">×</span>
              </div>
              <div className="mt-2 flex items-center gap-1.5 px-1 text-[11px] text-muted-foreground">
                <Globe className="h-3 w-3 shrink-0" />
                <span className="truncate font-mono">{domain}</span>
              </div>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <label
              className={`inline-flex h-9 items-center gap-1.5 rounded-lg border border-dashed border-border px-3 text-xs font-medium transition-colors ${
                locked
                  ? "cursor-not-allowed opacity-50"
                  : "cursor-pointer hover:border-primary/50 hover:bg-primary-soft/40"
              }`}
            >
              {locked ? <Lock className="h-3.5 w-3.5" /> : <Upload className="h-3.5 w-3.5" />}
              {busy === "fav"
                ? "Uploading..."
                : customFaviconUrl
                ? "Replace Favicon"
                : "Upload Custom Favicon"}
              <input
                type="file"
                accept="image/png,image/jpeg,image/webp,image/svg+xml,image/x-icon"
                disabled={locked || busy !== null}
                className="hidden"
                onChange={(e) => handleFile("fav", e)}
              />
            </label>

            {customFaviconUrl && !locked ? (
              <Button
                type="button"
                variant="outline"
                size="sm"
                disabled={busy !== null}
                onClick={() => handleRemove("fav")}
                className="gap-1.5"
              >
                <RotateCcw className="h-3.5 w-3.5" />
                Use Dynamic Mark
              </Button>
            ) : null}
          </div>

          {locked && lockedMessage ? (
            <p className="text-xs text-muted-foreground">{lockedMessage}</p>
          ) : (
            <p className="text-xs text-muted-foreground">
              Priority: custom favicon → uploaded store logo → live primary-colored SuperMart mark.
              Updates browser tabs, Apple Touch icons, and installable PWA icons automatically.
            </p>
          )}
        </div>

        {/* Right: Live 1200x630 Social Share Card Preview */}
        <div className="space-y-4 lg:col-span-7">
          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                Social Link Share Preview (1200×630 OpenGraph / X Card)
              </p>
              <span className="font-mono text-[11px] text-muted-foreground">1200 × 630 px</span>
            </div>
            <div className="overflow-hidden rounded-xl border border-border bg-card shadow-xs">
              <div className="relative aspect-[1200/630] w-full bg-[#0e0b1d]">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img
                  src={ogPreviewSrc}
                  alt="Social media cover preview"
                  className="h-full w-full object-cover"
                />
              </div>
              <div className="border-t border-border bg-surface-subtle/60 px-4 py-2.5">
                <p className="font-mono text-[11px] uppercase tracking-wider text-muted-foreground">
                  {domain}
                </p>
                <p className="truncate text-sm font-semibold text-foreground">{title}</p>
                <p className="truncate text-xs text-muted-foreground">{subtitle}</p>
              </div>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <label
              className={`inline-flex h-9 items-center gap-1.5 rounded-lg border border-dashed border-border px-3 text-xs font-medium transition-colors ${
                locked
                  ? "cursor-not-allowed opacity-50"
                  : "cursor-pointer hover:border-primary/50 hover:bg-primary-soft/40"
              }`}
            >
              {locked ? <Lock className="h-3.5 w-3.5" /> : <Upload className="h-3.5 w-3.5" />}
              {busy === "cover"
                ? "Uploading..."
                : customSocialCoverUrl
                ? "Replace Social Cover (1200×630)"
                : "Upload Custom Social Cover"}
              <input
                type="file"
                accept="image/png,image/jpeg,image/webp"
                disabled={locked || busy !== null}
                className="hidden"
                onChange={(e) => handleFile("cover", e)}
              />
            </label>

            {customSocialCoverUrl && !locked ? (
              <Button
                type="button"
                variant="outline"
                size="sm"
                disabled={busy !== null}
                onClick={() => handleRemove("cover")}
                className="gap-1.5"
              >
                <RotateCcw className="h-3.5 w-3.5" />
                Reset to Dynamic Cover
              </Button>
            ) : null}
          </div>
        </div>
      </CardContent>
    </Card>
  );
}
