"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import {
  Check,
  ImageIcon,
  Lock,
  Palette,
  RotateCcw,
  Save,
  Store,
  Trash2,
  Upload,
} from "lucide-react";
import { tenantsApi } from "@/lib/api/modules/tenants.api";
import { queryKeys } from "@/lib/api/query-keys";
import { ApiError } from "@/lib/api/errors";
import { useTenantAccess } from "@/lib/auth/use-tenant-access";
import {
  applyBrandPaletteToDocument,
  BRAND_COLOR_PRESETS,
  DEFAULT_BRAND_PRIMARY,
  DEFAULT_BRAND_SECONDARY,
  normalizeBrandHex,
} from "@/lib/theme/brand-palette";
import { SuperMartLogo } from "@/components/brand/supermart-logo";
import { PageHeader } from "@/components/dashboard/page-header";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Badge } from "@/components/ui/badge";

function LockedFeatureNotice({ featureLabel }: { featureLabel: string }) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-dashed border-border bg-muted/40 px-4 py-3 text-xs">
      <div className="flex items-center gap-2 text-muted-foreground">
        <Lock className="h-3.5 w-3.5 shrink-0 text-primary" />
        <span>
          <strong className="text-foreground">{featureLabel}</strong> is not included in your
          current package or has been disabled by Platform Admin.
        </span>
      </div>
      <Link href="/dashboard/subscription">
        <Button type="button" size="sm" variant="outline">
          View Plans
        </Button>
      </Link>
    </div>
  );
}

