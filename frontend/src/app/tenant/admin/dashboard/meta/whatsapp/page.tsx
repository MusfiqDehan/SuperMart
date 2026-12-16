"use client";

import { useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import {
  Bell,
  Eye,
  FileText,
  MessageCircle,
  RefreshCw,
  Settings2,
  Unplug,
} from "lucide-react";
import { metaApi, type WhatsAppLivePreview } from "@/lib/api/modules/meta.api";
import { queryKeys } from "@/lib/api/query-keys";
import { useTenantAccess } from "@/lib/auth/use-tenant-access";
import { ApiError } from "@/lib/api/errors";
import { PageHeader } from "@/components/dashboard/page-header";
import { KpiCard } from "@/components/dashboard/kpi-card";
import { TenantPermissionGate } from "@/components/dashboard/permission-gate";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Switch } from "@/components/ui/switch";
import { Skeleton } from "@/components/ui/skeleton";
import { MetaStudioNav } from "@/components/meta/meta-studio-nav";
import { MetaConnectPanel } from "@/components/meta/meta-connect-panel";
import { WhatsAppLivePreviewCard } from "@/components/meta/meta-live-previews";
import { MetaUnifiedInbox } from "@/components/meta/meta-unified-inbox";
import { WhatsAppTemplatesPanel } from "@/components/meta/whatsapp-templates-panel";

type WaTab = "preview" | "inbox" | "templates" | "alerts" | "settings";

