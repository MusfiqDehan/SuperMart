"use client";

import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { CheckCircle2, KeyRound, Link2, Loader2, Sparkles } from "lucide-react";
import {
  metaApi,
  type MetaSocialChannelSlug,
} from "@/lib/api/modules/meta.api";
import { queryKeys } from "@/lib/api/query-keys";
import { ApiError } from "@/lib/api/errors";
import { sanitizeExternalUrl } from "@/lib/security/sanitize-url";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { PluginBrandIcon } from "@/components/integrations/plugin-brand-icon";
import { SecretInput } from "@/components/integrations/secret-input";

const CHANNEL_META: Record<
  MetaSocialChannelSlug,
  {
    name: string;
    oauthLabel: string;
    description: string;
    primaryIdField: string;
    primaryIdLabel: string;
    primaryIdPlaceholder: string;
    tokenField: string;
    tokenLabel: string;
    extraField?: { key: string; label: string; placeholder: string; required?: boolean };
    extraField2?: { key: string; label: string; placeholder: string };
  }
> = {
  facebook_page: {
    name: "Facebook Page",
    oauthLabel: "Connect with Facebook",
    description:
      "Authorize with Meta to select your Facebook Page in one click, or paste a Page ID & Page Access Token for quick sandbox testing.",
    primaryIdField: "page_id",
    primaryIdLabel: "Facebook Page ID",
    primaryIdPlaceholder: "100123456789012",
    tokenField: "page_access_token",
    tokenLabel: "Page Access Token",
  },
  instagram: {
    name: "Instagram Business",
    oauthLabel: "Connect Instagram via Meta",
    description:
      "Discover your Instagram Professional account linked to your Facebook Page in one click, or connect with a manual IG Account ID & token.",
    primaryIdField: "ig_account_id",
    primaryIdLabel: "Instagram Business Account ID",
    primaryIdPlaceholder: "178414...",
    tokenField: "access_token",
    tokenLabel: "Instagram / Page Access Token",
    extraField: {
      key: "linked_page_id",
      label: "Linked Facebook Page ID (optional)",
      placeholder: "100123456789012",
    },
  },
  threads: {
    name: "Threads",
    oauthLabel: "Connect with Threads",
    description:
      "Authorize your Threads profile via Meta Threads OAuth, or connect using a Threads User ID & Access Token.",
    primaryIdField: "threads_user_id",
    primaryIdLabel: "Threads User ID",
    primaryIdPlaceholder: "me or 1234567890",
    tokenField: "threads_access_token",
    tokenLabel: "Threads Access Token",
  },
  whatsapp: {
    name: "WhatsApp Business",
    oauthLabel: "Connect WhatsApp via Meta",
    description:
      "Link your WhatsApp Business Cloud API account via Meta OAuth or enter your WABA ID, Phone Number ID & System User Token directly.",
    primaryIdField: "phone_number_id",
    primaryIdLabel: "Phone Number ID",
    primaryIdPlaceholder: "101234567890123",
    tokenField: "access_token",
    tokenLabel: "Permanent Cloud API Access Token",
    extraField: {
      key: "waba_id",
      label: "WhatsApp Business Account (WABA) ID",
      placeholder: "109876543210987",
      required: true,
    },
    extraField2: {
      key: "display_phone_number",
      label: "Display Phone Number (for wa.me link)",
      placeholder: "+8801712345678",
    },
  },
};

