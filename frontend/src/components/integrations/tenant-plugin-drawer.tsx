"use client";

import { useEffect, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import {
  CheckCircle2,
  FlaskConical,
  Loader2,
  QrCode,
  RefreshCw,
  ShieldCheck,
  Trash2,
  Upload,
  XCircle,
} from "lucide-react";
import {
  integrationsApi,
  type TenantPluginItem,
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
import { PluginBrandIcon } from "@/components/integrations/plugin-brand-icon";
import { CopyableUrlBox, SecretInput } from "@/components/integrations/secret-input";

interface TenantPluginDrawerProps {
  plugin: TenantPluginItem | null;
  onClose: () => void;
}

export function TenantPluginDrawer({ plugin, onClose }: TenantPluginDrawerProps) {
  const queryClient = useQueryClient();
  const [isEnabled, setIsEnabled] = useState(false);
  const [isSandbox, setIsSandbox] = useState(true);
  const [publicConfig, setPublicConfig] = useState<Record<string, unknown>>({});
  const [secretInputs, setSecretInputs] = useState<Record<string, string>>({});
  const [testRecipient, setTestRecipient] = useState("");
  const [pathaoStores, setPathaoStores] = useState<
    Array<{ store_id: string; store_name: string }>
  >([]);
  const [testBanner, setTestBanner] = useState<{ ok: boolean; message: string } | null>(null);

  useEffect(() => {
    if (!plugin) return;
    setIsEnabled(plugin.config.is_enabled);
    setIsSandbox(plugin.config.is_sandbox);
    setPublicConfig(plugin.config.public_config ?? {});
    setSecretInputs({});
    setTestRecipient("");
    setPathaoStores([]);
    setTestBanner(
      plugin.config.last_test_status
        ? {
            ok: plugin.config.last_test_status === "success",
            message: plugin.config.last_test_message ?? "",
          }
        : null
    );
  }, [plugin]);

  const invalidate = () => {
    queryClient.invalidateQueries({ queryKey: queryKeys.integrations.tenantList });
    queryClient.invalidateQueries({ queryKey: queryKeys.tenant.paymentGateways });
    queryClient.invalidateQueries({ queryKey: queryKeys.ecommerce.config });
  };

  const saveMut = useMutation({
    mutationFn: () =>
      integrationsApi.updateTenantConfig(plugin!.slug, {
        is_enabled: isEnabled,
        is_sandbox: isSandbox,
        public_config: publicConfig,
        secrets: secretInputs,
      }),
    onSuccess: () => {
      toast.success(`${plugin?.name} settings saved securely.`);
      setSecretInputs({});
      invalidate();
    },
    onError: (err) =>
      toast.error(err instanceof ApiError ? err.message : "Failed to save settings."),
  });

  const testMut = useMutation({
    mutationFn: () =>
      integrationsApi.testTenantConfig(
        plugin!.slug,
        plugin!.slug === "gmail_smtp" && testRecipient
          ? { test_recipient: testRecipient }
          : {}
      ),
    onSuccess: (res) => {
      setTestBanner({ ok: true, message: res.message });
      if (Array.isArray(res.stores) && res.stores.length > 0) {
        setPathaoStores(res.stores);
      }
      toast.success(res.message);
      invalidate();
    },
    onError: (err) => {
      const msg = err instanceof ApiError ? err.message : "Connection test failed.";
      setTestBanner({ ok: false, message: msg });
      toast.error(msg);
      invalidate();
    },
  });

  const qrUploadMut = useMutation({
    mutationFn: (file: File) => integrationsApi.uploadBkashQr(file),
    onSuccess: () => {
      toast.success("bKash QR code uploaded.");
      invalidate();
    },
    onError: (err) =>
      toast.error(err instanceof ApiError ? err.message : "QR upload failed."),
  });

  const qrDeleteMut = useMutation({
    mutationFn: () => integrationsApi.deleteBkashQr(),
    onSuccess: () => {
      toast.success("bKash QR code removed.");
      invalidate();
    },
  });

  if (!plugin) return null;

  const canEdit = plugin.can_edit;
  const usePlatformGoogle =
    plugin.slug === "google_oauth" &&
    Boolean(publicConfig.use_platform_credentials ?? true);
  const usePlatformMeta =
    plugin.slug === "meta_oauth" &&
    Boolean(publicConfig.use_platform_credentials ?? true);

  return (
    <Dialog
      open={Boolean(plugin)}
      onClose={onClose}
      title={`Configure ${plugin.name}`}
      description={plugin.short_description}
      maxWidthClass="max-w-2xl"
    >
      <form
        onSubmit={(e) => {
          e.preventDefault();
          saveMut.mutate();
        }}
        className="space-y-4"
      >
        {/* Top status bar */}
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-border bg-surface-subtle/50 p-3.5">
          <div className="flex items-center gap-3">
            <PluginBrandIcon slug={plugin.slug} size="md" />
            <div>
              <p className="text-xs font-semibold text-foreground">
                Enable {plugin.name}
              </p>
              <p className="text-[11px] text-muted-foreground">
                Activate this integration for your workspace & storefront.
              </p>
            </div>
          </div>

          <div className="flex items-center gap-4">
            {plugin.supports_sandbox ? (
              <label className="flex items-center gap-2 text-xs font-medium text-foreground">
                <FlaskConical className="h-3.5 w-3.5 text-warning" />
                Sandbox
                <Switch
                  checked={isSandbox}
                  disabled={!canEdit}
                  onCheckedChange={setIsSandbox}
                />
              </label>
            ) : null}
            <Switch
              checked={isEnabled}
              disabled={!canEdit}
              onCheckedChange={setIsEnabled}
              aria-label={`Enable ${plugin.name}`}
            />
          </div>
        </div>

        {/* Google OAuth platform-managed notice */}
        {plugin.slug === "google_oauth" && usePlatformGoogle ? (
          <div
            className={`rounded-xl border p-3 text-xs ${
              plugin.platform_google_ready
                ? "border-success/30 bg-success/10 text-success"
                : "border-warning/35 bg-warning/10 text-warning"
            }`}
          >
            {plugin.platform_google_ready
              ? "Platform-managed Google OAuth is active and ready. Your subdomain and custom domains work automatically without extra Google Cloud setup."
              : "Platform Admin has not configured the centralized Google OAuth credentials yet. Contact support or switch off Platform-Managed mode below to use your own Google Cloud credentials."}
          </div>
        ) : null}

        {/* Meta OAuth platform-managed notice */}
        {plugin.slug === "meta_oauth" && usePlatformMeta ? (
          <div
            className={`rounded-xl border p-3 text-xs ${
              plugin.platform_meta_ready
                ? "border-success/30 bg-success/10 text-success"
                : "border-warning/35 bg-warning/10 text-warning"
            }`}
          >
            {plugin.platform_meta_ready
              ? "Platform-managed Meta OAuth is active and ready. Your storefront and staff logins work automatically via the platform Meta App."
              : "Platform Admin has not configured the centralized Meta App credentials yet. Contact support or switch off Platform-Managed mode below to use your own Meta App."}
          </div>
        ) : null}

        {/* Copyable Callback / Webhook URLs */}
        {((plugin.slug === "google_oauth" && !usePlatformGoogle) ||
          (plugin.slug === "meta_oauth" && !usePlatformMeta)) &&
        plugin.config.callback_url ? (
          <CopyableUrlBox
            label={`Tenant OAuth Callback URL (add to your ${plugin.slug === "meta_oauth" ? "Meta App Facebook Login" : "Google Cloud OAuth"} settings)`}
            url={plugin.config.callback_url}
          />
        ) : null}

        {plugin.supports_webhook && plugin.config.webhook_url ? (
          <CopyableUrlBox
            label={`${plugin.name} Webhook URL`}
            url={plugin.config.webhook_url}
          />
        ) : null}

        {/* Dynamic Fields */}
        <div className="grid gap-4 sm:grid-cols-2">
          {(plugin.tenant_fields ?? []).map((field) => {
            // Hide BYO client_id/secret or app_id/app_secret when using Platform-managed OAuth
            if (
              (plugin.slug === "google_oauth" &&
                usePlatformGoogle &&
                (field.key === "client_id" || field.key === "client_secret")) ||
              (plugin.slug === "meta_oauth" &&
                usePlatformMeta &&
                (field.key === "app_id" || field.key === "app_secret"))
            ) {
              return null;
            }

            if (field.field_type === "boolean") {
              const checked = Boolean(publicConfig[field.key] ?? field.default ?? false);
              return (
                <div
                  key={field.key}
                  className="flex items-center justify-between gap-3 rounded-xl border border-border p-3 sm:col-span-2"
                >
                  <div>
                    <p className="text-xs font-semibold text-foreground">{field.label}</p>
                    {field.help_text ? (
                      <p className="text-[11px] text-muted-foreground">{field.help_text}</p>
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
                  <Label htmlFor={`tf-${field.key}`} className="text-xs">
                    {field.label}
                    {field.required ? " *" : ""}
                  </Label>
                  <SecretInput
                    id={`tf-${field.key}`}
                    value={secretInputs[field.key] ?? ""}
                    onChange={(v) =>
                      setSecretInputs((prev) => ({ ...prev, [field.key]: v }))
                    }
                    placeholder={field.placeholder}
                    maskedHint={plugin.config.masked_secrets?.[field.key]}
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
                  <Label htmlFor={`tf-${field.key}`} className="text-xs">
                    {field.label}
                  </Label>
                  <Select
                    id={`tf-${field.key}`}
                    value={String(publicConfig[field.key] ?? field.default ?? "")}
                    onChange={(e) =>
                      setPublicConfig((prev) => ({ ...prev, [field.key]: e.target.value }))
                    }
                    disabled={!canEdit}
                  >
                    {field.options.map((opt) => (
                      <option key={opt.value} value={opt.value}>
                        {opt.label}
                      </option>
                    ))}
                  </Select>
                </div>
              );
            }

            if (field.field_type === "textarea") {
              return (
                <div key={field.key} className="space-y-1.5 sm:col-span-2">
                  <Label htmlFor={`tf-${field.key}`} className="text-xs">
                    {field.label}
                  </Label>
                  <Textarea
                    id={`tf-${field.key}`}
                    rows={3}
                    value={String(publicConfig[field.key] ?? field.default ?? "")}
                    onChange={(e) =>
                      setPublicConfig((prev) => ({ ...prev, [field.key]: e.target.value }))
                    }
                    placeholder={field.placeholder}
                    disabled={!canEdit}
                  />
                </div>
              );
            }

            // Pathao Store dropdown populated after Test Connection
            if (plugin.slug === "pathao_courier" && field.key === "store_id" && pathaoStores.length > 0) {
              return (
                <div key={field.key} className="space-y-1.5">
                  <Label htmlFor="tf-store_id" className="text-xs">
                    {field.label}
                  </Label>
                  <Select
                    id="tf-store_id"
                    value={String(publicConfig.store_id ?? "")}
                    onChange={(e) =>
                      setPublicConfig((prev) => ({ ...prev, store_id: e.target.value }))
                    }
                    disabled={!canEdit}
                  >
                    <option value="">Select Pathao Store...</option>
                    {pathaoStores.map((st) => (
                      <option key={st.store_id} value={st.store_id}>
                        {st.store_name} (#{st.store_id})
                      </option>
                    ))}
                  </Select>
                </div>
              );
            }

            return (
              <div key={field.key} className="space-y-1.5">
                <Label htmlFor={`tf-${field.key}`} className="text-xs">
                  {field.label}
                  {field.required ? " *" : ""}
                </Label>
                <Input
                  id={`tf-${field.key}`}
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
                    setPublicConfig((prev) => ({ ...prev, [field.key]: e.target.value }))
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

        {/* bKash Personal QR Upload & Live Checkout Preview */}
        {plugin.supports_qr_upload ? (
          <div className="grid gap-3 rounded-xl border border-border bg-surface-subtle/35 p-3.5 sm:grid-cols-2">
            <div className="space-y-2">
              <p className="flex items-center gap-1.5 text-xs font-semibold text-foreground">
                <QrCode className="h-3.5 w-3.5 text-pink-600" /> bKash QR Code (Optional)
              </p>
              {plugin.config.qr_image?.url ? (
                <div className="flex items-center gap-3">
                  <img
                    src={plugin.config.qr_image.url}
                    alt="bKash QR"
                    className="h-20 w-20 rounded-lg border border-border bg-white object-contain p-1"
                  />
                  {canEdit ? (
                    <Button
                      type="button"
                      size="sm"
                      variant="outline"
                      onClick={() => qrDeleteMut.mutate()}
                      disabled={qrDeleteMut.isPending}
                      className="gap-1 text-xs text-destructive"
                    >
                      <Trash2 className="h-3 w-3" /> Remove
                    </Button>
                  ) : null}
                </div>
              ) : (
                <p className="text-[11px] text-muted-foreground">
                  Upload your bKash QR image so customers can scan directly at checkout.
                </p>
              )}
              {canEdit ? (
                <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-md border border-border bg-card px-2.5 py-1.5 text-xs font-medium hover:bg-surface-subtle">
                  <Upload className="h-3.5 w-3.5" />
                  {qrUploadMut.isPending ? "Uploading..." : "Upload QR Image"}
                  <input
                    type="file"
                    accept="image/*"
                    className="hidden"
                    onChange={(e) => {
                      const f = e.target.files?.[0];
                      if (f) qrUploadMut.mutate(f);
                    }}
                  />
                </label>
              ) : null}
            </div>

            <div className="rounded-lg border border-pink-500/25 bg-card p-3 text-xs space-y-1">
              <p className="text-[10px] font-semibold uppercase tracking-wider text-pink-600 dark:text-pink-400">
                Checkout Preview
              </p>
              <p className="font-semibold text-foreground">
                bKash {String(publicConfig.account_type ?? "personal") === "agent" ? "Agent" : "Personal"}:{" "}
                <span className="font-mono">
                  {String(publicConfig.phone_number || "017XXXXXXXX")}
                </span>
              </p>
              {Number(publicConfig.extra_charge_percent ?? 0) > 0 ? (
                <p className="text-[11px] text-warning">
                  +{String(publicConfig.extra_charge_percent)}% cash-out fee added at checkout
                </p>
              ) : null}
              <p className="text-[11px] text-muted-foreground line-clamp-2">
                {String(
                  publicConfig.instructions ||
                    "Send money via bKash app and enter your Sender Number & TrxID."
                )}
              </p>
            </div>
          </div>
        ) : null}

        {/* Gmail SMTP Test Email Recipient */}
        {plugin.slug === "gmail_smtp" ? (
          <div className="rounded-xl border border-border bg-surface-subtle/40 p-3 space-y-1.5">
            <Label htmlFor="tf-test-email" className="text-xs">
              Send Test Email To (optional)
            </Label>
            <Input
              id="tf-test-email"
              type="email"
              value={testRecipient}
              onChange={(e) => setTestRecipient(e.target.value)}
              placeholder="you@yourstore.com (leave blank to verify SMTP auth only)"
              disabled={!canEdit}
            />
          </div>
        ) : null}

        {/* Setup checklist */}
        {(plugin.setup_steps ?? []).length > 0 ? (
          <details className="rounded-xl border border-border bg-surface-subtle/30 px-3.5 py-2.5 text-xs">
            <summary className="flex cursor-pointer items-center gap-1.5 font-medium text-foreground">
              <ShieldCheck className="h-3.5 w-3.5 text-primary" /> Quick Setup Checklist
            </summary>
            <ol className="mt-2 space-y-1.5 pl-4 text-muted-foreground list-decimal">
              {(plugin.setup_steps ?? []).map((s, i) => (
                <li key={i}>{s}</li>
              ))}
            </ol>
          </details>
        ) : null}

        {/* Test result banner */}
        {testBanner && testBanner.message ? (
          <div
            className={`flex items-start gap-2 rounded-xl border p-3 text-xs ${
              testBanner.ok
                ? "border-success/35 bg-success/10 text-success"
                : "border-destructive/35 bg-destructive/10 text-destructive"
            }`}
          >
            {testBanner.ok ? (
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />
            ) : (
              <XCircle className="mt-0.5 h-4 w-4 shrink-0" />
            )}
            <p>{testBanner.message}</p>
          </div>
        ) : null}

        {/* Actions */}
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
            {plugin.slug === "pathao_courier"
              ? "Test & Fetch Stores"
              : plugin.slug === "gmail_smtp" && testRecipient
                ? "Send Test Email"
                : "Test Connection"}
          </Button>
          <div className="flex items-center gap-2">
            <Button type="button" variant="ghost" onClick={onClose}>
              Cancel
            </Button>
            <Button type="submit" disabled={!canEdit || saveMut.isPending}>
              {saveMut.isPending ? "Saving..." : "Save Configuration"}
            </Button>
          </div>
        </div>
      </form>
    </Dialog>
  );
}
