"use client";

import { useState } from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { ArrowRight, Bot, CalendarClock, Inbox, LayoutGrid, PenSquare } from "lucide-react";
import { metaApi, type MetaSocialChannelSlug } from "@/lib/api/modules/meta.api";
import { queryKeys } from "@/lib/api/query-keys";
import { useTenantAccess } from "@/lib/auth/use-tenant-access";
import { PageHeader } from "@/components/dashboard/page-header";
import { KpiCard } from "@/components/dashboard/kpi-card";
import { TenantPermissionGate } from "@/components/dashboard/permission-gate";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { PluginBrandIcon } from "@/components/integrations/plugin-brand-icon";
import { MetaStudioNav } from "@/components/meta/meta-studio-nav";
import { MetaCrossPostComposer } from "@/components/meta/meta-cross-post-composer";
import { MetaUnifiedInbox } from "@/components/meta/meta-unified-inbox";
import { MetaAutoReplyPanel } from "@/components/meta/meta-auto-reply-panel";

type HubTab = "overview" | "composer" | "inbox" | "auto_replies";

const CHANNEL_ROUTES: Record<MetaSocialChannelSlug, { name: string; href: string }> = {
  facebook_page: { name: "Facebook Page", href: "/dashboard/meta/facebook" },
  instagram: { name: "Instagram Business", href: "/dashboard/meta/instagram" },
  threads: { name: "Threads", href: "/dashboard/meta/threads" },
  whatsapp: { name: "WhatsApp Business", href: "/dashboard/meta/whatsapp" },
};