export function MetaConnectPanel({
  channel,
  oauthAvailable,
  handoffToken,
  canEdit,
  onConnected,
}: {
  channel: MetaSocialChannelSlug;
  oauthAvailable: boolean;
  handoffToken?: string | null;
  canEdit: boolean;
  onConnected?: () => void;
}) {
  const queryClient = useQueryClient();
  const cfg = CHANNEL_META[channel];
  const [mode, setMode] = useState<"oauth" | "manual">(oauthAvailable ? "oauth" : "manual");
  const [primaryId, setPrimaryId] = useState("");
  const [token, setToken] = useState("");
  const [extraVal, setExtraVal] = useState("");
  const [extraVal2, setExtraVal2] = useState("");
  const [pickerOpen, setPickerOpen] = useState(Boolean(handoffToken));

  useEffect(() => {
    if (handoffToken) setPickerOpen(true);
  }, [handoffToken]);

  const { data: handoffAccounts, isLoading: loadingAccounts } = useQuery({
    queryKey: ["meta", "handoff", channel, handoffToken],
    queryFn: () => metaApi.listOAuthAccounts(channel, handoffToken!),
    enabled: Boolean(handoffToken && pickerOpen),
    retry: false,
  });

  const startOAuthMut = useMutation({
    mutationFn: () => metaApi.startOAuth(channel),
    onSuccess: (res) => {
      const safeAuthUrl = sanitizeExternalUrl(res.auth_url);
      if (safeAuthUrl) {
        window.location.href = safeAuthUrl;
      }
    },
    onError: (err) =>
      toast.error(err instanceof ApiError ? err.message : "Could not start Meta OAuth."),
  });

  const connectMut = useMutation({
    mutationFn: (body: Record<string, unknown>) => metaApi.connectChannel(channel, body),
    onSuccess: () => {
      toast.success(`${cfg.name} connected! Loading live preview...`);
      setPickerOpen(false);
      setToken("");
      queryClient.invalidateQueries({ queryKey: queryKeys.meta.overview });
      queryClient.invalidateQueries({ queryKey: queryKeys.meta.preview(channel) });
      queryClient.invalidateQueries({ queryKey: queryKeys.integrations.tenantList });
      onConnected?.();
    },
    onError: (err) =>
      toast.error(err instanceof ApiError ? err.message : "Could not connect account."),
  });

  function handleManualSubmit(e: React.FormEvent) {
    e.preventDefault();
    const payload: Record<string, unknown> = {
      [cfg.primaryIdField]: primaryId.trim(),
      [cfg.tokenField]: token.trim(),
    };
    if (cfg.extraField && extraVal.trim()) {
      payload[cfg.extraField.key] = extraVal.trim();
    }
    if (cfg.extraField2 && extraVal2.trim()) {
      payload[cfg.extraField2.key] = extraVal2.trim();
    }
    connectMut.mutate(payload);
  }

  return (
    <>
      <Card className="mx-auto max-w-2xl">
        <CardHeader className="space-y-3">
          <div className="flex items-center gap-3">
            <PluginBrandIcon slug={channel} size="lg" />
            <div>
              <CardTitle className="text-base">Connect {cfg.name}</CardTitle>
              <p className="mt-0.5 text-xs text-muted-foreground">{cfg.description}</p>
            </div>
          </div>
          <div className="inline-flex rounded-lg border border-border bg-surface-subtle p-0.5 text-xs w-fit">
            <button
              type="button"
              onClick={() => setMode("oauth")}
              className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 font-medium transition-colors ${
                mode === "oauth"
                  ? "bg-card text-foreground shadow-xs"
                  : "text-muted-foreground hover:text-foreground"
              }`}
            >
              <Sparkles className="h-3.5 w-3.5" /> One-Click Meta OAuth
            </button>
            <button
              type="button"
              onClick={() => setMode("manual")}
              className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 font-medium transition-colors ${
                mode === "manual"
                  ? "bg-card text-foreground shadow-xs"
                  : "text-muted-foreground hover:text-foreground"
              }`}
            >
              <KeyRound className="h-3.5 w-3.5" /> Manual Token (Dev / Sandbox)
            </button>
          </div>
        </CardHeader>

        <CardContent className="space-y-4">
          {mode === "oauth" ? (
            <div className="space-y-4 rounded-xl border border-border bg-surface-subtle/40 p-5 text-center">
              <p className="text-xs text-muted-foreground">
                Sign in with your Meta account and choose your {cfg.name} from the picker. Your access token is automatically exchanged for a long-lived token and encrypted at rest.
              </p>
              <Button
                type="button"
                disabled={!canEdit || !oauthAvailable || startOAuthMut.isPending}
                onClick={() => startOAuthMut.mutate()}
                className="gap-2 bg-[#1877F2] text-white hover:bg-[#166FE5]"
              >
                {startOAuthMut.isPending ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <Link2 className="h-4 w-4" />
                )}
                {cfg.oauthLabel}
              </Button>
              {!oauthAvailable ? (
                <p className="text-[11px] text-warning">
                  Platform Admin hasn&apos;t configured shared Meta App credentials yet. Use{" "}
                  <button
                    type="button"
                    onClick={() => setMode("manual")}
                    className="underline font-semibold"
                  >
                    Manual Token
                  </button>{" "}
                  for immediate testing, or ask Platform Admin to configure Meta Business Suite.
                </p>
              ) : null}
            </div>
          ) : (
            <form onSubmit={handleManualSubmit} className="space-y-4">
              {cfg.extraField ? (
                <div className="space-y-1.5">
                  <Label htmlFor="meta-extra-1" className="text-xs">
                    {cfg.extraField.label}
                    {cfg.extraField.required ? " *" : ""}
                  </Label>
                  <Input
                    id="meta-extra-1"
                    required={cfg.extraField.required}
                    value={extraVal}
                    onChange={(e) => setExtraVal(e.target.value)}
                    placeholder={cfg.extraField.placeholder}
                    disabled={!canEdit}
                  />
                </div>
              ) : null}
              <div className="space-y-1.5">
                <Label htmlFor="meta-primary-id" className="text-xs">
                  {cfg.primaryIdLabel} *
                </Label>
                <Input
                  id="meta-primary-id"
                  required
                  value={primaryId}
                  onChange={(e) => setPrimaryId(e.target.value)}
                  placeholder={cfg.primaryIdPlaceholder}
                  disabled={!canEdit}
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="meta-token" className="text-xs">
                  {cfg.tokenLabel} *
                </Label>
                <SecretInput
                  id="meta-token"
                  value={token}
                  onChange={setToken}
                  placeholder="Paste Meta Graph API access token..."
                  disabled={!canEdit}
                />
              </div>
              {cfg.extraField2 ? (
                <div className="space-y-1.5">
                  <Label htmlFor="meta-extra-2" className="text-xs">
                    {cfg.extraField2.label}
                  </Label>
                  <Input
                    id="meta-extra-2"
                    value={extraVal2}
                    onChange={(e) => setExtraVal2(e.target.value)}
                    placeholder={cfg.extraField2.placeholder}
                    disabled={!canEdit}
                  />
                </div>
              ) : null}
              <div className="flex justify-end">
                <Button type="submit" disabled={!canEdit || connectMut.isPending} className="gap-1.5">
                  {connectMut.isPending ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  ) : (
                    <CheckCircle2 className="h-3.5 w-3.5" />
                  )}
                  Verify & Connect {cfg.name}
                </Button>
              </div>
            </form>
          )}
        </CardContent>
      </Card>

      {/* OAuth Account / Page Picker Dialog */}
      <Dialog
        open={pickerOpen && Boolean(handoffToken)}
        onClose={() => setPickerOpen(false)}
        title={`Select ${cfg.name}`}
        description="Choose which account from your Meta profile to connect to this workspace."
        maxWidthClass="max-w-lg"
      >
        {loadingAccounts ? (
          <div className="flex items-center justify-center py-8 text-xs text-muted-foreground gap-2">
            <Loader2 className="h-4 w-4 animate-spin" /> Loading your Meta accounts...
          </div>
        ) : (handoffAccounts?.items ?? []).length === 0 ? (
          <p className="py-6 text-center text-xs text-muted-foreground">
            No eligible {cfg.name} accounts were returned by Meta. Make sure you are an Admin of the Page/Account and granted the required permissions.
          </p>
        ) : (
          <div className="space-y-2.5">
            {(handoffAccounts?.items ?? []).map((acct) => (
              <div
                key={String(acct.id)}
                className="flex items-center justify-between gap-3 rounded-xl border border-border p-3"
              >
                <div className="flex items-center gap-3 min-w-0">
                  {acct.picture_url ? (
                    // eslint-disable-next-line @next/next/no-img-element
                    <img
                      src={String(acct.picture_url)}
                      alt={String(acct.name ?? "")}
                      className="h-10 w-10 rounded-full object-cover border border-border"
                    />
                  ) : (
                    <PluginBrandIcon slug={channel} size="md" />
                  )}
                  <div className="min-w-0">
                    <p className="truncate text-sm font-semibold text-foreground">
                      {String(acct.name ?? acct.display_phone_number ?? acct.id)}
                    </p>
                    <p className="truncate text-xs text-muted-foreground">
                      {acct.username ? `@${String(acct.username)}` : String(acct.category ?? acct.display_phone_number ?? acct.id)}
                      {acct.followers_count ? ` · ${String(acct.followers_count)} followers` : ""}
                    </p>
                  </div>
                </div>
                <Button
                  size="sm"
                  disabled={connectMut.isPending}
                  onClick={() =>
                    connectMut.mutate({
                      handoff: handoffToken,
                      account_id: String(acct.id),
                    })
                  }
                >
                  Connect
                </Button>
              </div>
            ))}
          </div>
        )}
      </Dialog>
    </>
  );
}
