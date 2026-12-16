"use client";

import { useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Eye, MessageCircle, PenSquare, RefreshCw, Settings2, Unplug } from "lucide-react";
import { metaApi, type ThreadsLivePreview } from "@/lib/api/modules/meta.api";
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
import { Switch } from "@/components/ui/switch";
import { Skeleton } from "@/components/ui/skeleton";
import { MetaStudioNav } from "@/components/meta/meta-studio-nav";
import { MetaConnectPanel } from "@/components/meta/meta-connect-panel";
import { ThreadsLivePreviewCard } from "@/components/meta/meta-live-previews";
import { MetaCrossPostComposer } from "@/components/meta/meta-cross-post-composer";
import { MetaCommentsPanel } from "@/components/meta/meta-comments-panel";

type ThreadsTab = "preview" | "posts" | "replies" | "settings";

export default function ThreadsStudioPage() {
  const searchParams = useSearchParams();
  const handoffToken = searchParams.get("meta_handoff");
  const queryClient = useQueryClient();
  const { can, access } = useTenantAccess();
  const canEdit = can("integration_threads", "edit") && !access?.is_read_only;

  const [tab, setTab] = useState<ThreadsTab>("preview");
  const [replyThreadId, setReplyThreadId] = useState<string | null>(null);
  const [showWidget, setShowWidget] = useState(false);
  const [ctaLabel, setCtaLabel] = useState("Follow on Threads");

  const { data: preview, isLoading, isFetching, refetch } = useQuery({
    queryKey: queryKeys.meta.preview("threads"),
    queryFn: () => metaApi.getPreview<ThreadsLivePreview>("threads", false),
  });

  useEffect(() => {
    if (!preview?.connected) return;
    setShowWidget(Boolean(preview.storefront_widget?.show_storefront_widget));
    setCtaLabel(preview.storefront_widget?.storefront_cta_label || "Follow on Threads");
  }, [preview]);

  const refreshMut = useMutation({
    mutationFn: () => metaApi.getPreview<ThreadsLivePreview>("threads", true),
    onSuccess: (fresh) => {
      queryClient.setQueryData(queryKeys.meta.preview("threads"), fresh);
      toast.success("Threads profile & stream refreshed!");
    },
    onError: (err) =>
      toast.error(err instanceof ApiError ? err.message : "Could not refresh Threads."),
  });

  const saveMut = useMutation({
    mutationFn: () =>
      metaApi.updateProfile<ThreadsLivePreview>("threads", {
        show_storefront_widget: showWidget,
        storefront_cta_label: ctaLabel,
      }),
    onSuccess: (updated) => {
      queryClient.setQueryData(queryKeys.meta.preview("threads"), updated);
      queryClient.invalidateQueries({ queryKey: queryKeys.ecommerce.config });
      toast.success("Threads storefront dock settings saved.");
    },
    onError: (err) =>
      toast.error(err instanceof ApiError ? err.message : "Could not save settings."),
  });

  const disconnectMut = useMutation({
    mutationFn: () => metaApi.disconnectChannel("threads"),
    onSuccess: () => {
      toast.success("Threads disconnected.");
      queryClient.invalidateQueries({ queryKey: queryKeys.meta.preview("threads") });
      queryClient.invalidateQueries({ queryKey: queryKeys.meta.overview });
    },
  });

  return (
    <TenantPermissionGate feature="integration_threads" level="view">
      <div className="space-y-6">
        <PageHeader
          title="Threads Studio"
          description="Live Threads profile & conversation stream preview, text/media publishing, reply moderation, and storefront follow dock."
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
            channel="threads"
            oauthAvailable={Boolean(preview?.oauth_available)}
            handoffToken={handoffToken}
            canEdit={canEdit}
            onConnected={() => void refetch()}
          />
        ) : (
          <div className="space-y-6">
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <KpiCard
                title="Followers"
                value={String(preview.insights?.followers_count ?? 0)}
                subtitle={preview.profile?.username ? `@${preview.profile.username}` : "Threads account"}
              />
              <KpiCard
                title="Views"
                value={String(preview.insights?.views ?? 0)}
                subtitle="Recent thread views"
              />
              <KpiCard
                title="Likes & Reposts"
                value={String((preview.insights?.likes ?? 0) + (preview.insights?.reposts ?? 0))}
                subtitle={`${preview.insights?.likes ?? 0} likes · ${preview.insights?.reposts ?? 0} reposts`}
              />
              <KpiCard
                title="Replies & Queue"
                value={String(preview.insights?.replies ?? 0)}
                subtitle={`${preview.scheduled_count ?? 0} scheduled thread(s)`}
              />
            </div>

            <div className="flex flex-wrap gap-1.5 border-b border-border pb-2.5">
              {(
                [
                  { id: "preview", label: "Live Stream Preview", icon: Eye },
                  { id: "posts", label: "Publish & Schedule", icon: PenSquare },
                  { id: "replies", label: "Replies Moderation", icon: MessageCircle },
                  { id: "settings", label: "Storefront Dock", icon: Settings2 },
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
              <ThreadsLivePreviewCard
                preview={preview}
                onSelectThreadReplies={(tid) => {
                  setReplyThreadId(tid);
                  setTab("replies");
                }}
              />
            ) : null}

            {tab === "posts" ? (
              <MetaCrossPostComposer
                availableChannels={["threads"]}
                defaultChannel="threads"
                canEdit={canEdit}
              />
            ) : null}

            {tab === "replies" ? (
              <MetaCommentsPanel
                channel="threads"
                posts={(preview.threads ?? []).map((th) => ({
                  id: th.id,
                  label: th.text || th.media_type,
                  created_time: th.timestamp,
                }))}
                initialPostId={replyThreadId}
                canEdit={canEdit}
              />
            ) : null}

            {tab === "settings" ? (
              <Card className="max-w-xl">
                <CardHeader>
                  <CardTitle className="text-sm font-semibold">
                    Storefront Floating Social Dock
                  </CardTitle>
                </CardHeader>
                <CardContent className="space-y-4">
                  <div className="flex items-center justify-between gap-3 rounded-xl border border-border p-3.5">
                    <div>
                      <p className="text-xs font-semibold">Show Threads in Social Dock</p>
                      <p className="text-[11px] text-muted-foreground">
                        Adds a direct Threads profile link to your storefront&apos;s floating social dock.
                      </p>
                    </div>
                    <Switch checked={showWidget} disabled={!canEdit} onCheckedChange={setShowWidget} />
                  </div>
                  {showWidget ? (
                    <div className="space-y-1">
                      <Label htmlFor="th-cta" className="text-xs">Button Label</Label>
                      <Input
                        id="th-cta"
                        value={ctaLabel}
                        onChange={(e) => setCtaLabel(e.target.value)}
                        disabled={!canEdit}
                      />
                    </div>
                  ) : null}
                  <div className="flex justify-end">
                    <Button disabled={!canEdit || saveMut.isPending} onClick={() => saveMut.mutate()}>
                      Save Settings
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
