"use client";

import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import {
  CheckCircle2,
  FlaskConical,
  KeyRound,
  Layers,
  Loader2,
  RefreshCw,
  Search,
  ShieldCheck,
  Sparkles,
  Trash2,
  Upload,
  XCircle,
} from "lucide-react";
import {
  integrationsApi,
  type PlatformPluginDetail,
  type PluginSlug,
} from "@/lib/api/modules/integrations.api";
import { queryKeys } from "@/lib/api/query-keys";
import { ApiError } from "@/lib/api/errors";
import { Dialog } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import { Textarea } from "@/components/ui/textarea";
import { Skeleton } from "@/components/ui/skeleton";
import { PluginBrandIcon } from "@/components/integrations/plugin-brand-icon";
import { CopyableUrlBox, SecretInput } from "@/components/integrations/secret-input";
import { PluginModeBadge } from "@/components/integrations/plugin-status-badge";

interface PlatformPluginDrawerProps {
  slug: PluginSlug | null;
  canEdit: boolean;
  onClose: () => void;
}

type DrawerTab = "access" | "credentials" | "guide";

export function PlatformPluginDrawer({ slug, canEdit, onClose }: PlatformPluginDrawerProps) {
  const queryClient = useQueryClient();
  const [tab, setTab] = useState<DrawerTab>("access");
  const [tenantSearch, setTenantSearch] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [cascadeMetaChildren, setCascadeMetaChildren] = useState(true);

  // Platform credentials form state
  const [isEnabled, setIsEnabled] = useState(false);
  const [isSandbox, setIsSandbox] = useState(true);
  const [publicConfig, setPublicConfig] = useState<Record<string, unknown>>({});
  const [secretInputs, setSecretInputs] = useState<Record<string, string>>({});
  const [testRecipient, setTestRecipient] = useState("");
  const [lastTestBanner, setLastTestBanner] = useState<{
    ok: boolean;
    message: string;
  } | null>(null);

  useEffect(() => {
    const t = setTimeout(() => setDebouncedSearch(tenantSearch.trim()), 250);
    return () => clearTimeout(t);
  }, [tenantSearch]);

  const { data: detail, isLoading } = useQuery({
    queryKey: queryKeys.platform.integrationDetail(slug ?? "", debouncedSearch),
    queryFn: () => integrationsApi.getPlatformDetail(slug!, debouncedSearch),
    enabled: Boolean(slug),
  });

  useEffect(() => {
    setTab("access");
    setLastTestBanner(null);
    setSecretInputs({});
    setTestRecipient("");
  }, [slug]);

  useEffect(() => {
    const pcfg = detail?.platform_config;
    if (!pcfg) return;
    setIsEnabled(Boolean(pcfg.is_enabled));
    setIsSandbox(Boolean(pcfg.is_sandbox));
    setPublicConfig(pcfg.public_config ?? {});
    setSecretInputs({});
  }, [detail?.slug, detail?.platform_config]);

  const invalidateAll = () => {
    queryClient.invalidateQueries({ queryKey: queryKeys.platform.integrations });
    if (slug) {
      queryClient.invalidateQueries({
        queryKey: ["platform", "integrations", slug],
      });
    }
  };

  const accessMut = useMutation({
    mutationFn: (body: Parameters<typeof integrationsApi.updatePlatformAccess>[1]) =>
      integrationsApi.updatePlatformAccess(slug!, {
        ...body,
        ...(slug === "meta_suite" ? { cascade_children: cascadeMetaChildren } : {}),
      }),
    onSuccess: () => {
      toast.success("Access hierarchy updated.");
      invalidateAll();
    },
    onError: (err) =>
      toast.error(err instanceof ApiError ? err.message : "Failed to update plugin access."),
  });

  const configMut = useMutation({
    mutationFn: () =>
      integrationsApi.updatePlatformConfig(slug!, {
        is_enabled: isEnabled,
        is_sandbox: isSandbox,
        public_config: publicConfig,
        secrets: secretInputs,
      }),
    onSuccess: () => {
      toast.success("Platform credentials saved securely.");
      setSecretInputs({});
      invalidateAll();
    },
    onError: (err) =>
      toast.error(err instanceof ApiError ? err.message : "Failed to save credentials."),
  });

  const testMut = useMutation({
    mutationFn: () =>
      integrationsApi.testPlatformConfig(
        slug!,
        slug === "gmail_smtp" && testRecipient ? { test_recipient: testRecipient } : {}
      ),
    onSuccess: (res) => {
      setLastTestBanner({ ok: true, message: res.message });
      toast.success(res.message);
      invalidateAll();
    },
    onError: (err) => {
      const msg = err instanceof ApiError ? err.message : "Connection test failed.";
      setLastTestBanner({ ok: false, message: msg });
      toast.error(msg);
      invalidateAll();
    },
  });

  const qrUploadMut = useMutation({
    mutationFn: (file: File) => integrationsApi.uploadPlatformBkashQr(file),
    onSuccess: () => {
      toast.success("Platform bKash QR image uploaded.");
      invalidateAll();
    },
    onError: (err) =>
      toast.error(err instanceof ApiError ? err.message : "Failed to upload QR image."),
  });

  const qrDeleteMut = useMutation({
    mutationFn: () => integrationsApi.deletePlatformBkashQr(),
    onSuccess: () => {
      toast.success("Platform bKash QR image removed.");
      invalidateAll();
    },
    onError: (err) =>
      toast.error(err instanceof ApiError ? err.message : "Failed to remove QR image."),
  });

  function togglePackage(pkgId: string, current: PlatformPluginDetail) {
    const pkgs = current.packages ?? [];
    const currentIds = pkgs.filter((p) => p.included).map((p) => p.id);
    const nextIds = currentIds.includes(pkgId)
      ? currentIds.filter((id) => id !== pkgId)
      : [...currentIds, pkgId];
    accessMut.mutate({ package_ids: nextIds });
  }

  return (
    <Dialog
      open={Boolean(slug)}
      onClose={onClose}
      title={detail ? detail.name : "Manage Integration"}
      description={detail?.short_description}
      maxWidthClass="max-w-3xl"
    >
      {isLoading || !detail ? (
        <div className="space-y-3 py-4">
          <Skeleton className="h-12 w-full" />
          <Skeleton className="h-40 w-full" />
        </div>
      ) : (
        <div className="space-y-5">
          {/* Header summary bar */}
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-border bg-surface-subtle/50 p-3.5">
            <div className="flex items-center gap-3">
              <PluginBrandIcon slug={detail.slug} size="md" />
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-sm font-semibold text-foreground">{detail.name}</span>
                  <code className="rounded bg-background px-1.5 py-0.5 font-mono text-[11px] text-muted-foreground border border-border">
                    {detail.feature_key}
                  </code>
                  {detail.platform_config ? (
                    <PluginModeBadge
                      isSandbox={detail.platform_config.is_sandbox}
                      supportsSandbox={detail.supports_sandbox}
                    />
                  ) : null}
                </div>
                <p className="mt-0.5 text-xs text-muted-foreground">{detail.description}</p>
              </div>
            </div>
          </div>

          {/* Tabs */}
          <div className="flex flex-wrap gap-1.5 border-b border-border pb-2.5">
            {(
              [
                { id: "access", label: "Access & Hierarchy", icon: Layers, show: true },
                {
                  id: "credentials",
                  label: "Platform Credentials",
                  icon: KeyRound,
                  show: detail.supports_platform_config,
                },
                { id: "guide", label: "Setup Guide", icon: Sparkles, show: true },
              ] as const
            )
              .filter((t) => t.show)
              .map((t) => {
                const Icon = t.icon;
                const active = tab === t.id;
                return (
                  <button
                    key={t.id}
                    type="button"
                    onClick={() => setTab(t.id)}
                    className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition-colors ${
                      active
                        ? "bg-primary text-primary-foreground"
                        : "bg-surface-subtle text-muted-foreground hover:text-foreground"
                    }`}
                  >
                    <Icon className="h-3.5 w-3.5" />
                    {t.label}
                  </button>
                );
              })}
          </div>

          {/* TAB 1: ACCESS & HIERARCHY */}
          {tab === "access" ? (
            <div className="space-y-5">
              {detail.slug === "meta_suite" ? (
                <div className="flex items-center justify-between gap-4 rounded-xl border border-primary/30 bg-primary-soft/20 p-3.5">
                  <div>
                    <p className="text-xs font-semibold text-foreground">
                      Cascade Changes to All 4 Meta Channels Together
                    </p>
                    <p className="mt-0.5 text-[11px] text-muted-foreground">
                      When ON, toggling Global, Plan, or Tenant access on Meta Business Suite also updates Facebook Page, Instagram, Threads, and WhatsApp in one click. Turn OFF to govern only the suite switch while configuring channels separately.
                    </p>
                  </div>
                  <Switch
                    checked={cascadeMetaChildren}
                    onCheckedChange={setCascadeMetaChildren}
                    aria-label="Cascade access changes to all 4 Meta channels"
                  />
                </div>
              ) : null}

              {/* Layer 1: Global Switch */}
              <div className="flex items-center justify-between gap-4 rounded-xl border border-border bg-card p-4">
                <div>
                  <p className="text-sm font-semibold text-foreground">
                    Layer 1 · Global Plugin Availability
                  </p>
                  <p className="mt-0.5 text-xs text-muted-foreground">
                    Master kill-switch across all tenants. When disabled, this plugin is hidden
                    everywhere and all tenant API calls fail closed with HTTP 403.
                  </p>
                </div>
                <Switch
                  checked={detail.global_enabled}
                  disabled={!canEdit || accessMut.isPending}
                  onCheckedChange={(checked) =>
                    accessMut.mutate({ global_enabled: checked })
                  }
                  aria-label="Global plugin availability"
                />
              </div>

              {/* Layer 2: Subscription Packages */}
              <div className="space-y-2.5">
                <div>
                  <p className="text-sm font-semibold text-foreground">
                    Layer 2 · Subscription Plan Entitlements
                  </p>
                  <p className="text-xs text-muted-foreground">
                    Select which subscription tiers include this plugin by default.
                  </p>
                </div>
                <div className="grid gap-2.5 sm:grid-cols-3">
                  {(detail.packages ?? []).map((pkg) => (
                    <label
                      key={pkg.id}
                      className={`flex cursor-pointer items-center justify-between rounded-xl border p-3 text-xs transition-colors ${
                        pkg.included
                          ? "border-primary/40 bg-primary-soft/25"
                          : "border-border bg-card hover:bg-surface-subtle/40"
                      }`}
                    >
                      <div>
                        <p className="font-semibold text-foreground">{pkg.name}</p>
                        <p className="text-[11px] text-muted-foreground">{pkg.slug}</p>
                      </div>
                      <Switch
                        checked={pkg.included}
                        disabled={!canEdit || accessMut.isPending}
                        onCheckedChange={() => togglePackage(pkg.id, detail)}
                      />
                    </label>
                  ))}
                </div>
              </div>

              {/* Layer 3: Per-Tenant Overrides */}
              <div className="space-y-2.5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <p className="text-sm font-semibold text-foreground">
                      Layer 3 · Per-Tenant Access Overrides
                    </p>
                    <p className="text-xs text-muted-foreground">
                      Grant or revoke this plugin for individual tenants regardless of their plan.
                    </p>
                  </div>
                  <div className="relative w-56">
                    <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-muted-foreground" />
                    <Input
                      value={tenantSearch}
                      onChange={(e) => setTenantSearch(e.target.value)}
                      placeholder="Filter tenants..."
                      className="h-8 pl-8 text-xs"
                    />
                  </div>
                </div>

                <div className="max-h-64 overflow-y-auto rounded-xl border border-border">
                  {(detail.tenants ?? []).length === 0 ? (
                    <p className="py-8 text-center text-xs text-muted-foreground">
                      No matching tenants found.
                    </p>
                  ) : (
                    <div className="divide-y divide-border">
                      {(detail.tenants ?? []).map((t) => (
                        <div
                          key={t.id}
                          className="flex flex-wrap items-center justify-between gap-3 px-3.5 py-2.5 text-xs"
                        >
                          <div className="min-w-0">
                            <div className="flex items-center gap-2">
                              <span className="font-semibold text-foreground truncate">
                                {t.name}
                              </span>
                              <span className="rounded bg-surface-subtle px-1.5 py-0.5 text-[10px] font-medium text-muted-foreground">
                                {t.plan_name}
                              </span>
                              <span
                                className={`inline-flex items-center gap-1 rounded px-1.5 py-0.5 text-[10px] font-medium ${
                                  t.effective_enabled
                                    ? "bg-success/10 text-success"
                                    : "bg-muted text-muted-foreground"
                                }`}
                              >
                                {t.effective_enabled ? "Effective: ON" : "Effective: OFF"}
                              </span>
                            </div>
                            <p className="font-mono text-[11px] text-muted-foreground">
                              {t.slug}
                            </p>
                          </div>

                          <div className="inline-flex rounded-lg border border-border bg-surface-subtle p-0.5">
                            {(["inherit", "enable", "disable"] as const).map((mode) => {
                              const selected = t.override === mode;
                              return (
                                <button
                                  key={mode}
                                  type="button"
                                  disabled={!canEdit || accessMut.isPending}
                                  onClick={() =>
                                    accessMut.mutate({
                                      tenant_overrides: { [t.id]: mode },
                                    })
                                  }
                                  className={`rounded-md px-2.5 py-1 text-[11px] font-medium capitalize transition-colors ${
                                    selected
                                      ? mode === "enable"
                                        ? "bg-success text-white"
                                        : mode === "disable"
                                          ? "bg-destructive text-white"
                                          : "bg-card text-foreground shadow-xs"
                                      : "text-muted-foreground hover:text-foreground"
                                  }`}
                                >
                                  {mode}
                                </button>
                              );
                            })}
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            </div>
          ) : null}

          {/* TAB 2: PLATFORM CREDENTIALS */}
          {tab === "credentials" && detail.supports_platform_config ? (
            <form
              onSubmit={(e) => {
                e.preventDefault();
                configMut.mutate();
              }}
              className="space-y-4"
            >
              <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-border bg-surface-subtle/40 p-3.5">
                <div className="flex items-center gap-3">
                  <Switch
                    checked={isEnabled}
                    disabled={!canEdit}
                    onCheckedChange={setIsEnabled}
                    aria-label="Enable platform configuration"
                  />
                  <div>
                    <p className="text-xs font-semibold text-foreground">
                      Platform Service Active
                    </p>
                    <p className="text-[11px] text-muted-foreground">
                      Enable platform-level credentials for SuperMart apex / default fallback.
                    </p>
                  </div>
                </div>

                {detail.supports_sandbox ? (
                  <div className="flex items-center gap-2">
                    <FlaskConical className="h-3.5 w-3.5 text-warning" />
                    <span className="text-xs font-medium text-foreground">Sandbox Mode</span>
                    <Switch
                      checked={isSandbox}
                      disabled={!canEdit}
                      onCheckedChange={setIsSandbox}
                      aria-label="Sandbox mode"
                    />
                  </div>
                ) : null}
              </div>

              {detail.callback_url ? (
                <CopyableUrlBox
                  label={
                    detail.slug === "google_oauth"
                      ? "Authorized OAuth Redirect URI (add to Google Cloud Console)"
                      : "Authorized OAuth Redirect URI (add to Meta Developers)"
                  }
                  url={detail.callback_url}
                />
              ) : null}

              {detail.meta_login_callback_url ? (
                <CopyableUrlBox
                  label="Facebook / Meta Login OAuth Callback URL"
                  url={detail.meta_login_callback_url}
                />
              ) : null}

              {detail.threads_callback_url ? (
                <CopyableUrlBox
                  label="Threads API OAuth Callback URL"
                  url={detail.threads_callback_url}
                />
              ) : null}

              {detail.data_deletion_url ? (
                <CopyableUrlBox
                  label="Meta Data Deletion Callback URL (for Meta App Review)"
                  url={detail.data_deletion_url}
                />
              ) : null}

              {detail.supports_webhook &&
              (detail.webhook_url || detail.platform_config?.webhook_url) ? (
                <CopyableUrlBox
                  label={`${detail.name} Platform Webhook URL`}
                  url={detail.webhook_url || detail.platform_config?.webhook_url || ""}
                />
              ) : null}

              <div className="grid gap-4 sm:grid-cols-2">
                {(detail.platform_fields ?? []).map((field) => {
                  if (field.field_type === "boolean") {
                    const checked = Boolean(
                      publicConfig[field.key] ?? field.default ?? false
                    );
                    return (
                      <div
                        key={field.key}
                        className="flex items-center justify-between gap-3 rounded-xl border border-border p-3 sm:col-span-2"
                      >
                        <div>
                          <p className="text-xs font-semibold text-foreground">{field.label}</p>
                          {field.help_text ? (
                            <p className="text-[11px] text-muted-foreground">
                              {field.help_text}
                            </p>
                          ) : null}
                        </div>
                        <Switch
                          checked={checked}
                          disabled={!canEdit}
                          onCheckedChange={(v) =>
                            setPublicConfig((prev) => ({ ...prev, [field.key]: v }))
                          }
                        />
                      </div>
                    );
                  }

                  if (field.secret) {
                    return (
                      <div key={field.key} className="space-y-1.5">
                        <Label htmlFor={`pf-${field.key}`} className="text-xs">
                          {field.label}
                          {field.required ? " *" : ""}
                        </Label>
                        <SecretInput
                          id={`pf-${field.key}`}
                          value={secretInputs[field.key] ?? ""}
                          onChange={(val) =>
                            setSecretInputs((prev) => ({ ...prev, [field.key]: val }))
                          }
                          placeholder={field.placeholder}
                          maskedHint={detail.platform_config?.masked_secrets?.[field.key]}
                          disabled={!canEdit}
                        />
                        {field.help_text ? (
                          <p className="text-[11px] text-muted-foreground">{field.help_text}</p>
                        ) : null}
                      </div>
                    );
                  }

                  if (field.field_type === "select" && field.options) {
                    return (
                      <div key={field.key} className="space-y-1.5">
                        <Label htmlFor={`pf-${field.key}`} className="text-xs">
                          {field.label}
                          {field.required ? " *" : ""}
                        </Label>
                        <Select
                          id={`pf-${field.key}`}
                          value={String(publicConfig[field.key] ?? field.default ?? "")}
                          onChange={(e) =>
                            setPublicConfig((prev) => ({
                              ...prev,
                              [field.key]: e.target.value,
                            }))
                          }
                          disabled={!canEdit}
                        >
                          {field.options.map((opt) => (
                            <option key={opt.value} value={opt.value}>
                              {opt.label}
                            </option>
                          ))}
                        </Select>
                        {field.help_text ? (
                          <p className="text-[11px] text-muted-foreground">{field.help_text}</p>
                        ) : null}
                      </div>
                    );
                  }

                  if (field.field_type === "textarea") {
                    return (
                      <div key={field.key} className="space-y-1.5 sm:col-span-2">
                        <Label htmlFor={`pf-${field.key}`} className="text-xs">
                          {field.label}
                        </Label>
                        <Textarea
                          id={`pf-${field.key}`}
                          rows={3}
                          value={String(publicConfig[field.key] ?? field.default ?? "")}
                          onChange={(e) =>
                            setPublicConfig((prev) => ({
                              ...prev,
                              [field.key]: e.target.value,
                            }))
                          }
                          placeholder={field.placeholder}
                          disabled={!canEdit}
                        />
                        {field.help_text ? (
                          <p className="text-[11px] text-muted-foreground">{field.help_text}</p>
                        ) : null}
                      </div>
                    );
                  }

                  return (
                    <div key={field.key} className="space-y-1.5">
                      <Label htmlFor={`pf-${field.key}`} className="text-xs">
                        {field.label}
                        {field.required ? " *" : ""}
                      </Label>
                      <Input
                        id={`pf-${field.key}`}
                        type={
                          field.field_type === "email"
                            ? "email"
                            : field.field_type === "number"
                              ? "number"
                              : "text"
                        }
                        step={field.field_type === "number" ? "0.01" : undefined}
                        value={String(publicConfig[field.key] ?? field.default ?? "")}
                        onChange={(e) =>
                          setPublicConfig((prev) => ({
                            ...prev,
                            [field.key]: e.target.value,
                          }))
                        }
                        placeholder={field.placeholder}
                        disabled={!canEdit}
                      />
                      {field.help_text ? (
                        <p className="text-[11px] text-muted-foreground">{field.help_text}</p>
                      ) : null}
                    </div>
                  );
                })}
              </div>

              {detail.supports_qr_upload ? (
                <div className="rounded-xl border border-border bg-surface-subtle/40 p-4 space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <p className="text-xs font-semibold text-foreground">
                        Platform bKash QR Code (optional)
                      </p>
                      <p className="text-[11px] text-muted-foreground">
                        Displayed to tenants during SaaS subscription checkout for quick scanning.
                      </p>
                    </div>
                    <div className="flex items-center gap-2">
                      <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-border bg-background px-3 py-1.5 text-xs font-medium text-foreground hover:bg-surface-subtle">
                        <Upload className="h-3.5 w-3.5" />
                        {qrUploadMut.isPending ? "Uploading..." : "Upload QR"}
                        <input
                          type="file"
                          accept="image/png,image/jpeg,image/webp"
                          className="hidden"
                          disabled={!canEdit || qrUploadMut.isPending}
                          onChange={(e) => {
                            const f = e.target.files?.[0];
                            if (f) qrUploadMut.mutate(f);
                            e.currentTarget.value = "";
                          }}
                        />
                      </label>
                      {detail.platform_config?.qr_image?.url ? (
                        <Button
                          type="button"
                          size="sm"
                          variant="ghost"
                          disabled={!canEdit || qrDeleteMut.isPending}
                          onClick={() => qrDeleteMut.mutate()}
                          className="text-destructive hover:text-destructive"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </Button>
                      ) : null}
                    </div>
                  </div>
                  {detail.platform_config?.qr_image?.url ? (
                    // eslint-disable-next-line @next/next/no-img-element
                    <img
                      src={detail.platform_config.qr_image.url}
                      alt="Platform bKash QR Code"
                      className="h-28 w-28 rounded-lg border border-border bg-white p-1.5 object-contain"
                    />
                  ) : null}
                </div>
              ) : null}

              {detail.slug === "gmail_smtp" ? (
                <div className="rounded-xl border border-border bg-surface-subtle/40 p-3 space-y-1.5">
                  <Label htmlFor="pf-test-recipient" className="text-xs">
                    Optional Test Email Recipient
                  </Label>
                  <Input
                    id="pf-test-recipient"
                    type="email"
                    value={testRecipient}
                    onChange={(e) => setTestRecipient(e.target.value)}
                    placeholder="you@example.com (leave blank to test SMTP login only)"
                  />
                </div>
              ) : null}

              {lastTestBanner ? (
                <div
                  className={`flex items-start gap-2 rounded-xl border p-3 text-xs ${
                    lastTestBanner.ok
                      ? "border-success/35 bg-success/10 text-success"
                      : "border-destructive/35 bg-destructive/10 text-destructive"
                  }`}
                >
                  {lastTestBanner.ok ? (
                    <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />
                  ) : (
                    <XCircle className="mt-0.5 h-4 w-4 shrink-0" />
                  )}
                  <p>{lastTestBanner.message}</p>
                </div>
              ) : null}

              <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border pt-4">
                <Button
                  type="button"
                  variant="outline"
                  disabled={!canEdit || testMut.isPending}
                  onClick={() => testMut.mutate()}
                  className="gap-1.5"
                >
                  {testMut.isPending ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  ) : (
                    <RefreshCw className="h-3.5 w-3.5" />
                  )}
                  Test Connection
                </Button>
                <div className="flex items-center gap-2">
                  <Button type="button" variant="ghost" onClick={onClose}>
                    Close
                  </Button>
                  <Button type="submit" disabled={!canEdit || configMut.isPending}>
                    {configMut.isPending ? "Saving..." : "Save Credentials"}
                  </Button>
                </div>
              </div>
            </form>
          ) : null}

          {/* TAB 3: SETUP GUIDE */}
          {tab === "guide" ? (
            <div className="space-y-4">
              {detail.callback_url ? (
                <CopyableUrlBox
                  label="Platform OAuth Callback URL"
                  url={detail.callback_url}
                />
              ) : null}
              {detail.supports_webhook &&
              (detail.webhook_url || detail.platform_config?.webhook_url) ? (
                <CopyableUrlBox
                  label={`${detail.name} Platform Webhook URL`}
                  url={detail.webhook_url || detail.platform_config?.webhook_url || ""}
                />
              ) : null}
              <div className="rounded-xl border border-border bg-card p-4">
                <p className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                  <ShieldCheck className="h-4 w-4 text-primary" /> Integration Checklist
                </p>
                <ol className="mt-3 space-y-2.5 text-sm text-foreground">
                  {(detail.setup_steps ?? []).map((step, i) => (
                    <li key={i} className="flex items-start gap-2.5">
                      <span className="inline-flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-primary/10 font-mono text-[11px] font-semibold text-primary">
                        {i + 1}
                      </span>
                      <span className="text-xs leading-relaxed text-foreground-secondary">
                        {step}
                      </span>
                    </li>
                  ))}
                </ol>
              </div>
            </div>
          ) : null}
        </div>
      )}
    </Dialog>
  );
}