export default function WhatsAppStudioPage() {
  const searchParams = useSearchParams();
  const handoffToken = searchParams.get("meta_handoff");
  const queryClient = useQueryClient();
  const { can, access } = useTenantAccess();
  const canEdit = can("integration_whatsapp", "edit") && !access?.is_read_only;

  const [tab, setTab] = useState<WaTab>("preview");

  // Profile & Storefront dock state
  const [about, setAbout] = useState("");
  const [description, setDescription] = useState("");
  const [address, setAddress] = useState("");
  const [email, setEmail] = useState("");
  const [website, setWebsite] = useState("");
  const [showWidget, setShowWidget] = useState(false);
  const [ctaLabel, setCtaLabel] = useState("Chat on WhatsApp");
  const [prefillMessage, setPrefillMessage] = useState("");

  // Automated order alerts state
  const [enableOrderAlerts, setEnableOrderAlerts] = useState(false);
  const [orderConfirmedTpl, setOrderConfirmedTpl] = useState("order_confirmation");
  const [orderShippedTpl, setOrderShippedTpl] = useState("order_shipped");

  const { data: preview, isLoading, isFetching, refetch } = useQuery({
    queryKey: queryKeys.meta.preview("whatsapp"),
    queryFn: () => metaApi.getPreview<WhatsAppLivePreview>("whatsapp", false),
  });

  useEffect(() => {
    if (!preview?.connected) return;
    setAbout(preview.profile?.about ?? "");
    setDescription(preview.profile?.description ?? "");
    setAddress(preview.profile?.address ?? "");
    setEmail(preview.profile?.email ?? "");
    setWebsite(preview.profile?.websites?.[0] ?? "");
    setShowWidget(Boolean(preview.storefront_widget?.show_storefront_widget));
    setCtaLabel(preview.storefront_widget?.storefront_cta_label || "Chat on WhatsApp");
    setPrefillMessage(preview.storefront_widget?.storefront_prefill_message || "");
    setEnableOrderAlerts(Boolean(preview.notifications?.enable_order_notifications));
    setOrderConfirmedTpl(preview.notifications?.order_confirmed_template || "order_confirmation");
    setOrderShippedTpl(preview.notifications?.order_shipped_template || "order_shipped");
  }, [preview]);

  const refreshMut = useMutation({
    mutationFn: () => metaApi.getPreview<WhatsAppLivePreview>("whatsapp", true),
    onSuccess: (fresh) => {
      queryClient.setQueryData(queryKeys.meta.preview("whatsapp"), fresh);
      toast.success("WhatsApp Business profile refreshed!");
    },
    onError: (err) =>
      toast.error(err instanceof ApiError ? err.message : "Could not refresh WhatsApp."),
  });

  const saveProfileMut = useMutation({
    mutationFn: () =>
      metaApi.updateProfile<WhatsAppLivePreview>("whatsapp", {
        about,
        description,
        address,
        email,
        websites: website.trim() ? [website.trim()] : [],
        show_storefront_widget: showWidget,
        storefront_cta_label: ctaLabel,
        storefront_prefill_message: prefillMessage,
      }),
    onSuccess: (updated) => {
      queryClient.setQueryData(queryKeys.meta.preview("whatsapp"), updated);
      queryClient.invalidateQueries({ queryKey: queryKeys.ecommerce.config });
      toast.success("WhatsApp Business profile & storefront widget updated!");
    },
    onError: (err) =>
      toast.error(err instanceof ApiError ? err.message : "Could not update WhatsApp profile."),
  });

  const saveAlertsMut = useMutation({
    mutationFn: () =>
      metaApi.updateProfile<WhatsAppLivePreview>("whatsapp", {
        enable_order_notifications: enableOrderAlerts,
        order_confirmed_template: orderConfirmedTpl.trim(),
        order_shipped_template: orderShippedTpl.trim(),
      }),
    onSuccess: (updated) => {
      queryClient.setQueryData(queryKeys.meta.preview("whatsapp"), updated);
      toast.success("Automated WhatsApp order & courier alerts saved!");
    },
    onError: (err) =>
      toast.error(err instanceof ApiError ? err.message : "Could not save alert settings."),
  });

  const disconnectMut = useMutation({
    mutationFn: () => metaApi.disconnectChannel("whatsapp"),
    onSuccess: () => {
      toast.success("WhatsApp Business disconnected.");
      queryClient.invalidateQueries({ queryKey: queryKeys.meta.preview("whatsapp") });
      queryClient.invalidateQueries({ queryKey: queryKeys.meta.overview });
    },
  });

  return (
    <TenantPermissionGate feature="integration_whatsapp" level="view">
      <div className="space-y-6">
        <PageHeader
          title="WhatsApp Business Studio"
          description="Live WhatsApp Cloud API profile & chat preview, 2-way customer inbox, approved templates, broadcast campaigns, and automated order/courier alerts."
          actions={
            preview?.connected ? (
              <div className="flex items-center gap-2">
                <Button
                  size="sm"
                  variant="outline"
                  disabled={refreshMut.isPending || isFetching}
                  onClick={() => refreshMut.mutate()}
                  className="gap-1.5 text-xs"
                >
                  <RefreshCw className={`h-3.5 w-3.5 ${refreshMut.isPending ? "animate-spin" : ""}`} />
                  Refresh Live
                </Button>
                {canEdit ? (
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => disconnectMut.mutate()}
                    className="gap-1.5 text-xs text-destructive hover:bg-destructive/10"
                  >
                    <Unplug className="h-3.5 w-3.5" /> Disconnect
                  </Button>
                ) : null}
              </div>
            ) : null
          }
        />

        <MetaStudioNav />

        {isLoading ? (
          <Skeleton className="h-72 w-full rounded-2xl" />
        ) : !preview?.connected ? (
          <MetaConnectPanel
            channel="whatsapp"
            oauthAvailable={Boolean(preview?.oauth_available)}
            handoffToken={handoffToken}
            canEdit={canEdit}
            onConnected={() => void refetch()}
          />
        ) : (
          <div className="space-y-6">
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <KpiCard
                title="Phone Quality"
                value={preview.profile?.quality_rating || "GREEN"}
                subtitle={preview.profile?.display_phone_number || "WhatsApp Cloud API"}
              />
              <KpiCard
                title="Approved Templates"
                value={String(preview.approved_templates_count ?? 0)}
                subtitle={`${preview.templates_count ?? 0} total synced`}
              />
              <KpiCard
                title="Unread WhatsApp"
                value={String(preview.unread_messages ?? 0)}
                subtitle="Customer conversations"
              />
              <KpiCard
                title="Order Alerts"
                value={preview.notifications?.enable_order_notifications ? "Active" : "Paused"}
                subtitle="Order confirmed & courier shipped"
              />
            </div>

            <div className="flex flex-wrap gap-1.5 border-b border-border pb-2.5">
              {(
                [
                  { id: "preview", label: "Live Chat Preview", icon: Eye },
                  { id: "inbox", label: "WhatsApp Inbox", icon: MessageCircle },
                  { id: "templates", label: "Templates & Broadcasts", icon: FileText },
                  { id: "alerts", label: "Automated Order Alerts", icon: Bell },
                  { id: "settings", label: "Profile & Chat Widget", icon: Settings2 },
                ] as const
              ).map((t) => {
                const Icon = t.icon;
                return (
                  <button
                    key={t.id}
                    type="button"
                    onClick={() => setTab(t.id)}
                    className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition-colors ${
                      tab === t.id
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

            {tab === "preview" ? (
              <WhatsAppLivePreviewCard preview={preview} />
            ) : null}

            {tab === "inbox" ? (
              <MetaUnifiedInbox defaultChannel="whatsapp" canEdit={canEdit} />
            ) : null}

            {tab === "templates" ? (
              <WhatsAppTemplatesPanel canEdit={canEdit} />
            ) : null}

            {tab === "alerts" ? (
              <Card className="max-w-2xl">
                <CardHeader>
                  <CardTitle className="text-sm font-semibold">
                    Automated WhatsApp Order &amp; Courier Notifications
                  </CardTitle>
                </CardHeader>
                <CardContent className="space-y-4">
                  <div className="flex items-center justify-between gap-3 rounded-xl border border-border p-3.5">
                    <div>
                      <p className="text-xs font-semibold">Enable Automated Customer Alerts</p>
                      <p className="text-[11px] text-muted-foreground">
                        Automatically dispatch approved WhatsApp templates when storefront orders are placed or booked with SteadFast / Pathao Courier.
                      </p>
                    </div>
                    <Switch
                      checked={enableOrderAlerts}
                      disabled={!canEdit}
                      onCheckedChange={setEnableOrderAlerts}
                    />
                  </div>
                  <div className="grid gap-3 sm:grid-cols-2">
                    <div className="space-y-1">
                      <Label htmlFor="wa-tpl-confirmed" className="text-xs">
                        Order Confirmed Template Name
                      </Label>
                      <Input
                        id="wa-tpl-confirmed"
                        value={orderConfirmedTpl}
                        onChange={(e) => setOrderConfirmedTpl(e.target.value)}
                        placeholder="order_confirmation"
                        disabled={!canEdit}
                      />
                      <p className="text-[10px] text-muted-foreground">
                        Params: &#123;&#123;1&#125;&#125; Customer Name, &#123;&#123;2&#125;&#125; Order #, &#123;&#123;3&#125;&#125; Total.
                      </p>
                    </div>
                    <div className="space-y-1">
                      <Label htmlFor="wa-tpl-shipped" className="text-xs">
                        Courier Shipped Template Name
                      </Label>
                      <Input
                        id="wa-tpl-shipped"
                        value={orderShippedTpl}
                        onChange={(e) => setOrderShippedTpl(e.target.value)}
                        placeholder="order_shipped"
                        disabled={!canEdit}
                      />
                      <p className="text-[10px] text-muted-foreground">
                        Params: &#123;&#123;1&#125;&#125; Customer Name, &#123;&#123;2&#125;&#125; Order #, &#123;&#123;3&#125;&#125; Courier &amp; Tracking ID.
                      </p>
                    </div>
                  </div>
                  <div className="flex justify-end">
                    <Button
                      disabled={!canEdit || saveAlertsMut.isPending}
                      onClick={() => saveAlertsMut.mutate()}
                    >
                      Save Alert Rules
                    </Button>
                  </div>
                </CardContent>
              </Card>
            ) : null}

            {tab === "settings" ? (
              <Card className="max-w-2xl">
                <CardHeader>
                  <CardTitle className="text-sm font-semibold">
                    WhatsApp Business Profile &amp; Storefront Chat Widget
                  </CardTitle>
                </CardHeader>
                <CardContent className="space-y-4">
                  <div className="grid gap-3 sm:grid-cols-2">
                    <div className="space-y-1">
                      <Label htmlFor="wa-about" className="text-xs">About (Status Line)</Label>
                      <Input
                        id="wa-about"
                        value={about}
                        onChange={(e) => setAbout(e.target.value)}
                        disabled={!canEdit}
                      />
                    </div>
                    <div className="space-y-1">
                      <Label htmlFor="wa-email" className="text-xs">Business Email</Label>
                      <Input
                        id="wa-email"
                        type="email"
                        value={email}
                        onChange={(e) => setEmail(e.target.value)}
                        disabled={!canEdit}
                      />
                    </div>
                  </div>
                  <div className="space-y-1">
                    <Label htmlFor="wa-desc" className="text-xs">Business Description</Label>
                    <Textarea
                      id="wa-desc"
                      rows={3}
                      value={description}
                      onChange={(e) => setDescription(e.target.value)}
                      disabled={!canEdit}
                    />
                  </div>
                  <div className="grid gap-3 sm:grid-cols-2">
                    <div className="space-y-1">
                      <Label htmlFor="wa-addr" className="text-xs">Store Address</Label>
                      <Input
                        id="wa-addr"
                        value={address}
                        onChange={(e) => setAddress(e.target.value)}
                        disabled={!canEdit}
                      />
                    </div>
                    <div className="space-y-1">
                      <Label htmlFor="wa-web" className="text-xs">Website URL</Label>
                      <Input
                        id="wa-web"
                        value={website}
                        onChange={(e) => setWebsite(e.target.value)}
                        placeholder="https://yourstore.com"
                        disabled={!canEdit}
                      />
                    </div>
                  </div>

                  <div className="flex items-center justify-between gap-3 rounded-xl border border-border p-3.5">
                    <div>
                      <p className="text-xs font-semibold">Show WhatsApp in Storefront Social Dock</p>
                      <p className="text-[11px] text-muted-foreground">
                        Lets storefront visitors start a prefilled WhatsApp chat in one tap.
                      </p>
                    </div>
                    <Switch checked={showWidget} disabled={!canEdit} onCheckedChange={setShowWidget} />
                  </div>
                  {showWidget ? (
                    <div className="grid gap-3 sm:grid-cols-2">
                      <div className="space-y-1">
                        <Label htmlFor="wa-cta" className="text-xs">Floating Button Label</Label>
                        <Input
                          id="wa-cta"
                          value={ctaLabel}
                          onChange={(e) => setCtaLabel(e.target.value)}
                          disabled={!canEdit}
                        />
                      </div>
                      <div className="space-y-1">
                        <Label htmlFor="wa-prefill" className="text-xs">Prefilled Greeting Message</Label>
                        <Input
                          id="wa-prefill"
                          value={prefillMessage}
                          onChange={(e) => setPrefillMessage(e.target.value)}
                          placeholder="Hi! I have a question about a product."
                          disabled={!canEdit}
                        />
                      </div>
                    </div>
                  ) : null}

                  <div className="flex justify-end">
                    <Button
                      disabled={!canEdit || saveProfileMut.isPending}
                      onClick={() => saveProfileMut.mutate()}
                    >
                      Save Profile &amp; Widget
                    </Button>
                  </div>
                </CardContent>
              </Card>
            ) : null}
          </div>
        )}
      </div>
    </TenantPermissionGate>
  );
}