export default function TenantSettingsPage() {
  const queryClient = useQueryClient();
  const { hasFeature, can } = useTenantAccess();

  const canEditStoreName = hasFeature("custom_store_name") && can("custom_store_name", "edit");
  const canEditLogo = hasFeature("custom_logo") && can("custom_logo", "edit");
  const canEditColors = hasFeature("custom_theme_color") && can("custom_theme_color", "edit");

  const { data: me } = useQuery({
    queryKey: queryKeys.tenant.me,
    queryFn: () => tenantsApi.getMe(),
  });

  const { data: branding } = useQuery({
    queryKey: queryKeys.tenant.branding,
    queryFn: () => tenantsApi.getBranding(),
  });

  // Branding state
  const [storeName, setStoreName] = useState("");
  const [primaryColor, setPrimaryColor] = useState(DEFAULT_BRAND_PRIMARY);
  const [secondaryColor, setSecondaryColor] = useState(DEFAULT_BRAND_SECONDARY);
  const [uploadingLogo, setUploadingLogo] = useState(false);

  // Profile & security state
  const [fullName, setFullName] = useState("");
  const [phone, setPhone] = useState("");
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");

  useEffect(() => {
    if (!me) return;
    if (me.full_name) setFullName(String(me.full_name));
    if (me.phone) setPhone(String(me.phone));
  }, [me]);

  useEffect(() => {
    if (!branding) return;
    setStoreName(branding.name || "");
    setPrimaryColor(normalizeBrandHex(branding.primary_color));
    setSecondaryColor(normalizeBrandHex(branding.secondary_color, DEFAULT_BRAND_SECONDARY));
  }, [branding]);

  const renameMut = useMutation({
    mutationFn: () => tenantsApi.updateBranding({ name: storeName.trim() }),
    onSuccess: () => {
      toast.success("Store name updated.");
      queryClient.invalidateQueries({ queryKey: queryKeys.tenant.branding });
      queryClient.invalidateQueries({ queryKey: queryKeys.ecommerce.adminStorefront });
    },
    onError: (err) =>
      toast.error(err instanceof ApiError ? err.message : "Could not update store name."),
  });

  const colorMut = useMutation({
    mutationFn: (opts: { reset?: boolean }) =>
      opts.reset
        ? tenantsApi.updateBranding({ reset_colors: true })
        : tenantsApi.updateBranding({
            primary_color: normalizeBrandHex(primaryColor),
            secondary_color: normalizeBrandHex(secondaryColor, DEFAULT_BRAND_SECONDARY),
          }),
    onSuccess: (updated, vars) => {
      applyBrandPaletteToDocument(updated.primary_color, updated.secondary_color);
      toast.success(
        vars.reset
          ? "Reset to inherited platform primary color."
          : "Store brand colors saved."
      );
      queryClient.invalidateQueries({ queryKey: queryKeys.tenant.branding });
      queryClient.invalidateQueries({ queryKey: queryKeys.ecommerce.adminStorefront });
    },
    onError: (err) =>
      toast.error(err instanceof ApiError ? err.message : "Could not save brand colors."),
  });

  const deleteLogoMut = useMutation({
    mutationFn: () => tenantsApi.deleteBrandingLogo(),
    onSuccess: () => {
      toast.success("Reverted to default platform logo.");
      queryClient.invalidateQueries({ queryKey: queryKeys.tenant.branding });
      queryClient.invalidateQueries({ queryKey: queryKeys.ecommerce.adminStorefront });
    },
    onError: (err) =>
      toast.error(err instanceof ApiError ? err.message : "Could not remove custom logo."),
  });

  async function handleLogoUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploadingLogo(true);
    try {
      await tenantsApi.uploadBrandingLogo(file);
      toast.success("Custom store logo uploaded.");
      queryClient.invalidateQueries({ queryKey: queryKeys.tenant.branding });
      queryClient.invalidateQueries({ queryKey: queryKeys.ecommerce.adminStorefront });
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Logo upload failed.");
    } finally {
      setUploadingLogo(false);
      e.target.value = "";
    }
  }

  const profileMut = useMutation({
    mutationFn: () => tenantsApi.updateMe({ full_name: fullName, phone }),
    onSuccess: () => {
      toast.success("Profile updated.");
      queryClient.invalidateQueries({ queryKey: queryKeys.tenant.me });
    },
    onError: (err) =>
      toast.error(err instanceof ApiError ? err.message : "Could not update profile."),
  });

  const passwordMut = useMutation({
    mutationFn: () =>
      tenantsApi.changePassword({
        current_password: currentPassword,
        new_password: newPassword,
      }),
    onSuccess: () => {
      toast.success("Password changed successfully.");
      setCurrentPassword("");
      setNewPassword("");
    },
    onError: (err) =>
      toast.error(err instanceof ApiError ? err.message : "Password change failed."),
  });

  const previewColors = (p: string, s = secondaryColor) => {
    setPrimaryColor(p);
    setSecondaryColor(s);
    if (/^#[0-9A-Fa-f]{6}$/.test(p)) {
      applyBrandPaletteToDocument(p, s);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Store & Account Settings"
        description="Manage store identity, brand logo, theme palette, and personal staff credentials. Branding controls adapt to your subscription entitlements."
      />

      {/* Store Name & Logo Row */}
      <div className="grid gap-6 lg:grid-cols-2">
        {/* 1. Store Name (Feature-Gated: custom_store_name) */}
        <Card>
          <CardHeader>
            <div className="flex items-center justify-between gap-2">
              <div>
                <CardTitle className="flex items-center gap-2">
                  <Store className="h-4 w-4 text-primary" /> Store Name &amp; Identity
                </CardTitle>
                <CardDescription>
                  Displayed across your dashboard header, POS receipts, and online storefront.
                </CardDescription>
              </div>
              <Badge variant={canEditStoreName ? "default" : "secondary"}>
                {canEditStoreName ? "Enabled" : "Locked"}
              </Badge>
            </div>
          </CardHeader>
          <CardContent className="space-y-4">
            {!canEditStoreName ? (
              <LockedFeatureNotice featureLabel="Custom Store Name" />
            ) : null}
            <form
              onSubmit={(e) => {
                e.preventDefault();
                renameMut.mutate();
              }}
              className="space-y-4"
            >
              <div className="space-y-1.5">
                <Label htmlFor="set-store-name">Store Display Name</Label>
                <Input
                  id="set-store-name"
                  value={storeName}
                  disabled={!canEditStoreName}
                  onChange={(e) => setStoreName(e.target.value)}
                  placeholder="My Supermarket"
                />
              </div>
              <Button
                type="submit"
                disabled={!canEditStoreName || renameMut.isPending || storeName.trim().length < 2}
                className="gap-1.5"
              >
                <Save className="h-4 w-4" />
                {renameMut.isPending ? "Saving..." : "Save Store Name"}
              </Button>
            </form>
          </CardContent>
        </Card>

        {/* 2. Custom Store Logo (Feature-Gated: custom_logo) */}
        <Card>
          <CardHeader>
            <div className="flex items-center justify-between gap-2">
              <div>
                <CardTitle className="flex items-center gap-2">
                  <ImageIcon className="h-4 w-4 text-primary" /> Store Logo
                </CardTitle>
                <CardDescription>
                  Inherits the dynamic platform emblem by default. Upload your own brand mark when unlocked.
                </CardDescription>
              </div>
              <Badge variant={canEditLogo ? "default" : "secondary"}>
                {branding?.company_logo?.url ? "Custom Logo" : "Platform Default"}
              </Badge>
            </div>
          </CardHeader>
          <CardContent className="space-y-4">
            {!canEditLogo ? <LockedFeatureNotice featureLabel="Custom Store Logo" /> : null}
            <div className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-border bg-muted/40 p-4">
              <SuperMartLogo
                name={storeName || branding?.name || "Your Store"}
                subtitle={
                  branding?.company_logo?.url
                    ? branding.company_logo.original_filename || "Uploaded brand mark"
                    : "Dynamic platform SVG emblem"
                }
                logoUrl={branding?.company_logo?.url ?? null}
                size="lg"
              />
              {canEditLogo ? (
                <div className="flex flex-wrap items-center gap-2">
                  <label className="inline-flex h-9 cursor-pointer items-center gap-1.5 rounded-md bg-primary px-3.5 text-xs font-medium text-primary-foreground hover:bg-primary-hover transition-colors">
                    <Upload className="h-3.5 w-3.5" />
                    {uploadingLogo ? "Uploading..." : "Upload Logo"}
                    <input
                      type="file"
                      accept="image/png,image/jpeg,image/webp,image/svg+xml"
                      className="hidden"
                      disabled={uploadingLogo}
                      onChange={handleLogoUpload}
                    />
                  </label>
                  {branding?.company_logo?.url ? (
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      disabled={deleteLogoMut.isPending}
                      onClick={() => deleteLogoMut.mutate()}
                      className="gap-1.5"
                    >
                      <Trash2 className="h-3.5 w-3.5" /> Reset Default
                    </Button>
                  ) : null}
                </div>
              ) : null}
            </div>
          </CardContent>
        </Card>
      </div>

      {/* 3. Custom Primary & Theme Color (Feature-Gated: custom_theme_color) */}
      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <CardTitle className="flex items-center gap-2">
                <Palette className="h-4 w-4 text-primary" /> Brand Primary &amp; Theme Color
              </CardTitle>
              <CardDescription>
                Customize your dashboard, POS, storefront buttons, and default logo color — or inherit the live platform theme.
              </CardDescription>
            </div>
            <div className="flex items-center gap-2">
              <Badge variant={branding?.uses_platform_branding ? "secondary" : "default"}>
                {branding?.uses_platform_branding
                  ? `Inheriting Platform (${branding.platform_primary_color})`
                  : `Custom Override (${branding?.primary_color || primaryColor})`}
              </Badge>
              {canEditColors && !branding?.uses_platform_branding ? (
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  disabled={colorMut.isPending}
                  onClick={() => colorMut.mutate({ reset: true })}
                  className="gap-1.5"
                >
                  <RotateCcw className="h-3.5 w-3.5" /> Reset to Platform Default
                </Button>
              ) : null}
            </div>
          </div>
        </CardHeader>
        <CardContent className="space-y-5">
          {!canEditColors ? <LockedFeatureNotice featureLabel="Custom Brand Theme Color" /> : null}

          <div className={!canEditColors ? "pointer-events-none opacity-60 space-y-4" : "space-y-4"}>
            <div className="grid grid-cols-2 gap-2 sm:grid-cols-4 lg:grid-cols-8">
              {BRAND_COLOR_PRESETS.map((preset) => {
                const active =
                  normalizeBrandHex(primaryColor) === normalizeBrandHex(preset.primary);
                return (
                  <button
                    key={preset.name}
                    type="button"
                    disabled={!canEditColors}
                    onClick={() => previewColors(preset.primary, preset.secondary)}
                    className={`flex items-center gap-2 rounded-lg border px-2.5 py-2 text-left text-xs font-medium transition-colors cursor-pointer ${
                      active
                        ? "border-primary bg-primary-soft text-primary"
                        : "border-border bg-card text-foreground hover:bg-muted"
                    }`}
                  >
                    <span
                      className="flex h-4 w-4 shrink-0 items-center justify-center rounded-full text-white"
                      style={{ backgroundColor: preset.primary }}
                    >
                      {active ? <Check className="h-2.5 w-2.5" /> : null}
                    </span>
                    <span className="truncate">{preset.name}</span>
                  </button>
                );
              })}
            </div>

            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 items-end">
              <div className="space-y-1.5">
                <Label htmlFor="set-primary">Primary Color</Label>
                <div className="flex items-center gap-2">
                  <input
                    type="color"
                    disabled={!canEditColors}
                    value={normalizeBrandHex(primaryColor)}
                    onChange={(e) => previewColors(e.target.value.toUpperCase(), secondaryColor)}
                    className="h-10 w-12 shrink-0 cursor-pointer rounded-md border border-border bg-transparent p-0.5"
                  />
                  <Input
                    id="set-primary"
                    disabled={!canEditColors}
                    value={primaryColor}
                    onChange={(e) => previewColors(e.target.value.toUpperCase(), secondaryColor)}
                    className="font-mono uppercase"
                    maxLength={7}
                  />
                </div>
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="set-secondary">Secondary Accent</Label>
                <div className="flex items-center gap-2">
                  <input
                    type="color"
                    disabled={!canEditColors}
                    value={normalizeBrandHex(secondaryColor, DEFAULT_BRAND_SECONDARY)}
                    onChange={(e) => previewColors(primaryColor, e.target.value.toUpperCase())}
                    className="h-10 w-12 shrink-0 cursor-pointer rounded-md border border-border bg-transparent p-0.5"
                  />
                  <Input
                    id="set-secondary"
                    disabled={!canEditColors}
                    value={secondaryColor}
                    onChange={(e) => previewColors(primaryColor, e.target.value.toUpperCase())}
                    className="font-mono uppercase"
                    maxLength={7}
                  />
                </div>
              </div>

              <div>
                <Button
                  type="button"
                  disabled={!canEditColors || colorMut.isPending}
                  onClick={() => colorMut.mutate({})}
                  className="w-full gap-1.5"
                >
                  <Save className="h-4 w-4" />
                  {colorMut.isPending ? "Saving Colors..." : "Save Brand Colors"}
                </Button>
              </div>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* 4. Personal Profile & Password (always available) */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Your Profile</CardTitle>
          </CardHeader>
          <CardContent>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                profileMut.mutate();
              }}
              className="space-y-4"
            >
              <div className="space-y-1.5">
                <Label htmlFor="set-name">Full Name</Label>
                <Input id="set-name" value={fullName} onChange={(e) => setFullName(e.target.value)} />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="set-phone">Phone</Label>
                <Input id="set-phone" value={phone} onChange={(e) => setPhone(e.target.value)} />
              </div>
              <Button type="submit" disabled={profileMut.isPending} className="gap-1.5">
                <Save className="h-4 w-4" /> Save Profile
              </Button>
            </form>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Change Password</CardTitle>
          </CardHeader>
          <CardContent>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                passwordMut.mutate();
              }}
              className="space-y-4"
            >
              <div className="space-y-1.5">
                <Label htmlFor="set-cp">Current Password</Label>
                <Input
                  id="set-cp"
                  type="password"
                  required
                  value={currentPassword}
                  onChange={(e) => setCurrentPassword(e.target.value)}
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="set-np">New Password</Label>
                <Input
                  id="set-np"
                  type="password"
                  required
                  minLength={8}
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                />
              </div>
              <Button type="submit" disabled={passwordMut.isPending}>
                Update Password
              </Button>
            </form>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