export default function MetaStudioHubPage() {
  const { can, access } = useTenantAccess();
  const [tab, setTab] = useState<HubTab>("overview");
  const canEdit = can("integration_meta_suite", "edit") && !access?.is_read_only;

  const { data: overview, isLoading } = useQuery({
    queryKey: queryKeys.meta.overview,
    queryFn: () => metaApi.getOverview(),
  });

  const entitled = overview?.entitled_channels ?? [];
  const connectedChannels = entitled.filter((c) => overview?.channels?.[c]?.connected);

  return (
    <TenantPermissionGate feature="integration_meta_suite" level="view">
      <div className="space-y-6">
        <PageHeader
          title="Meta Social & Messaging Studio"
          description="Connect, preview, cross-post products, moderate comments, and chat across Facebook Page, Instagram, Threads, and WhatsApp Business."
        />

        <MetaStudioNav />

        {/* Hub Sub-Tabs */}
        <div className="flex flex-wrap gap-1.5 border-b border-border pb-2.5">
          {(
            [
              { id: "overview", label: "Overview & Connected Channels", icon: LayoutGrid },
              { id: "composer", label: "Cross-Post Composer", icon: PenSquare },
              { id: "inbox", label: "Unified Inbox", icon: Inbox },
              { id: "auto_replies", label: "Auto-Replies", icon: Bot },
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
                {t.id === "inbox" && (overview?.unread_inbox_count ?? 0) > 0 ? (
                  <span className="rounded-full bg-destructive px-1.5 text-[10px] font-bold text-white">
                    {overview?.unread_inbox_count}
                  </span>
                ) : null}
              </button>
            );
          })}
        </div>

        {tab === "overview" ? (
          <div className="space-y-6">
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <KpiCard
                title="Connected Channels"
                value={`${connectedChannels.length} / ${entitled.length}`}
                subtitle="Meta Suite channels active"
              />
              <KpiCard
                title="Unread Conversations"
                value={String(overview?.unread_inbox_count ?? 0)}
                subtitle="Messenger, IG DM & WhatsApp"
              />
              <KpiCard
                title="Scheduled Posts"
                value={String(overview?.scheduled_posts_count ?? 0)}
                subtitle="Meta Native & Cloud queue"
              />
              <KpiCard
                title="Active Auto-Replies"
                value={String(overview?.active_auto_reply_rules ?? 0)}
                subtitle="Welcome, Keyword & Away rules"
              />
            </div>

            {isLoading ? (
              <div className="grid gap-4 md:grid-cols-2">
                {[1, 2, 3, 4].map((n) => (
                  <Skeleton key={n} className="h-44 rounded-xl" />
                ))}
              </div>
            ) : (
              <div className="grid gap-4 md:grid-cols-2">
                {entitled.map((slug) => {
                  const ch = overview?.channels?.[slug];
                  const meta = CHANNEL_ROUTES[slug];
                  const snap = (ch?.profile_snapshot ?? {}) as Record<string, unknown>;
                  const name = String(
                    snap.name ?? snap.verified_name ?? snap.username ?? meta.name
                  );
                  const avatar = String(
                    snap.picture_url ??
                      snap.profile_picture_url ??
                      snap.threads_profile_picture_url ??
                      ""
                  );
                  const cover = String(snap.cover_url ?? "");
                  return (
                    <Card key={slug} className="overflow-hidden flex flex-col justify-between">
                      <div>
                        {cover ? (
                          <div className="h-24 w-full overflow-hidden bg-muted">
                            {/* eslint-disable-next-line @next/next/no-img-element */}
                            <img src={cover} alt={name} className="h-full w-full object-cover" />
                          </div>
                        ) : null}
                        <CardHeader className="flex flex-row items-center justify-between gap-3 pb-3">
                          <div className="flex items-center gap-3 min-w-0">
                            {avatar ? (
                              // eslint-disable-next-line @next/next/no-img-element
                              <img
                                src={avatar}
                                alt={name}
                                className="h-11 w-11 rounded-full border border-border object-cover shrink-0"
                              />
                            ) : (
                              <PluginBrandIcon slug={slug} size="md" />
                            )}
                            <div className="min-w-0">
                              <CardTitle className="truncate text-sm font-semibold">
                                {ch?.connected ? name : meta.name}
                              </CardTitle>
                              <p className="text-xs text-muted-foreground">
                                {ch?.connected
                                  ? snap.followers_count !== undefined
                                    ? `${String(snap.followers_count)} followers · Live Preview Ready`
                                    : snap.display_phone_number
                                      ? `${String(snap.display_phone_number)} · Live`
                                      : "Connected · Live Preview Ready"
                                  : "Not connected yet"}
                              </p>
                            </div>
                          </div>
                          <span
                            className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
                              ch?.connected
                                ? "bg-success/15 text-success"
                                : "bg-muted text-muted-foreground"
                            }`}
                          >
                            {ch?.connected ? "Connected" : "Setup Needed"}
                          </span>
                        </CardHeader>
                      </div>
                      <CardContent className="pt-0 flex items-center justify-between gap-2">
                        <span className="text-[11px] text-muted-foreground">
                          {ch?.show_storefront_widget
                            ? "Storefront Dock: Visible"
                            : "Storefront Dock: Off"}
                        </span>
                        <Link href={meta.href}>
                          <Button
                            size="sm"
                            variant={ch?.connected ? "outline" : "default"}
                            className="gap-1.5 text-xs"
                          >
                            {ch?.connected ? "Open Live Preview & Manage" : `Connect ${meta.name}`}
                            <ArrowRight className="h-3.5 w-3.5" />
                          </Button>
                        </Link>
                      </CardContent>
                    </Card>
                  );
                })}
              </div>
            )}
          </div>
        ) : null}

        {tab === "composer" ? (
          connectedChannels.some((c) => c !== "whatsapp") ? (
            <MetaCrossPostComposer
              availableChannels={connectedChannels}
              canEdit={canEdit}
            />
          ) : (
            <Card>
              <CardContent className="py-10 text-center text-xs text-muted-foreground space-y-2">
                <CalendarClock className="mx-auto h-7 w-7 opacity-40" />
                <p>Connect Facebook Page, Instagram, or Threads first to publish & schedule cross-posts.</p>
              </CardContent>
            </Card>
          )
        ) : null}

        {tab === "inbox" ? <MetaUnifiedInbox canEdit={canEdit} /> : null}

        {tab === "auto_replies" ? <MetaAutoReplyPanel canEdit={canEdit} /> : null}
      </div>
    </TenantPermissionGate>
  );
}
