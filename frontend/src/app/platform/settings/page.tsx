"use client";

import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Check, Palette, RotateCcw, Save, Sparkles } from "lucide-react";
import { platformApi } from "@/lib/api/modules/platform.api";
import { queryKeys } from "@/lib/api/query-keys";
import { ApiError } from "@/lib/api/errors";
import {
  applyBrandPaletteToDocument,
  BRAND_COLOR_PRESETS,
  DEFAULT_BRAND_PRIMARY,
  DEFAULT_BRAND_SECONDARY,
  normalizeBrandHex,
} from "@/lib/theme/brand-palette";
import { SuperMartLogo } from "@/components/brand/supermart-logo";
import { SocialBrandingPreviewCard } from "@/components/brand/social-branding-preview-card";
import { syncDocumentFavicon } from "@/components/brand/brand-theme-sync";
import { PageHeader } from "@/components/dashboard/page-header";
import { PlatformPermissionGate } from "@/components/dashboard/permission-gate";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import { Badge } from "@/components/ui/badge";

const BRAND_STORAGE_KEY = "supermart_platform_brand_colors";

export default function PlatformSettingsPage() {
  const queryClient = useQueryClient();
  const { data } = useQuery({
    queryKey: queryKeys.platform.settings,
    queryFn: () => platformApi.getSettings(),
  });

  const [primaryColor, setPrimaryColor] = useState(DEFAULT_BRAND_PRIMARY);
  const [secondaryColor, setSecondaryColor] = useState(DEFAULT_BRAND_SECONDARY);
  const [defaultTimezone, setDefaultTimezone] = useState("Asia/Dhaka");
  const [defaultLanguage, setDefaultLanguage] = useState("en");
  const [defaultCurrency, setDefaultCurrency] = useState("USD");
  const [usdToBdtRate, setUsdToBdtRate] = useState("120");
  const [enableCurrencyConversion, setEnableCurrencyConversion] = useState(false);
  const [enableCustomDomains, setEnableCustomDomains] = useState(false);

  useEffect(() => {
    if (!data) return;
    if (data.primary_color) setPrimaryColor(normalizeBrandHex(String(data.primary_color)));
    if (data.secondary_color) {
      setSecondaryColor(normalizeBrandHex(String(data.secondary_color), DEFAULT_BRAND_SECONDARY));
    }
    if (data.default_timezone) setDefaultTimezone(String(data.default_timezone));
    if (data.default_language) setDefaultLanguage(String(data.default_language));
    if (data.default_currency) setDefaultCurrency(String(data.default_currency));
    if (data.usd_to_bdt_rate !== undefined) setUsdToBdtRate(String(data.usd_to_bdt_rate));
    if (data.enable_currency_conversion !== undefined) {
      setEnableCurrencyConversion(Boolean(data.enable_currency_conversion));
    }
    if (data.enable_custom_domains !== undefined) {
      setEnableCustomDomains(Boolean(data.enable_custom_domains));
    }
  }, [data]);

  const previewColor = (nextPrimary: string, nextSecondary = secondaryColor) => {
    setPrimaryColor(nextPrimary);
    setSecondaryColor(nextSecondary);
    if (/^#[0-9A-Fa-f]{6}$/.test(nextPrimary)) {
      applyBrandPaletteToDocument(nextPrimary, nextSecondary);
      const customFav =
        data?.favicon && typeof data.favicon === "object" && "url" in data.favicon
          ? String((data.favicon as { url?: unknown }).url ?? "")
          : null;
      syncDocumentFavicon({ primaryColor: nextPrimary, faviconUrl: customFav });
    }
  };

  const saveMut = useMutation({
    mutationFn: () =>
      platformApi.updateSettings({
        primary_color: normalizeBrandHex(primaryColor),
        secondary_color: normalizeBrandHex(secondaryColor, DEFAULT_BRAND_SECONDARY),
        default_timezone: defaultTimezone,
        default_language: defaultLanguage,
        default_currency: defaultCurrency,
        usd_to_bdt_rate: Number(usdToBdtRate),
        enable_currency_conversion: enableCurrencyConversion,
        enable_custom_domains: enableCustomDomains,
      }),
    onSuccess: (updated) => {
      const savedPrimary = normalizeBrandHex(
        String(updated?.primary_color ?? primaryColor),
        DEFAULT_BRAND_PRIMARY
      );
      const savedSecondary = normalizeBrandHex(
        String(updated?.secondary_color ?? secondaryColor),
        DEFAULT_BRAND_SECONDARY
      );
      applyBrandPaletteToDocument(savedPrimary, savedSecondary);
      const savedFav =
        updated?.favicon && typeof updated.favicon === "object" && "url" in updated.favicon
          ? String((updated.favicon as { url?: unknown }).url ?? "")
          : null;
      syncDocumentFavicon({ primaryColor: savedPrimary, faviconUrl: savedFav });
      try {
        window.sessionStorage.setItem(
          BRAND_STORAGE_KEY,
          JSON.stringify({ primary: savedPrimary, secondary: savedSecondary })
        );
      } catch {
        // ignore storage restrictions
      }
      toast.success("Platform settings & brand palette saved.");
      queryClient.invalidateQueries({ queryKey: queryKeys.platform.settings });
    },
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "Could not save settings."),
  });

  return (
    <PlatformPermissionGate moduleKey="platform.settings" level="view">
      <div className="space-y-6">
        <PageHeader
          title="Platform Settings"
          description="Control global brand colors, logo palette inheritance, regional defaults, FX conversion, and custom domain policy."
        />

        <form
          onSubmit={(e) => {
            e.preventDefault();
            saveMut.mutate();
          }}
          className="grid gap-6 xl:grid-cols-12"
        >
          {/* Dynamic Brand Color & Logo Inheritance */}
          <Card className="xl:col-span-7">
            <CardHeader>
              <div className="flex items-center justify-between gap-2">
                <div>
                  <CardTitle className="flex items-center gap-2">
                    <Palette className="h-4 w-4 text-primary" />
                    Platform Primary Color &amp; Logo Theme
                  </CardTitle>
                  <CardDescription className="mt-1">
                    Updates the SuperMart logo, marketing site, Platform Admin, and all tenants
                    inheriting the default platform theme in real time.
                  </CardDescription>
                </div>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  className="gap-1.5 shrink-0"
                  onClick={() => previewColor(DEFAULT_BRAND_PRIMARY, DEFAULT_BRAND_SECONDARY)}
                >
                  <RotateCcw className="h-3.5 w-3.5" /> Reset Violet
                </Button>
              </div>
            </CardHeader>
            <CardContent className="space-y-5">
              <div>
                <Label className="text-xs text-muted-foreground">Curated SaaS Presets</Label>
                <div className="mt-2 grid grid-cols-2 gap-2 sm:grid-cols-4">
                  {BRAND_COLOR_PRESETS.map((preset) => {
                    const active =
                      normalizeBrandHex(primaryColor) === normalizeBrandHex(preset.primary);
                    return (
                      <button
                        key={preset.name}
                        type="button"
                        onClick={() => previewColor(preset.primary, preset.secondary)}
                        className={`flex items-center gap-2 rounded-lg border px-2.5 py-2 text-left text-xs font-medium transition-colors cursor-pointer ${
                          active
                            ? "border-primary bg-primary-soft text-primary"
                            : "border-border bg-card text-foreground hover:bg-muted"
                        }`}
                      >
                        <span
                          className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full text-white shadow-xs"
                          style={{ backgroundColor: preset.primary }}
                        >
                          {active ? <Check className="h-3 w-3" /> : null}
                        </span>
                        <span className="truncate">{preset.name}</span>
                      </button>
                    );
                  })}
                </div>
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                <div className="space-y-1.5">
                  <Label htmlFor="ps-primary">Primary Color (Hex)</Label>
                  <div className="flex items-center gap-2">
                    <input
                      type="color"
                      aria-label="Pick primary color"
                      value={normalizeBrandHex(primaryColor)}
                      onChange={(e) => previewColor(e.target.value.toUpperCase(), secondaryColor)}
                      className="h-10 w-12 shrink-0 cursor-pointer rounded-md border border-border bg-transparent p-0.5"
                    />
                    <Input
                      id="ps-primary"
                      value={primaryColor}
                      onChange={(e) => previewColor(e.target.value.toUpperCase(), secondaryColor)}
                      placeholder="#7C3AED"
                      className="font-mono uppercase"
                      maxLength={7}
                    />
                  </div>
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="ps-secondary">Secondary Accent (Hex)</Label>
                  <div className="flex items-center gap-2">
                    <input
                      type="color"
                      aria-label="Pick secondary color"
                      value={normalizeBrandHex(secondaryColor, DEFAULT_BRAND_SECONDARY)}
                      onChange={(e) => previewColor(primaryColor, e.target.value.toUpperCase())}
                      className="h-10 w-12 shrink-0 cursor-pointer rounded-md border border-border bg-transparent p-0.5"
                    />
                    <Input
                      id="ps-secondary"
                      value={secondaryColor}
                      onChange={(e) => previewColor(primaryColor, e.target.value.toUpperCase())}
                      placeholder="#1E1B4B"
                      className="font-mono uppercase"
                      maxLength={7}
                    />
                  </div>
                </div>
              </div>

              {/* Live Brand & Logo Preview */}
              <div className="rounded-xl border border-border bg-muted/40 p-4">
                <div className="flex flex-wrap items-center justify-between gap-4">
                  <SuperMartLogo
                    name="SuperMart"
                    subtitle="Live Logo Color Inheritance"
                    size="lg"
                  />
                  <div className="flex items-center gap-2">
                    <Badge variant="default" className="gap-1">
                      <Sparkles className="h-3 w-3" /> Active Theme
                    </Badge>
                    <Button type="button" size="sm">
                      Primary CTA
                    </Button>
                  </div>
                </div>
                <p className="mt-3 text-xs text-muted-foreground">
                  All tenants using the default theme inherit this color &amp; SVG mark automatically.
                  Tenants on plans with <code className="font-mono">custom_theme_color</code> or{" "}
                  <code className="font-mono">custom_logo</code> can override them from Tenant Settings.
                </p>
              </div>
            </CardContent>
          </Card>

          {/* Regional, Currency & Domain Policy */}
          <Card className="xl:col-span-5">
            <CardHeader>
              <CardTitle>Regional, Currency &amp; Domains</CardTitle>
              <CardDescription>
                Platform-wide tenant creation defaults and billing FX settings.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="grid grid-cols-2 gap-4">
                <div className="space-y-1.5">
                  <Label htmlFor="ps-tz">Default Timezone</Label>
                  <Input
                    id="ps-tz"
                    value={defaultTimezone}
                    onChange={(e) => setDefaultTimezone(e.target.value)}
                    placeholder="Asia/Dhaka"
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="ps-lang">Default Language</Label>
                  <Input
                    id="ps-lang"
                    value={defaultLanguage}
                    onChange={(e) => setDefaultLanguage(e.target.value)}
                    placeholder="en"
                  />
                </div>
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div className="space-y-1.5">
                  <Label htmlFor="ps-curr">Default Currency</Label>
                  <Input
                    id="ps-curr"
                    value={defaultCurrency}
                    onChange={(e) => setDefaultCurrency(e.target.value.toUpperCase())}
                    placeholder="USD"
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="ps-rate">USD → BDT Rate</Label>
                  <Input
                    id="ps-rate"
                    type="number"
                    step="0.01"
                    value={usdToBdtRate}
                    onChange={(e) => setUsdToBdtRate(e.target.value)}
                  />
                </div>
              </div>

              <div className="flex items-center justify-between gap-3 rounded-lg border border-border p-3">
                <div>
                  <Label>Enable Gateway Currency Conversion</Label>
                  <p className="text-xs text-muted-foreground">
                    Convert gateway payment amounts using configured FX rates
                  </p>
                </div>
                <Switch
                  checked={enableCurrencyConversion}
                  onCheckedChange={setEnableCurrencyConversion}
                />
              </div>

              <div className="flex items-center justify-between gap-3 rounded-lg border border-border p-3">
                <div>
                  <Label>Enable Custom Tenant Domains</Label>
                  <p className="text-xs text-muted-foreground">
                    Global master switch allowing verified tenant custom domains
                  </p>
                </div>
                <Switch
                  checked={enableCustomDomains}
                  onCheckedChange={setEnableCustomDomains}
                />
              </div>

              <Button type="submit" disabled={saveMut.isPending} className="w-full gap-1.5">
                <Save className="h-4 w-4" />
                {saveMut.isPending ? "Saving..." : "Save Platform Settings"}
              </Button>
            </CardContent>
          </Card>
        </form>

        <SocialBrandingPreviewCard
          scope="platform"
          title="SuperMart — Multi-Tenant Retail & E-Commerce OS"
          ogTitle="SuperMart"
          subtitle="Run modern supermarkets, multi-warehouse inventory, Web POS, and customizable storefronts in one retail cloud."
          domain="supermart.musfiqdehan.com"
          primaryColor={primaryColor}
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
          onUploadFavicon={async (file) => {
            try {
              const res = await platformApi.uploadSettingsFavicon(file);
              syncDocumentFavicon({ primaryColor, faviconUrl: res?.favicon?.url ?? null });
              toast.success("Platform favicon updated.");
              queryClient.invalidateQueries({ queryKey: queryKeys.platform.settings });
            } catch (err) {
              toast.error(err instanceof ApiError ? err.message : "Favicon upload failed.");
            }
          }}
          onRemoveFavicon={async () => {
            try {
              await platformApi.deleteSettingsFavicon();
              syncDocumentFavicon({ primaryColor, faviconUrl: null });
              toast.success("Platform favicon reset to dynamic mark.");
              queryClient.invalidateQueries({ queryKey: queryKeys.platform.settings });
            } catch (err) {
              toast.error(err instanceof ApiError ? err.message : "Could not remove favicon.");
            }
          }}
          onUploadSocialCover={async (file) => {
            try {
              await platformApi.uploadSettingsSocialCover(file);
              toast.success("Platform social media cover updated.");
              queryClient.invalidateQueries({ queryKey: queryKeys.platform.settings });
            } catch (err) {
              toast.error(err instanceof ApiError ? err.message : "Cover upload failed.");
            }
          }}
          onRemoveSocialCover={async () => {
            try {
              await platformApi.deleteSettingsSocialCover();
              toast.success("Platform social cover reset to dynamic Nano Banana cover.");
              queryClient.invalidateQueries({ queryKey: queryKeys.platform.settings });
            } catch (err) {
              toast.error(err instanceof ApiError ? err.message : "Could not remove cover.");
            }
          }}
        />
      </div>
    </PlatformPermissionGate>
  );
}
