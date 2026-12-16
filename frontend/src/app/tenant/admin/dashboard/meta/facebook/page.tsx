"use client";

import { useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import {
  Eye,
  MessageCircle,
  PenSquare,
  RefreshCw,
  Settings2,
  Unplug,
} from "lucide-react";
import { metaApi, type FacebookLivePreview } from "@/lib/api/modules/meta.api";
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
import { Textarea } from "@/components/ui/textarea";
import { Skeleton } from "@/components/ui/skeleton";
import { MetaStudioNav } from "@/components/meta/meta-studio-nav";
import { MetaConnectPanel } from "@/components/meta/meta-connect-panel";
import { FacebookPageLivePreview } from "@/components/meta/meta-live-previews";
import { MetaCrossPostComposer } from "@/components/meta/meta-cross-post-composer";
import { MetaCommentsPanel } from "@/components/meta/meta-comments-panel";
import { MetaUnifiedInbox } from "@/components/meta/meta-unified-inbox";

type FbTab = "preview" | "posts" | "comments" | "messenger" | "settings";

export default function FacebookPageStudioPage() {
  const searchParams = useSearchParams();
  const handoffToken = searchParams.get("meta_handoff");
  const queryClient = useQueryClient();
  const { can, access } = useTenantAccess();
  const canEdit = can("integration_facebook_page", "edit") && !access?.is_read_only;

  const [tab, setTab] = useState<FbTab>("preview");
  const [commentPostId, setCommentPostId] = useState<string | null>(null);
  const [about, setAbout] = useState("");
  const [website, setWebsite] = useState("");
  const [phone, setPhone] = useState("");
  const [showWidget, setShowWidget] = useState(false);
  const [ctaLabel, setCtaLabel] = useState("Message on Messenger");

  const { data: preview, isLoading, isFetching, refetch } = useQuery({
    queryKey: queryKeys.meta.preview("facebook_page"),
    queryFn: () => metaApi.getPreview<FacebookLivePreview>("facebook_page", false),
  });

  useEffect(() => {
    if (!preview?.connected || !preview.profile) return;
    setAbout(preview.profile.about || "");
    setWebsite(preview.profile.website || "");
    setPhone(preview.profile.phone || "");
    setShowWidget(Boolean(preview.storefront_widget?.show_storefront_widget));
    setCtaLabel(preview.storefront_widget?.storefront_cta_label || "Message on Messenger");
  }, [preview]);

  const refreshMut = useMutation({
    mutationFn: () => metaApi.getPreview<FacebookLivePreview>("facebook_page", true),
    onSuccess: (fresh) => {
      queryClient.setQueryData(queryKeys.meta.preview("facebook_page"), fresh);
      toast.success("Live Facebook Page data refreshed!");
    },
    onError: (err) =>
      toast.error(err instanceof ApiError ? err.message : "Could not refresh Facebook data."),
  });

  const saveProfileMut = useMutation({
    mutationFn: () =>
      metaApi.updateProfile<FacebookLivePreview>("facebook_page", {
        about,
        website,
        phone,
        show_storefront_widget: showWidget,
        storefront_cta_label: ctaLabel,
      }),
    onSuccess: (updated) => {
      queryClient.setQueryData(queryKeys.meta.preview("facebook_page"), updated);
      queryClient.invalidateQueries({ queryKey: queryKeys.meta.overview });
      queryClient.invalidateQueries({ queryKey: queryKeys.ecommerce.config });
      toast.success("Facebook Page profile & storefront dock updated.");
    },
    onError: (err) =>
      toast.error(err instanceof ApiError ? err.message : "Could not update Page settings."),
  });

  const deletePostMut = useMutation({
    mutationFn: (postId: string) => metaApi.deletePost(postId),
    onSuccess: () => {
      toast.success("Post deleted from Facebook Page.");
      void refreshMut.mutate();
    },
    onError: (err) =>
      toast.error(err instanceof ApiError ? err.message : "Could not delete post."),
  });

  const disconnectMut = useMutation({
    mutationFn: () => metaApi.disconnectChannel("facebook_page"),
    onSuccess: () => {
      toast.success("Facebook Page disconnected.");
      queryClient.invalidateQueries({ queryKey: queryKeys.meta.preview("facebook_page") });
      queryClient.invalidateQueries({ queryKey: queryKeys.meta.overview });
    },
  });

  return (
    <TenantPermissionGate feature="integration_facebook_page" level="view">
      <div className="space-y-6">
        <PageHeader
          title="Facebook Page Studio"
          description="Live Facebook Page preview, post & product publishing, comment moderation, insights, and Messenger inbox."
          actions={
            preview?.connected ? (
              <div className="flex flex-wrap items-center gap-2">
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
                    disabled={disconnectMut.isPending}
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
            channel="facebook_page"
            oauthAvailable={Boolean(preview?.oauth_available)}
            handoffToken={handoffToken}
            canEdit={canEdit}
            onConnected={() => void refetch()}
          />
        ) : (
          <div className="space-y-6">
            {/* Insights KPIs */}
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <KpiCard
                title="Page Followers"
                value={String(preview.insights?.followers_count ?? preview.profile?.followers_count ?? 0)}
                subtitle={`${preview.profile?.fan_count ?? 0} total Page likes`}
              />
              <KpiCard
                title="28-Day Reach"
                value={String(preview.insights?.reach_28d ?? 0)}
                subtitle="Unique people reached"
              />
              <KpiCard
                title="28-Day Engagements"
                value={String(preview.insights?.engagements_28d ?? 0)}
                subtitle="Reactions, comments & shares"
              />
              <KpiCard
                title="Unread Messenger"
                value={String(preview.unread_messages ?? 0)}
                subtitle={`${preview.scheduled_count ?? 0} scheduled post(s)`}
              />
            </div>

            {/* Channel Tabs */}
            <div className="flex flex-wrap gap-1.5 border-b border-border pb-2.5">
              {(
                [
                  { id: "preview", label: "Live Page Preview", icon: Eye },
                  { id: "posts", label: "Posts & Scheduler", icon: PenSquare },
                  { id: "comments", label: "Comments", icon: MessageCircle },
                  { id: "messenger", label: "Messenger Inbox", icon: MessageCircle },
                  { id: "settings", label: "Profile & Storefront Dock", icon: Settings2 },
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
              <FacebookPageLivePreview
                preview={preview}
                canEdit={canEdit}
                onOpenComments={(pid) => {
                  setCommentPostId(pid);
                  setTab("comments");
                }}
                onDeletePost={(pid) => deletePostMut.mutate(pid)}
              />
            ) : null}

            {tab === "posts" ? (
              <MetaCrossPostComposer
                availableChannels={["facebook_page"]}
                defaultChannel="facebook_page"
                canEdit={canEdit}
              />
            ) : null}

            {tab === "comments" ? (
              <MetaCommentsPanel
                channel="facebook_page"
                posts={(preview.posts ?? []).map((p) => ({
                  id: p.id,
                  label: p.message || "Photo / Link Post",
                  created_time: p.created_time,
                }))}
                initialPostId={commentPostId}
                canEdit={canEdit}
              />
            ) : null}

            {tab === "messenger" ? (
              <MetaUnifiedInbox defaultChannel="facebook_messenger" canEdit={canEdit} />
            ) : null}

            {tab === "settings" ? (
              <Card className="max-w-2xl">
                <CardHeader>
                  <CardTitle className="text-sm font-semibold">
                    Facebook Page Bio & Storefront Social Dock
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  <form
                    onSubmit={(e) => {
                      e.preventDefault();
                      saveProfileMut.mutate();
                    }}
                    className="space-y-4"
                  >
                    <div className="space-y-1">
                      <Label htmlFor="fb-about" className="text-xs">Page About / Bio</Label>
                      <Textarea
                        id="fb-about"
                        rows={3}
                        value={about}
                        onChange={(e) => setAbout(e.target.value)}
                        disabled={!canEdit}
                      />
                    </div>
                    <div className="grid gap-3 sm:grid-cols-2">
                      <div className="space-y-1">
                        <Label htmlFor="fb-web" className="text-xs">Website URL</Label>
                        <Input
                          id="fb-web"
                          value={website}
                          onChange={(e) => setWebsite(e.target.value)}
                          disabled={!canEdit}
                        />
                      </div>
                      <div className="space-y-1">
                        <Label htmlFor="fb-phone" className="text-xs">Contact Phone</Label>
                        <Input
                          id="fb-phone"
                          value={phone}
                          onChange={(e) => setPhone(e.target.value)}
                          disabled={!canEdit}
                        />
                      </div>
                    </div>

                    <div className="rounded-xl border border-border bg-surface-subtle/40 p-3.5 space-y-3">
                      <div className="flex items-center justify-between gap-3">
                        <div>
                          <p className="text-xs font-semibold text-foreground">
                            Show in Storefront Floating Social Dock
                          </p>
                          <p className="text-[11px] text-muted-foreground">
                            Lets storefront shoppers open Messenger chat or visit your Facebook Page.
                          </p>
                        </div>
                        <Switch
                          checked={showWidget}
                          disabled={!canEdit}
                          onCheckedChange={setShowWidget}
                        />
                      </div>
                      {showWidget ? (
                        <div className="space-y-1">
                          <Label htmlFor="fb-cta" className="text-xs">Button Label</Label>
                          <Input
                            id="fb-cta"
                            value={ctaLabel}
                            onChange={(e) => setCtaLabel(e.target.value)}
                            disabled={!canEdit}
                          />
                        </div>
                      ) : null}
                    </div>

                    <div className="flex justify-end">
                      <Button type="submit" disabled={!canEdit || saveProfileMut.isPending}>
                        {saveProfileMut.isPending ? "Saving..." : "Save Changes"}
                      </Button>
                    </div>
                  </form>
                </CardContent>
              </Card>
            ) : null}
          </div>
        )}
      </div>
    </TenantPermissionGate>
  );
}
