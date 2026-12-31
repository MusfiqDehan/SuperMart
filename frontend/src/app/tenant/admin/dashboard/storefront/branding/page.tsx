"use client";

import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Lock, Save, Upload } from "lucide-react";
import { storefrontApi } from "@/lib/api/modules/storefront.api";
import { tenantsApi } from "@/lib/api/modules/tenants.api";
import { queryKeys } from "@/lib/api/query-keys";
import { ApiError } from "@/lib/api/errors";
import { useTenantAccess } from "@/lib/auth/use-tenant-access";
import {
  applyBrandPaletteToDocument,
  DEFAULT_BRAND_PRIMARY,
  DEFAULT_BRAND_SECONDARY,
} from "@/lib/theme/brand-palette";
import { normalizeStorefrontConfig } from "@/themes/schema";
import { SuperMartLogo } from "@/components/brand/supermart-logo";
import { SocialBrandingPreviewCard } from "@/components/brand/social-branding-preview-card";
import { StandaloneAppsReleaseCard } from "@/components/pwa/app-releases-manager";
import { syncDocumentFavicon } from "@/components/brand/brand-theme-sync";
import { PageHeader } from "@/components/dashboard/page-header";
import { TenantPermissionGate } from "@/components/dashboard/permission-gate";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

export default function StorefrontBrandingPage() {
  const queryClient = useQueryClient();
  const { hasFeature, can } = useTenantAccess();
  const canEditStoreName = hasFeature("custom_store_name") && can("custom_store_name", "edit");
  const canEditLogo = hasFeature("custom_logo") && can("custom_logo", "edit");
  const canEditColors = hasFeature("custom_theme_color") && can("custom_theme_color", "edit");

  const { data } = useQuery({
    queryKey: queryKeys.ecommerce.adminStorefront,
    queryFn: () => storefrontApi.getAdminStorefront(),
  });
  const { data: tenantBranding } = useQuery({
    queryKey: queryKeys.tenant.branding,
    queryFn: () => tenantsApi.getBranding(),
  });

  const [storeName, setStoreName] = useState("");
  const [tagline, setTagline] = useState("");
  const [primaryColor, setPrimaryColor] = useState(DEFAULT_BRAND_PRIMARY);
  const [secondaryColor, setSecondaryColor] = useState(DEFAULT_BRAND_SECONDARY);
  const [contactEmail, setContactEmail] = useState("");
  const [contactPhone, setContactPhone] = useState("");
  const [contactAddress, setContactAddress] = useState("");

  useEffect(() => {
    if (!data && !tenantBranding) return;
    const cfg = normalizeStorefrontConfig(data);
    setStoreName(tenantBranding?.name || cfg.storeName);
    setTagline(cfg.tagline);
    setPrimaryColor(tenantBranding?.primary_color || cfg.primaryColor);
    setSecondaryColor(tenantBranding?.secondary_color || cfg.secondaryColor);
    setContactEmail(cfg.contactEmail ?? "");
    setContactPhone(cfg.contactPhone ?? "");
    setContactAddress(cfg.contactAddress ?? "");
  }, [data, tenantBranding]);

  const saveMut = useMutation({
    mutationFn: async () => {
      const tenantPatch: { name?: string; primary_color?: string; secondary_color?: string } = {};
      if (canEditStoreName && storeName.trim()) tenantPatch.name = storeName.trim();
      if (canEditColors) {
        tenantPatch.primary_color = primaryColor;
        tenantPatch.secondary_color = secondaryColor;
      }
      if (Object.keys(tenantPatch).length > 0) {
        const updated = await tenantsApi.updateBranding(tenantPatch);
        applyBrandPaletteToDocument(updated.primary_color, updated.secondary_color);
        const favObj = data?.favicon as { url?: string } | null | undefined;
        syncDocumentFavicon({
          primaryColor: updated.primary_color,
          faviconUrl: favObj?.url ?? null,
        });
      }

      const existingDraft =
        (data?.draft_config as Record<string, unknown> | undefined) ??
        (data?.published_config as Record<string, unknown> | undefined) ??
        {};
      const nextDraft: Record<string, unknown> = {
        ...existingDraft,
        tagline,
        contactEmail,
        contactPhone,
        contactAddress,
      };
      if (canEditStoreName) nextDraft.storeName = storeName;
      if (canEditColors) {
        nextDraft.primaryColor = primaryColor;
        nextDraft.secondaryColor = secondaryColor;
      }
      await storefrontApi.updateAdminStorefront({ draft_config: nextDraft });
      return storefrontApi.publishStorefront();
    },
    onSuccess: () => {
      toast.success("Storefront branding published.");
      queryClient.invalidateQueries({ queryKey: queryKeys.ecommerce.adminStorefront });
      queryClient.invalidateQueries({ queryKey: queryKeys.tenant.branding });
    },
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "Could not save branding."),
  });

  async function uploadLogo(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      await storefrontApi.uploadStorefrontLogo(file);
      toast.success("Storefront logo updated (separate from Workspace company logo).");
      queryClient.invalidateQueries({ queryKey: queryKeys.ecommerce.adminStorefront });
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Logo upload failed.");
    }
  }

  async function uploadFavicon(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      const res = await storefrontApi.uploadStorefrontFavicon(file);
      syncDocumentFavicon({ primaryColor, faviconUrl: res?.favicon?.url ?? null });
      toast.success("Favicon updated.");
      queryClient.invalidateQueries({ queryKey: queryKeys.ecommerce.adminStorefront });
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Favicon upload failed.");
    }
  }

  return (
    <TenantPermissionGate feature="storefront" level="edit">
      <div className="space-y-6">
        <PageHeader
          title="Storefront Branding"
          description="Customize store identity, logo, favicon, brand palette, and customer support contact details."
        />

        <form
          onSubmit={(e) => {
            e.preventDefault();
            saveMut.mutate();
          }}
          className="grid gap-6 lg:grid-cols-2"
        >
          <Card>
            <CardHeader>
              <CardTitle>Identity & Palette</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="rounded-lg border border-border bg-muted/40 p-3">
                <SuperMartLogo
                  name={storeName || "Your Store"}
                  subtitle={tagline || "Storefront Header Preview"}
                  logoUrl={
                    (data?.storefront_logo &&
                    typeof data.storefront_logo === "object" &&
                    "url" in data.storefront_logo
                      ? String((data.storefront_logo as { url?: unknown }).url ?? "")
                      : null) ||
                    tenantBranding?.company_logo?.url ||
                    null
                  }
                  size="md"
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="br-name" className="flex items-center gap-1.5">
                  Store Name
                  {!canEditStoreName ? <Lock className="h-3 w-3 text-muted-foreground" /> : null}
                </Label>
                <Input
                  id="br-name"
                  disabled={!canEditStoreName}
                  value={storeName}
                  onChange={(e) => setStoreName(e.target.value)}
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="br-tag">Tagline</Label>
                <Input id="br-tag" value={tagline} onChange={(e) => setTagline(e.target.value)} />
              </div>
              <div className="grid grid-cols-2 gap-4">
                <div className="space-y-1">
                  <Label className="flex items-center gap-1.5">
                    Primary Color
                    {!canEditColors ? <Lock className="h-3 w-3 text-muted-foreground" /> : null}
                  </Label>
                  <input
                    type="color"
                    disabled={!canEditColors}
                    value={primaryColor}
                    onChange={(e) => setPrimaryColor(e.target.value.toUpperCase())}
                    className="h-10 w-full cursor-pointer rounded border border-border disabled:cursor-not-allowed disabled:opacity-50"
                  />
                </div>
                <div className="space-y-1">
                  <Label className="flex items-center gap-1.5">
                    Secondary Color
                    {!canEditColors ? <Lock className="h-3 w-3 text-muted-foreground" /> : null}
                  </Label>
                  <input
                    type="color"
                    disabled={!canEditColors}
                    value={secondaryColor}
                    onChange={(e) => setSecondaryColor(e.target.value.toUpperCase())}
                    className="h-10 w-full cursor-pointer rounded border border-border disabled:cursor-not-allowed disabled:opacity-50"
                  />
                </div>
              </div>
              <div className="grid grid-cols-2 gap-3 pt-2">
                <label
                  className={`flex items-center justify-center gap-1.5 rounded-lg border border-dashed border-border p-3 text-xs font-medium ${
                    canEditLogo
                      ? "cursor-pointer hover:border-primary/40"
                      : "cursor-not-allowed opacity-50"
                  }`}
                >
                  {canEditLogo ? <Upload className="h-3.5 w-3.5" /> : <Lock className="h-3.5 w-3.5" />}
                  {canEditLogo ? "Upload Storefront Logo" : "Logo Locked"}
                  <input
                    type="file"
                    accept="image/*"
                    disabled={!canEditLogo}
                    className="hidden"
                    onChange={uploadLogo}
                  />
                </label>
                <label
                  className={`flex items-center justify-center gap-1.5 rounded-lg border border-dashed border-border p-3 text-xs font-medium ${
                    canEditLogo
                      ? "cursor-pointer hover:border-primary/40"
                      : "cursor-not-allowed opacity-50"
                  }`}
                >
                  {canEditLogo ? <Upload className="h-3.5 w-3.5" /> : <Lock className="h-3.5 w-3.5" />}
                  {canEditLogo ? "Upload Favicon" : "Favicon Locked"}
                  <input
                    type="file"
                    accept="image/*"
                    disabled={!canEditLogo}
                    className="hidden"
                    onChange={uploadFavicon}
                  />
                </label>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Contact Details</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="space-y-1.5">
                <Label htmlFor="br-email">Support Email</Label>
                <Input id="br-email" type="email" value={contactEmail} onChange={(e) => setContactEmail(e.target.value)} />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="br-phone">Support Phone</Label>
                <Input id="br-phone" value={contactPhone} onChange={(e) => setContactPhone(e.target.value)} />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="br-addr">Store Address</Label>
                <Input id="br-addr" value={contactAddress} onChange={(e) => setContactAddress(e.target.value)} />
              </div>
              <Button type="submit" disabled={saveMut.isPending} className="gap-1.5">
                <Save className="h-4 w-4" /> Save &amp; Publish Branding
              </Button>
            </CardContent>
          </Card>
        </form>

        <StandaloneAppsReleaseCard
          storeName={storeName || tenantBranding?.name || "Your Store"}
          domain={
            typeof window !== "undefined"
              ? window.location.host
              : `${tenantBranding?.slug || "store"}.supermart.musfiqdehan.com`
          }
          pwaInstallable={hasFeature("pwa_installable")}
          initialReleases={tenantBranding?.app_releases}
          iconBustKey={String(
            (data?.storefront_logo as { id?: string } | null | undefined)?.id ||
              (data?.favicon as { id?: string } | null | undefined)?.id ||
              tenantBranding?.company_logo?.id ||
              primaryColor
          )}
        />

        <SocialBrandingPreviewCard
          scope="tenant"
          title={storeName || tenantBranding?.name || "Your Store"}
          subtitle={tagline || "Fresh retail & everyday commerce"}
          domain={
            typeof window !== "undefined"
              ? window.location.host
              : `${tenantBranding?.slug || "store"}.supermart.musfiqdehan.com`
          }
          primaryColor={primaryColor}
          activeTheme={typeof data?.active_theme === "string" ? data.active_theme : "supermarket"}
          customFaviconUrl={
            data?.favicon && typeof data.favicon === "object" && "url" in data.favicon
              ? String((data.favicon as { url?: unknown }).url ?? "")
              : null
          }
          customSocialCoverUrl={
            data?.social_cover &&
            typeof data.social_cover === "object" &&
            "url" in data.social_cover
              ? String((data.social_cover as { url?: unknown }).url ?? "")
              : null
          }
          locked={!canEditLogo}
          lockedMessage="Custom favicon and social cover uploads require the Custom Logo branding feature on your subscription plan."
          onUploadFavicon={async (file) => {
            try {
              const res = await storefrontApi.uploadStorefrontFavicon(file);
              syncDocumentFavicon({ primaryColor, faviconUrl: res?.favicon?.url ?? null });
              toast.success("Store favicon updated.");
              queryClient.invalidateQueries({ queryKey: queryKeys.ecommerce.adminStorefront });
            } catch (err) {
              toast.error(err instanceof ApiError ? err.message : "Favicon upload failed.");
            }
          }}
          onRemoveFavicon={async () => {
            try {
              await storefrontApi.deleteStorefrontFavicon();
              syncDocumentFavicon({ primaryColor, faviconUrl: null });
              toast.success("Favicon reset to dynamic brand mark.");
              queryClient.invalidateQueries({ queryKey: queryKeys.ecommerce.adminStorefront });
            } catch (err) {
              toast.error(err instanceof ApiError ? err.message : "Could not remove favicon.");
            }
          }}
          onUploadSocialCover={async (file) => {
            try {
              await storefrontApi.uploadStorefrontSocialCover(file);
              toast.success("Storefront social media cover updated.");
              queryClient.invalidateQueries({ queryKey: queryKeys.ecommerce.adminStorefront });
            } catch (err) {
              toast.error(err instanceof ApiError ? err.message : "Cover upload failed.");
            }
          }}
          onRemoveSocialCover={async () => {
            try {
              await storefrontApi.deleteStorefrontSocialCover();
              toast.success("Social cover reset to dynamic theme cover.");
              queryClient.invalidateQueries({ queryKey: queryKeys.ecommerce.adminStorefront });
            } catch (err) {
              toast.error(err instanceof ApiError ? err.message : "Could not remove cover.");
            }
          }}
        />
      </div>
    </TenantPermissionGate>
  );
}
