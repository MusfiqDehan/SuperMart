"use client";

import { useEffect, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Copy, Laptop, Lock, Save, Smartphone, Terminal } from "lucide-react";
import { tenantsApi } from "@/lib/api/modules/tenants.api";
import { queryKeys } from "@/lib/api/query-keys";
import { ApiError } from "@/lib/api/errors";
import type {
  TenantAppReleaseEntry,
  TenantAppReleases,
} from "@/lib/seo/branding-metadata";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Badge } from "@/components/ui/badge";

const EMPTY_ENTRY: TenantAppReleaseEntry = {
  version: "",
  windows: "",
  macos: "",
  linux_deb: "",
  linux_appimage: "",
  android_apk: "",
  ios_url: "",
};

function cleanEntry(entry: TenantAppReleaseEntry): TenantAppReleaseEntry | undefined {
  const out: TenantAppReleaseEntry = {};
  (Object.keys(EMPTY_ENTRY) as Array<keyof TenantAppReleaseEntry>).forEach((k) => {
    const val = (entry[k] || "").trim();
    if (val) out[k] = val;
  });
  return Object.keys(out).length > 0 ? out : undefined;
}

export function StandaloneAppsReleaseCard({
  storeName,
  domain,
  pwaInstallable,
  initialReleases,
  iconBustKey,
}: {
  storeName: string;
  domain: string;
  pwaInstallable: boolean;
  initialReleases?: TenantAppReleases;
  iconBustKey?: string;
}) {
  const queryClient = useQueryClient();
  const [activeSurface, setActiveSurface] = useState<"storefront" | "workspace">("storefront");
  const [storefrontForm, setStorefrontForm] = useState<TenantAppReleaseEntry>(EMPTY_ENTRY);
  const [workspaceForm, setWorkspaceForm] = useState<TenantAppReleaseEntry>(EMPTY_ENTRY);

  useEffect(() => {
    setStorefrontForm({ ...EMPTY_ENTRY, ...(initialReleases?.storefront ?? {}) });
    setWorkspaceForm({ ...EMPTY_ENTRY, ...(initialReleases?.workspace ?? {}) });
  }, [initialReleases]);

  const saveMut = useMutation({
    mutationFn: () => {
      const payload: TenantAppReleases = {};
      const sf = cleanEntry(storefrontForm);
      const ws = cleanEntry(workspaceForm);
      if (sf) payload.storefront = sf;
      if (ws) payload.workspace = ws;
      return tenantsApi.updateBranding({ app_releases: payload });
    },
    onSuccess: () => {
      toast.success("Standalone app download links saved.");
      queryClient.invalidateQueries({ queryKey: queryKeys.tenant.branding });
    },
    onError: (err) =>
      toast.error(
        err instanceof ApiError
          ? err.message
          : "Could not save app releases. Use valid https:// URLs."
      ),
  });

  const currentForm = activeSurface === "storefront" ? storefrontForm : workspaceForm;
  const setCurrentField = (key: keyof TenantAppReleaseEntry, value: string) => {
    if (activeSurface === "storefront") {
      setStorefrontForm((prev) => ({ ...prev, [key]: value }));
    } else {
      setWorkspaceForm((prev) => ({ ...prev, [key]: value }));
    }
  };

  const bust = iconBustKey ? `&v=${encodeURIComponent(iconBustKey)}` : "";
  const buildCmd = `bun scripts/brand-tenant-app.mjs --domain ${domain} --surface ${activeSurface} --version ${currentForm.version || "1.0.0"}`;

  return (
    <Card>
      <CardHeader>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <CardTitle className="flex items-center gap-2">
              <Laptop className="h-5 w-5 text-primary" />
              Standalone Apps &amp; Separate App Icons
            </CardTitle>
            <CardDescription className="mt-1">
              Preview separate Storefront vs. Workspace/POS app logos and publish native OS
              installers (Windows, macOS, Ubuntu/Linux, Android, iOS) with automatic OS detection.
            </CardDescription>
          </div>
          <Badge variant={pwaInstallable ? "success" : "outline"}>
            {pwaInstallable ? "PWA Enabled" : "Plan Upgrade Required"}
          </Badge>
        </div>
      </CardHeader>
      <CardContent className="space-y-6">
        {/* Live Side-by-Side Separate Icon Preview */}
        <div className="grid gap-4 sm:grid-cols-2">
          <div className="flex items-center gap-3.5 rounded-xl border border-border bg-muted/30 p-3.5">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src={`/api/favicon?format=png&size=192&purpose=standard&surface=storefront${bust}`}
              alt="Storefront App Icon"
              width={56}
              height={56}
              className="h-14 w-14 shrink-0 rounded-2xl border border-border bg-card object-contain p-1 shadow-xs"
            />
            <div className="min-w-0">
              <p className="truncate text-sm font-semibold text-foreground">{storeName}</p>
              <p className="text-xs text-muted-foreground">Storefront App Icon (Shoppers)</p>
              <p className="mt-0.5 text-[11px] text-muted-foreground">
                Uses Storefront Favicon &rarr; Storefront Logo &rarr; Store Monogram
              </p>
            </div>
          </div>

          <div className="flex items-center gap-3.5 rounded-xl border border-border bg-muted/30 p-3.5">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src={`/api/favicon?format=png&size=192&purpose=standard&surface=workspace${bust}`}
              alt="Workspace App Icon"
              width={56}
              height={56}
              className="h-14 w-14 shrink-0 rounded-2xl border border-border bg-card object-contain p-1 shadow-xs"
            />
            <div className="min-w-0">
              <p className="truncate text-sm font-semibold text-foreground">
                {storeName} Workspace
              </p>
              <p className="text-xs text-muted-foreground">Workspace &amp; POS App Icon (Staff)</p>
              <p className="mt-0.5 text-[11px] text-muted-foreground">
                Uses Company Logo (Settings) &rarr; Workspace Monogram
              </p>
            </div>
          </div>
        </div>

        {!pwaInstallable ? (
          <div className="flex items-center gap-2 rounded-lg border border-dashed border-border bg-muted/40 px-4 py-3 text-xs text-muted-foreground">
            <Lock className="h-4 w-4 shrink-0 text-primary" />
            <span>
              Standalone PWA and native app release publishing require the{" "}
              <strong className="text-foreground">Installable Cross-Platform PWA</strong> feature
              (included on Advance and Enterprise plans).
            </span>
          </div>
        ) : (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="inline-flex rounded-lg border border-border bg-muted/40 p-1 text-xs">
                <button
                  type="button"
                  onClick={() => setActiveSurface("storefront")}
                  className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 font-medium transition-colors cursor-pointer ${
                    activeSurface === "storefront"
                      ? "bg-card text-foreground shadow-xs"
                      : "text-muted-foreground hover:text-foreground"
                  }`}
                >
                  <Smartphone className="h-3.5 w-3.5" /> Storefront App Releases
                </button>
                <button
                  type="button"
                  onClick={() => setActiveSurface("workspace")}
                  className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 font-medium transition-colors cursor-pointer ${
                    activeSurface === "workspace"
                      ? "bg-card text-foreground shadow-xs"
                      : "text-muted-foreground hover:text-foreground"
                  }`}
                >
                  <Laptop className="h-3.5 w-3.5" /> Workspace &amp; POS Releases
                </button>
              </div>
              <Button
                type="button"
                size="sm"
                variant="outline"
                className="gap-1.5 text-xs"
                onClick={() => {
                  navigator.clipboard?.writeText(buildCmd).catch(() => undefined);
                  toast.success("White-label build command copied.");
                }}
              >
                <Terminal className="h-3.5 w-3.5" />
                Copy Build Command
                <Copy className="h-3 w-3 opacity-60" />
              </Button>
            </div>

            <div className="grid gap-3.5 sm:grid-cols-2">
              <div className="space-y-1">
                <Label htmlFor="rel-ver" className="text-xs">
                  Release Version
                </Label>
                <Input
                  id="rel-ver"
                  placeholder="1.0.0"
                  value={currentForm.version || ""}
                  onChange={(e) => setCurrentField("version", e.target.value)}
                />
              </div>
              <div className="space-y-1">
                <Label htmlFor="rel-linux-deb" className="text-xs">
                  Ubuntu / Debian Installer (.deb HTTPS URL)
                </Label>
                <Input
                  id="rel-linux-deb"
                  type="url"
                  placeholder="https://releases.example.com/store_1.0.0_amd64.deb"
                  value={currentForm.linux_deb || ""}
                  onChange={(e) => setCurrentField("linux_deb", e.target.value)}
                />
              </div>
              <div className="space-y-1">
                <Label htmlFor="rel-linux-appimage" className="text-xs">
                  Linux AppImage (.AppImage HTTPS URL)
                </Label>
                <Input
                  id="rel-linux-appimage"
                  type="url"
                  placeholder="https://releases.example.com/store_1.0.0_amd64.AppImage"
                  value={currentForm.linux_appimage || ""}
                  onChange={(e) => setCurrentField("linux_appimage", e.target.value)}
                />
              </div>
              <div className="space-y-1">
                <Label htmlFor="rel-win" className="text-xs">
                  Windows Installer (.msi / .exe HTTPS URL)
                </Label>
                <Input
                  id="rel-win"
                  type="url"
                  placeholder="https://releases.example.com/store_1.0.0_x64.msi"
                  value={currentForm.windows || ""}
                  onChange={(e) => setCurrentField("windows", e.target.value)}
                />
              </div>
              <div className="space-y-1">
                <Label htmlFor="rel-mac" className="text-xs">
                  macOS Installer (.dmg HTTPS URL)
                </Label>
                <Input
                  id="rel-mac"
                  type="url"
                  placeholder="https://releases.example.com/store_1.0.0_universal.dmg"
                  value={currentForm.macos || ""}
                  onChange={(e) => setCurrentField("macos", e.target.value)}
                />
              </div>
              <div className="space-y-1">
                <Label htmlFor="rel-android" className="text-xs">
                  Android App (.apk / Play Store HTTPS URL)
                </Label>
                <Input
                  id="rel-android"
                  type="url"
                  placeholder="https://releases.example.com/store_1.0.0.apk"
                  value={currentForm.android_apk || ""}
                  onChange={(e) => setCurrentField("android_apk", e.target.value)}
                />
              </div>
              <div className="space-y-1 sm:col-span-2">
                <Label htmlFor="rel-ios" className="text-xs">
                  iOS / iPadOS App Store or TestFlight HTTPS URL
                </Label>
                <Input
                  id="rel-ios"
                  type="url"
                  placeholder="https://apps.apple.com/app/..."
                  value={currentForm.ios_url || ""}
                  onChange={(e) => setCurrentField("ios_url", e.target.value)}
                />
              </div>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
              <p className="text-[11px] text-muted-foreground">
                Leave any OS empty to automatically fall back to instant PWA installation for that
                OS.
              </p>
              <Button
                type="button"
                disabled={saveMut.isPending}
                onClick={() => saveMut.mutate()}
                className="gap-1.5"
              >
                <Save className="h-4 w-4" />
                {saveMut.isPending ? "Saving..." : "Save Native App Links"}
              </Button>
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
