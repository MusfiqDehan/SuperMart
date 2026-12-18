"use client";

import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import {
  CalendarClock,
  Image as ImageIcon,
  Link as LinkIcon,
  Package,
  Play,
  Send,
  Trash2,
} from "lucide-react";
import { metaApi, type MetaSocialChannelSlug } from "@/lib/api/modules/meta.api";
import { productsApi } from "@/lib/api/modules/products.api";
import { queryKeys } from "@/lib/api/query-keys";
import { ApiError } from "@/lib/api/errors";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import { Textarea } from "@/components/ui/textarea";
import { DateTimePicker } from "@/components/ui/date-time-picker";
import { StatusBadge } from "@/components/dashboard/status-badge";
import { PluginBrandIcon } from "@/components/integrations/plugin-brand-icon";
import { formatDateTime } from "@/lib/utils/format";

type PublishChannel = "facebook_page" | "instagram" | "threads";

const PUBLISH_CHANNEL_LABELS: Record<PublishChannel, string> = {
  facebook_page: "Facebook Page",
  instagram: "Instagram",
  threads: "Threads",
};

export function MetaCrossPostComposer({
  availableChannels,
  defaultChannel,
  canEdit,
}: {
  availableChannels: MetaSocialChannelSlug[];
  defaultChannel?: PublishChannel;
  canEdit: boolean;
}) {
  const queryClient = useQueryClient();
  const publishable = useMemo(
    () =>
      availableChannels.filter(
        (c): c is PublishChannel =>
          c === "facebook_page" || c === "instagram" || c === "threads"
      ),
    [availableChannels]
  );

  const [selectedChannels, setSelectedChannels] = useState<PublishChannel[]>(
    defaultChannel && publishable.includes(defaultChannel)
      ? [defaultChannel]
      : publishable.slice(0, 1)
  );
  const [message, setMessage] = useState("");
  const [imageUrl, setImageUrl] = useState("");
  const [linkUrl, setLinkUrl] = useState("");
  const [selectedProductId, setSelectedProductId] = useState("");
  const [isScheduled, setIsScheduled] = useState(false);
  const [scheduledFor, setScheduledFor] = useState("");

  const { data: productsData } = useQuery({
    queryKey: ["inventory", "products", "meta-picker"],
    queryFn: () => productsApi.list({ page_size: 40 }),
  });

  const { data: postsData } = useQuery({
    queryKey: queryKeys.meta.posts(defaultChannel ? { channel: defaultChannel } : undefined),
    queryFn: () => metaApi.listPosts(defaultChannel ? { channel: defaultChannel } : undefined),
  });

  const shareProductMut = useMutation({
    mutationFn: (productId: string) => metaApi.getProductShareDefaults(productId),
    onSuccess: (res) => {
      setMessage(res.caption);
      setLinkUrl(res.link_url);
      if (res.image_url) setImageUrl(res.image_url);
      toast.success(`Loaded "${res.name}" for 1-click social sharing!`);
    },
    onError: (err) =>
      toast.error(err instanceof ApiError ? err.message : "Could not load product details."),
  });

  const publishMut = useMutation({
    mutationFn: () =>
      metaApi.createPost({
        channels: selectedChannels,
        message,
        image_url: imageUrl.trim() || undefined,
        link_url: linkUrl.trim() || undefined,
        product_id: selectedProductId || null,
        scheduled_for: isScheduled && scheduledFor ? new Date(scheduledFor).toISOString() : null,
      }),
    onSuccess: () => {
      toast.success(
        isScheduled ? "Post scheduled!" : `Published to ${selectedChannels.length} channel(s)!`
      );
      setMessage("");
      setImageUrl("");
      setLinkUrl("");
      setSelectedProductId("");
      setIsScheduled(false);
      setScheduledFor("");
      queryClient.invalidateQueries({ queryKey: ["meta", "posts"] });
      queryClient.invalidateQueries({ queryKey: ["meta", "preview"] });
      queryClient.invalidateQueries({ queryKey: queryKeys.meta.overview });
    },
    onError: (err) =>
      toast.error(err instanceof ApiError ? err.message : "Publishing failed."),
  });

  const publishNowMut = useMutation({
    mutationFn: (id: string) => metaApi.publishScheduledNow(id),
    onSuccess: () => {
      toast.success("Scheduled post published immediately!");
      queryClient.invalidateQueries({ queryKey: ["meta", "posts"] });
      queryClient.invalidateQueries({ queryKey: ["meta", "preview"] });
    },
    onError: (err) =>
      toast.error(err instanceof ApiError ? err.message : "Could not publish now."),
  });

  const cancelMut = useMutation({
    mutationFn: (id: string) => metaApi.deletePost(id),
    onSuccess: () => {
      toast.success("Scheduled post cancelled.");
      queryClient.invalidateQueries({ queryKey: ["meta", "posts"] });
    },
    onError: (err) =>
      toast.error(err instanceof ApiError ? err.message : "Could not cancel post."),
  });

  function toggleChannel(ch: PublishChannel) {
    setSelectedChannels((prev) =>
      prev.includes(ch) ? prev.filter((x) => x !== ch) : [...prev, ch]
    );
  }

  const [renderTimeMs] = useState(() => Date.now());
  const scheduleEngineHint = useMemo(() => {
    if (!isScheduled || !scheduledFor) return "";
    const diffMin = (new Date(scheduledFor).getTime() - renderTimeMs) / 60000;
    if (selectedChannels.includes("facebook_page") && diffMin >= 10 && diffMin <= 30 * 24 * 60) {
      return "Facebook uses Meta Native Scheduling (10m–30d); IG/Threads use SuperMart Cloud Scheduler.";
    }
    return "Dispatched automatically via SuperMart Cloud Scheduler (Celery Beat).";
  }, [isScheduled, scheduledFor, selectedChannels, renderTimeMs]);

  return (
    <div className="space-y-6">
      <div className="grid gap-6 lg:grid-cols-12">
        {/* Composer Form */}
        <Card className="lg:col-span-7">
          <CardHeader>
            <CardTitle className="text-sm font-semibold">
              Cross-Channel Post & Product Composer
            </CardTitle>
          </CardHeader>
          <CardContent>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                if (selectedChannels.length === 0) {
                  toast.error("Select at least one target channel.");
                  return;
                }
                publishMut.mutate();
              }}
              className="space-y-4"
            >
              {/* Target Channels */}
              <div className="space-y-1.5">
                <Label className="text-xs">Publish To</Label>
                <div className="flex flex-wrap gap-2">
                  {publishable.map((ch) => {
                    const active = selectedChannels.includes(ch);
                    return (
                      <button
                        key={ch}
                        type="button"
                        onClick={() => toggleChannel(ch)}
                        className={`inline-flex items-center gap-2 rounded-xl border px-3 py-1.5 text-xs font-medium transition-colors ${
                          active
                            ? "border-primary bg-primary-soft/30 text-foreground"
                            : "border-border bg-card text-muted-foreground hover:text-foreground"
                        }`}
                      >
                        <PluginBrandIcon slug={ch} size="sm" />
                        {PUBLISH_CHANNEL_LABELS[ch]}
                      </button>
                    );
                  })}
                </div>
              </div>

              {/* 1-Click Share Product */}
              <div className="rounded-xl border border-primary/25 bg-primary-soft/15 p-3 space-y-2">
                <Label htmlFor="meta-share-product" className="flex items-center gap-1.5 text-xs font-semibold">
                  <Package className="h-3.5 w-3.5 text-primary" /> 1-Click Share SuperMart Product
                </Label>
                <Select
                  id="meta-share-product"
                  value={selectedProductId}
                  onChange={(e) => {
                    const pid = e.target.value;
                    setSelectedProductId(pid);
                    if (pid) shareProductMut.mutate(pid);
                  }}
                >
                  <option value="">Choose a product to auto-fill caption, price & photo...</option>
                  {(productsData?.items ?? []).map((p) => (
                    <option key={String(p.id)} value={String(p.id)}>
                      {String(p.name)} — {String(p.price ?? "")}
                    </option>
                  ))}
                </Select>
              </div>

              {/* Caption */}
              <div className="space-y-1.5">
                <Label htmlFor="meta-post-caption" className="text-xs">
                  Post Caption / Text
                </Label>
                <Textarea
                  id="meta-post-caption"
                  rows={4}
                  value={message}
                  onChange={(e) => setMessage(e.target.value)}
                  placeholder="Write an engaging update, offer, or product announcement..."
                  disabled={!canEdit}
                />
              </div>

              <div className="grid gap-3 sm:grid-cols-2">
                <div className="space-y-1.5">
                  <Label htmlFor="meta-post-image" className="flex items-center gap-1 text-xs">
                    <ImageIcon className="h-3.5 w-3.5" /> Image URL{" "}
                    {selectedChannels.includes("instagram") ? "*" : "(optional)"}
                  </Label>
                  <Input
                    id="meta-post-image"
                    value={imageUrl}
                    onChange={(e) => setImageUrl(e.target.value)}
                    placeholder="https://..."
                    disabled={!canEdit}
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="meta-post-link" className="flex items-center gap-1 text-xs">
                    <LinkIcon className="h-3.5 w-3.5" /> Storefront / Link URL (optional)
                  </Label>
                  <Input
                    id="meta-post-link"
                    value={linkUrl}
                    onChange={(e) => setLinkUrl(e.target.value)}
                    placeholder="https://yourstore.com/products/..."
                    disabled={!canEdit}
                  />
                </div>
              </div>

              {/* Hybrid Schedule Toggle */}
              <div className="rounded-xl border border-border bg-surface-subtle/40 p-3.5 space-y-3">
                <div className="flex items-center justify-between gap-3">
                  <div className="flex items-center gap-2">
                    <CalendarClock className="h-4 w-4 text-primary" />
                    <div>
                      <p className="text-xs font-semibold text-foreground">
                        Schedule for Later (Hybrid Native + Cloud)
                      </p>
                      <p className="text-[11px] text-muted-foreground">
                        Uses Meta native scheduling when 10m–30d out, and SuperMart Celery otherwise.
                      </p>
                    </div>
                  </div>
                  <Switch
                    checked={isScheduled}
                    disabled={!canEdit}
                    onCheckedChange={setIsScheduled}
                  />
                </div>
                {isScheduled ? (
                  <div className="space-y-1.5">
                    <DateTimePicker
                      value={scheduledFor}
                      onChange={setScheduledFor}
                      placeholder="Pick publish date & time"
                    />
                    {scheduleEngineHint ? (
                      <p className="text-[11px] text-primary">{scheduleEngineHint}</p>
                    ) : null}
                  </div>
                ) : null}
              </div>

              <div className="flex justify-end">
                <Button
                  type="submit"
                  disabled={!canEdit || publishMut.isPending || selectedChannels.length === 0}
                  className="gap-1.5"
                >
                  {isScheduled ? (
                    <CalendarClock className="h-4 w-4" />
                  ) : (
                    <Send className="h-4 w-4" />
                  )}
                  {publishMut.isPending
                    ? "Submitting..."
                    : isScheduled
                      ? "Schedule Post"
                      : "Publish Now"}
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>

        {/* Live Draft Preview */}
        <Card className="lg:col-span-5">
          <CardHeader>
            <CardTitle className="text-sm font-semibold">Live Post Preview</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="overflow-hidden rounded-xl border border-border bg-background">
              <div className="flex items-center gap-2.5 px-3.5 py-3 border-b border-border">
                <PluginBrandIcon slug={selectedChannels[0] ?? "facebook_page"} size="sm" />
                <div>
                  <p className="text-xs font-semibold text-foreground">Your Store</p>
                  <p className="text-[10px] text-muted-foreground">
                    {isScheduled && scheduledFor
                      ? `Scheduled · ${formatDateTime(scheduledFor)}`
                      : "Publishing immediately"}
                  </p>
                </div>
              </div>
              <div className="p-3.5 space-y-3">
                <p className="whitespace-pre-line text-xs leading-relaxed text-foreground">
                  {message.trim() || "Start typing your caption or pick a SuperMart product to preview how your post will look live..."}
                </p>
                {imageUrl.trim() ? (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img
                    src={imageUrl.trim()}
                    alt="Draft preview"
                    className="max-h-64 w-full rounded-lg border border-border object-cover"
                  />
                ) : null}
                {linkUrl.trim() ? (
                  <div className="rounded-lg border border-border bg-surface-subtle px-3 py-2 text-[11px] text-primary truncate">
                    {linkUrl.trim()}
                  </div>
                ) : null}
              </div>
            </div>
            <div className="flex flex-wrap gap-1.5 text-[11px] text-muted-foreground">
              <span>Targets:</span>
              {selectedChannels.map((c) => (
                <span key={c} className="rounded bg-surface-subtle px-2 py-0.5 font-medium text-foreground">
                  {PUBLISH_CHANNEL_LABELS[c]}
                </span>
              ))}
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Scheduled & Recent Posts Queue */}
      <Card>
        <CardHeader>
          <CardTitle className="text-sm font-semibold">
            Published & Scheduled Queue
          </CardTitle>
        </CardHeader>
        <CardContent>
          {(postsData?.items ?? []).length === 0 ? (
            <p className="py-6 text-center text-xs text-muted-foreground">
              No posts created from SuperMart yet.
            </p>
          ) : (
            <div className="divide-y divide-border">
              {(postsData?.items ?? []).map((p) => (
                <div key={p.id} className="flex flex-wrap items-center justify-between gap-3 py-3 text-xs">
                  <div className="flex items-start gap-2.5 min-w-0 max-w-2xl">
                    <PluginBrandIcon slug={p.channel} size="sm" />
                    <div className="min-w-0 space-y-0.5">
                      <p className="line-clamp-2 text-foreground">{p.message || "[Media post]"}</p>
                      <p className="text-[11px] text-muted-foreground">
                        {p.scheduled_for
                          ? `Scheduled: ${formatDateTime(p.scheduled_for)}`
                          : p.published_at
                            ? `Published: ${formatDateTime(p.published_at)}`
                            : formatDateTime(p.created_at)}
                        {p.error_message ? ` · Error: ${p.error_message}` : ""}
                      </p>
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <StatusBadge status={p.status} />
                    {canEdit &&
                    (p.status === "scheduled_local" || p.status === "draft" || p.status === "failed") ? (
                      <Button
                        size="sm"
                        variant="outline"
                        className="h-7 gap-1 px-2 text-xs"
                        disabled={publishNowMut.isPending}
                        onClick={() => publishNowMut.mutate(p.id)}
                      >
                        <Play className="h-3 w-3" /> Publish Now
                      </Button>
                    ) : null}
                    {canEdit &&
                    (p.status === "scheduled_local" || p.status === "scheduled_native") ? (
                      <Button
                        size="icon"
                        variant="ghost"
                        className="h-7 w-7 text-destructive"
                        disabled={cancelMut.isPending}
                        onClick={() => cancelMut.mutate(p.id)}
                        aria-label="Cancel scheduled post"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </Button>
                    ) : null}
                  </div>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
