"use client";

import { useState } from "react";
import {
  BadgeCheck,
  CheckCheck,
  ExternalLink,
  Film,
  Globe,
  Heart,
  Info,
  Layers,
  MapPin,
  MessageCircle,
  Monitor,
  Phone,
  Repeat2,
  Share2,
  ShoppingBag,
  Smartphone,
  ThumbsUp,
  Trash2,
} from "lucide-react";
import { sanitizeExternalUrl } from "@/lib/security/sanitize-url";
import type {
  FacebookLivePreview,
  InstagramLivePreview,
  ThreadsLivePreview,
  WhatsAppLivePreview,
} from "@/lib/api/modules/meta.api";
import { Button } from "@/components/ui/button";
import { formatDateTime } from "@/lib/utils/format";

function compactNum(n?: number | null): string {
  const num = Number(n ?? 0);
  if (num >= 1_000_000) return `${(num / 1_000_000).toFixed(1)}M`;
  if (num >= 1_000) return `${(num / 1_000).toFixed(1)}K`;
  return String(num);
}

function ViewportSwitch({
  viewport,
  onChange,
}: {
  viewport: "desktop" | "mobile";
  onChange: (v: "desktop" | "mobile") => void;
}) {
  return (
    <div className="inline-flex rounded-lg border border-border bg-surface-subtle p-0.5 text-xs">
      <button
        type="button"
        onClick={() => onChange("desktop")}
        className={`inline-flex items-center gap-1 rounded-md px-2.5 py-1 font-medium transition-colors ${
          viewport === "desktop"
            ? "bg-card text-foreground shadow-xs"
            : "text-muted-foreground hover:text-foreground"
        }`}
      >
        <Monitor className="h-3.5 w-3.5" /> Desktop
      </button>
      <button
        type="button"
        onClick={() => onChange("mobile")}
        className={`inline-flex items-center gap-1 rounded-md px-2.5 py-1 font-medium transition-colors ${
          viewport === "mobile"
            ? "bg-card text-foreground shadow-xs"
            : "text-muted-foreground hover:text-foreground"
        }`}
      >
        <Smartphone className="h-3.5 w-3.5" /> Mobile
      </button>
    </div>
  );
}

/* ============================================================================
 * 1. FACEBOOK PAGE LIVE PREVIEW
 * ========================================================================== */
export function FacebookPageLivePreview({
  preview,
  onOpenComments,
  onDeletePost,
  canEdit,
}: {
  preview: FacebookLivePreview;
  onOpenComments?: (postId: string) => void;
  onDeletePost?: (postId: string) => void;
  canEdit?: boolean;
}) {
  const [viewport, setViewport] = useState<"desktop" | "mobile">("desktop");
  const profile = preview.profile;
  if (!profile) return null;

  const isMobile = viewport === "mobile";
  const locationText =
    profile.location && typeof profile.location === "object"
      ? [profile.location.city, profile.location.country].filter(Boolean).join(", ")
      : "";

  return (
    <div className="space-y-3" data-testid="facebook-page-live-preview">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2 text-xs text-muted-foreground">
          <span className="inline-flex h-2 w-2 rounded-full bg-success" />
          <span>Live Facebook Page Preview</span>
          {preview.synced_at ? (
            <span className="opacity-75">· Synced {formatDateTime(preview.synced_at)}</span>
          ) : null}
        </div>
        <ViewportSwitch viewport={viewport} onChange={setViewport} />
      </div>

      <div
        className={`mx-auto overflow-hidden rounded-2xl border border-border bg-card shadow-sm transition-all ${
          isMobile ? "max-w-[390px]" : "w-full"
        }`}
      >
        {/* Cover Banner */}
        <div className="relative h-44 sm:h-56 w-full overflow-hidden bg-gradient-to-r from-[#1877F2] via-[#1b64d8] to-[#0a3c9e]">
          {profile.cover_url ? (
            // eslint-disable-next-line @next/next/no-img-element
            <img
              src={profile.cover_url}
              alt={`${profile.name} cover`}
              className="h-full w-full object-cover"
            />
          ) : (
            <div className="flex h-full items-center justify-center text-white/25 font-heading text-3xl font-bold tracking-tight">
              {profile.name}
            </div>
          )}
          <div className="absolute inset-x-0 bottom-0 h-20 bg-gradient-to-t from-black/45 to-transparent" />
        </div>

        {/* Profile Header Bar */}
        <div className="px-5 pb-4">
          <div className="flex flex-wrap items-end justify-between gap-4 -mt-12 relative z-10">
            <div className="flex flex-wrap items-end gap-4">
              <div className="h-24 w-24 sm:h-28 sm:w-28 overflow-hidden rounded-full border-4 border-card bg-[#1877F2] shadow-md flex items-center justify-center text-white font-heading text-3xl font-bold shrink-0">
                {profile.picture_url ? (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img
                    src={profile.picture_url}
                    alt={profile.name}
                    className="h-full w-full object-cover"
                  />
                ) : (
                  profile.name.slice(0, 1).toUpperCase()
                )}
              </div>
              <div className="pb-1">
                <div className="flex items-center gap-1.5">
                  <h2 className="font-heading text-xl font-bold text-foreground">
                    {profile.name}
                  </h2>
                  {profile.verification_status === "blue_verified" ? (
                    <BadgeCheck className="h-5 w-5 text-[#1877F2]" />
                  ) : null}
                </div>
                <p className="text-xs text-muted-foreground">
                  {profile.category || "Business Page"}
                  {profile.username ? ` · @${profile.username}` : ""}
                </p>
                <div className="mt-1 flex flex-wrap items-center gap-3 text-xs font-medium text-foreground">
                  <span>{compactNum(profile.followers_count)} followers</span>
                  <span className="text-muted-foreground">·</span>
                  <span>{compactNum(profile.fan_count)} likes</span>
                </div>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2 pb-1">
              <a
                href={`https://m.me/${profile.username || profile.id}`}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1.5 rounded-lg bg-[#1877F2] px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-[#166FE5]"
              >
                <MessageCircle className="h-3.5 w-3.5" /> Message
              </a>
              {profile.website ? (
                <a
                  href={profile.website.startsWith("http") ? profile.website : `https://${profile.website}`}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1.5 rounded-lg border border-border bg-surface-subtle px-3 py-1.5 text-xs font-semibold text-foreground hover:bg-muted"
                >
                  <ShoppingBag className="h-3.5 w-3.5" /> Shop Now
                </a>
              ) : null}
              <a
                href={profile.link}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1 rounded-lg border border-border px-2.5 py-1.5 text-xs text-muted-foreground hover:text-foreground"
              >
                <ExternalLink className="h-3.5 w-3.5" />
              </a>
            </div>
          </div>

          {/* Body: Intro Rail + Live Feed */}
          <div className={`mt-5 grid gap-5 ${isMobile ? "grid-cols-1" : "lg:grid-cols-12"}`}>
            {/* Intro / About Card */}
            <div className={isMobile ? "" : "lg:col-span-4"}>
              <div className="rounded-xl border border-border bg-surface-subtle/40 p-4 space-y-3 text-xs">
                <h3 className="font-semibold text-foreground text-sm">Intro</h3>
                {profile.about || profile.description ? (
                  <p className="text-foreground-secondary leading-relaxed">
                    {profile.about || profile.description}
                  </p>
                ) : (
                  <p className="italic text-muted-foreground">No Page bio set yet.</p>
                )}
                <div className="space-y-2 border-t border-border pt-2.5 text-muted-foreground">
                  {profile.category ? (
                    <div className="flex items-center gap-2">
                      <Info className="h-3.5 w-3.5 shrink-0" />
                      <span>Page · {profile.category}</span>
                    </div>
                  ) : null}
                  {locationText ? (
                    <div className="flex items-center gap-2">
                      <MapPin className="h-3.5 w-3.5 shrink-0" />
                      <span>{locationText}</span>
                    </div>
                  ) : null}
                  {profile.phone ? (
                    <div className="flex items-center gap-2">
                      <Phone className="h-3.5 w-3.5 shrink-0" />
                      <span>{profile.phone}</span>
                    </div>
                  ) : null}
                  {profile.website ? (
                    <div className="flex items-center gap-2 truncate">
                      <Globe className="h-3.5 w-3.5 shrink-0" />
                      <span className="truncate text-[#1877F2]">{profile.website}</span>
                    </div>
                  ) : null}
                </div>
              </div>
            </div>

            {/* Live Feed Posts */}
            <div className={`space-y-3.5 ${isMobile ? "" : "lg:col-span-8"}`}>
              {preview.posts.length === 0 ? (
                <div className="rounded-xl border border-dashed border-border py-12 text-center text-xs text-muted-foreground">
                  No published posts on this Facebook Page yet. Create your first post in the Composer!
                </div>
              ) : (
                preview.posts.map((post) => (
                  <div
                    key={post.id}
                    className="overflow-hidden rounded-xl border border-border bg-background"
                  >
                    <div className="flex items-center justify-between gap-2 px-4 pt-3.5">
                      <div className="flex items-center gap-2.5">
                        <div className="h-9 w-9 overflow-hidden rounded-full bg-[#1877F2]/15 text-[#1877F2] flex items-center justify-center text-xs font-bold shrink-0">
                          {profile.picture_url ? (
                            // eslint-disable-next-line @next/next/no-img-element
                            <img
                              src={profile.picture_url}
                              alt={profile.name}
                              className="h-full w-full object-cover"
                            />
                          ) : (
                            profile.name.slice(0, 1).toUpperCase()
                          )}
                        </div>
                        <div>
                          <p className="text-xs font-semibold text-foreground">{profile.name}</p>
                          <p className="text-[11px] text-muted-foreground">
                            {post.created_time ? formatDateTime(post.created_time) : "Just now"}
                          </p>
                        </div>
                      </div>
                      <div className="flex items-center gap-1">
                        {post.permalink_url ? (
                          <a
                            href={post.permalink_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="rounded p-1 text-muted-foreground hover:bg-surface-subtle hover:text-foreground"
                            aria-label="Open on Facebook"
                          >
                            <ExternalLink className="h-3.5 w-3.5" />
                          </a>
                        ) : null}
                        {canEdit && onDeletePost ? (
                          <button
                            type="button"
                            onClick={() => onDeletePost(post.id)}
                            className="rounded p-1 text-muted-foreground hover:bg-destructive/10 hover:text-destructive"
                            aria-label="Delete Facebook post"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </button>
                        ) : null}
                      </div>
                    </div>

                    {post.message ? (
                      <p className="whitespace-pre-line px-4 py-3 text-xs leading-relaxed text-foreground">
                        {post.message}
                      </p>
                    ) : null}

                    {post.full_picture ? (
                      // eslint-disable-next-line @next/next/no-img-element
                      <img
                        src={post.full_picture}
                        alt="Post attachment"
                        className="max-h-80 w-full border-y border-border object-cover"
                      />
                    ) : null}

                    <div className="flex items-center justify-between border-t border-border px-4 py-2.5 text-[11px] text-muted-foreground">
                      <div className="flex items-center gap-4">
                        <span className="inline-flex items-center gap-1">
                          <ThumbsUp className="h-3.5 w-3.5 text-[#1877F2]" />
                          {compactNum(post.reactions_count)}
                        </span>
                        <span className="inline-flex items-center gap-1">
                          <MessageCircle className="h-3.5 w-3.5" />
                          {compactNum(post.comments_count)} comments
                        </span>
                        <span className="inline-flex items-center gap-1">
                          <Share2 className="h-3.5 w-3.5" />
                          {compactNum(post.shares_count)}
                        </span>
                      </div>
                      {onOpenComments ? (
                        <Button
                          size="sm"
                          variant="ghost"
                          className="h-7 px-2 text-xs text-[#1877F2]"
                          onClick={() => onOpenComments(post.id)}
                        >
                          Moderate Comments
                        </Button>
                      ) : null}
                    </div>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

/* ============================================================================
 * 2. INSTAGRAM BUSINESS 3-COLUMN GRID LIVE PREVIEW
 * ========================================================================== */
export function InstagramLivePreviewCard({
  preview,
  onSelectMediaComments,
}: {
  preview: InstagramLivePreview;
  onSelectMediaComments?: (mediaId: string) => void;
}) {
  const [viewport, setViewport] = useState<"desktop" | "mobile">("desktop");
  const profile = preview.profile;
  if (!profile) return null;

  return (
    <div className="space-y-3" data-testid="instagram-live-preview">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2 text-xs text-muted-foreground">
          <span className="inline-flex h-2 w-2 rounded-full bg-fuchsia-500" />
          <span>Live Instagram Profile & 3-Column Grid Preview</span>
        </div>
        <ViewportSwitch viewport={viewport} onChange={setViewport} />
      </div>

      <div
        className={`mx-auto overflow-hidden rounded-2xl border border-border bg-card p-5 shadow-sm transition-all ${
          viewport === "mobile" ? "max-w-[390px]" : "w-full"
        }`}
      >
        <div className="flex flex-wrap items-center gap-5 border-b border-border pb-5">
          {/* Instagram Gradient Ring */}
          <div className="rounded-full bg-gradient-to-tr from-amber-400 via-fuchsia-500 to-purple-600 p-[3px] shrink-0">
            <div className="h-20 w-20 overflow-hidden rounded-full border-2 border-card bg-muted flex items-center justify-center font-heading text-2xl font-bold text-foreground">
              {profile.profile_picture_url ? (
                // eslint-disable-next-line @next/next/no-img-element
                <img
                  src={profile.profile_picture_url}
                  alt={profile.username}
                  className="h-full w-full object-cover"
                />
              ) : (
                profile.username.slice(0, 1).toUpperCase()
              )}
            </div>
          </div>

          <div className="min-w-0 flex-1 space-y-2">
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="font-heading text-lg font-bold text-foreground">
                @{profile.username}
              </h2>
              {profile.link ? (
                <a
                  href={profile.link}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1 rounded-lg bg-gradient-to-r from-fuchsia-600 to-pink-500 px-3 py-1 text-[11px] font-semibold text-white"
                >
                  Open Instagram <ExternalLink className="h-3 w-3" />
                </a>
              ) : null}
            </div>
            <div className="flex flex-wrap items-center gap-5 text-xs">
              <span>
                <strong className="font-semibold text-foreground">
                  {compactNum(profile.media_count)}
                </strong>{" "}
                <span className="text-muted-foreground">posts</span>
              </span>
              <span>
                <strong className="font-semibold text-foreground">
                  {compactNum(profile.followers_count)}
                </strong>{" "}
                <span className="text-muted-foreground">followers</span>
              </span>
              <span>
                <strong className="font-semibold text-foreground">
                  {compactNum(profile.follows_count)}
                </strong>{" "}
                <span className="text-muted-foreground">following</span>
              </span>
            </div>
            <div className="text-xs space-y-0.5">
              <p className="font-semibold text-foreground">{profile.name}</p>
              {profile.biography ? (
                <p className="whitespace-pre-line text-foreground-secondary">
                  {profile.biography}
                </p>
              ) : null}
              {profile.website ? (
                <p className="text-primary truncate">{profile.website}</p>
              ) : null}
            </div>
          </div>
        </div>

        {/* 3-Column Visual Grid */}
        <div className="mt-4">
          {preview.media.length === 0 ? (
            <p className="py-10 text-center text-xs text-muted-foreground">
              No Instagram posts synced yet. Publish a photo, carousel, or reel to see it appear here.
            </p>
          ) : (
            <div className="grid grid-cols-3 gap-1.5 sm:gap-2.5">
              {preview.media.map((m) => (
                <div
                  key={m.id}
                  onClick={() => onSelectMediaComments?.(m.id)}
                  className="group relative aspect-square cursor-pointer overflow-hidden rounded-lg border border-border bg-muted"
                >
                  {m.thumbnail_url ? (
                    // eslint-disable-next-line @next/next/no-img-element
                    <img
                      src={m.thumbnail_url}
                      alt={m.caption || "Instagram media"}
                      className="h-full w-full object-cover transition-transform duration-300 group-hover:scale-105"
                    />
                  ) : (
                    <div className="flex h-full items-center justify-center p-2 text-center text-[11px] text-muted-foreground">
                      {m.caption.slice(0, 60) || m.media_type}
                    </div>
                  )}
                  {m.media_type === "CAROUSEL_ALBUM" ? (
                    <Layers className="absolute right-2 top-2 h-4 w-4 text-white drop-shadow" />
                  ) : m.media_type === "VIDEO" ? (
                    <Film className="absolute right-2 top-2 h-4 w-4 text-white drop-shadow" />
                  ) : null}
                  <div className="absolute inset-0 flex items-center justify-center gap-4 bg-black/55 opacity-0 transition-opacity group-hover:opacity-100 text-xs font-semibold text-white">
                    <span className="inline-flex items-center gap-1">
                      <Heart className="h-3.5 w-3.5 fill-white" /> {compactNum(m.like_count)}
                    </span>
                    <span className="inline-flex items-center gap-1">
                      <MessageCircle className="h-3.5 w-3.5 fill-white" />{" "}
                      {compactNum(m.comments_count)}
                    </span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

/* ============================================================================
 * 3. THREADS PROFILE & STREAM LIVE PREVIEW
 * ========================================================================== */
export function ThreadsLivePreviewCard({
  preview,
  onSelectThreadReplies,
}: {
  preview: ThreadsLivePreview;
  onSelectThreadReplies?: (threadId: string) => void;
}) {
  const [viewport, setViewport] = useState<"desktop" | "mobile">("desktop");
  const profile = preview.profile;
  if (!profile) return null;

  return (
    <div className="space-y-3" data-testid="threads-live-preview">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2 text-xs text-muted-foreground">
          <span className="inline-flex h-2 w-2 rounded-full bg-foreground" />
          <span>Live Threads Profile & Stream Preview</span>
        </div>
        <ViewportSwitch viewport={viewport} onChange={setViewport} />
      </div>

      <div
        className={`mx-auto overflow-hidden rounded-2xl border border-border bg-card p-5 shadow-sm transition-all ${
          viewport === "mobile" ? "max-w-[390px]" : "max-w-2xl"
        }`}
      >
        <div className="flex items-start justify-between gap-4 border-b border-border pb-4">
          <div className="space-y-1.5">
            <div className="flex items-center gap-1.5">
              <h2 className="font-heading text-xl font-bold text-foreground">
                {profile.name}
              </h2>
              {profile.is_verified ? (
                <BadgeCheck className="h-4 w-4 text-[#1877F2]" />
              ) : null}
            </div>
            <p className="text-xs text-muted-foreground">
              @{profile.username} ·{" "}
              <span className="rounded-full bg-surface-subtle px-2 py-0.5 text-[10px]">
                threads.net
              </span>
            </p>
            {profile.threads_biography ? (
              <p className="pt-1 text-xs leading-relaxed text-foreground-secondary">
                {profile.threads_biography}
              </p>
            ) : null}
            <p className="text-xs text-muted-foreground pt-1">
              {compactNum(preview.insights?.followers_count)} followers ·{" "}
              {compactNum(preview.insights?.views)} views
            </p>
          </div>
          <div className="h-16 w-16 overflow-hidden rounded-full border border-border bg-muted flex items-center justify-center font-heading text-xl font-bold shrink-0">
            {profile.threads_profile_picture_url ? (
              // eslint-disable-next-line @next/next/no-img-element
              <img
                src={profile.threads_profile_picture_url}
                alt={profile.username}
                className="h-full w-full object-cover"
              />
            ) : (
              profile.username.slice(0, 1).toUpperCase()
            )}
          </div>
        </div>

        <div className="divide-y divide-border">
          {preview.threads.length === 0 ? (
            <p className="py-10 text-center text-xs text-muted-foreground">
              No Threads posts published yet. Start a thread from the Composer!
            </p>
          ) : (
            preview.threads.map((t) => (
              <div key={t.id} className="flex gap-3 py-4">
                <div className="h-9 w-9 overflow-hidden rounded-full bg-muted flex items-center justify-center text-xs font-bold shrink-0">
                  {profile.threads_profile_picture_url ? (
                    // eslint-disable-next-line @next/next/no-img-element
                    <img
                      src={profile.threads_profile_picture_url}
                      alt={profile.username}
                      className="h-full w-full object-cover"
                    />
                  ) : (
                    profile.username.slice(0, 1).toUpperCase()
                  )}
                </div>
                <div className="min-w-0 flex-1 space-y-2">
                  <div className="flex items-center justify-between gap-2 text-xs">
                    <span className="font-semibold text-foreground">@{t.username}</span>
                    <span className="text-[11px] text-muted-foreground">
                      {t.timestamp ? formatDateTime(t.timestamp) : ""}
                    </span>
                  </div>
                  {t.text ? (
                    <p className="whitespace-pre-line text-xs leading-relaxed text-foreground">
                      {t.text}
                    </p>
                  ) : null}
                  {t.media_url ? (
                    // eslint-disable-next-line @next/next/no-img-element
                    <img
                      src={t.media_url}
                      alt="Thread attachment"
                      className="max-h-72 w-full rounded-xl border border-border object-cover"
                    />
                  ) : null}
                  <div className="flex items-center justify-between pt-1 text-muted-foreground">
                    <div className="flex items-center gap-4 text-xs">
                      <Heart className="h-3.5 w-3.5" />
                      <MessageCircle className="h-3.5 w-3.5" />
                      <Repeat2 className="h-3.5 w-3.5" />
                    </div>
                    {onSelectThreadReplies ? (
                      <Button
                        size="sm"
                        variant="ghost"
                        className="h-6 px-2 text-[11px]"
                        onClick={() => onSelectThreadReplies(t.id)}
                      >
                        View Replies
                      </Button>
                    ) : null}
                  </div>
                </div>
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
}

/* ============================================================================
 * 4. WHATSAPP BUSINESS PROFILE & CHAT BUBBLE LIVE PREVIEW
 * ========================================================================== */
export function WhatsAppLivePreviewCard({ preview }: { preview: WhatsAppLivePreview }) {
  const profile = preview.profile;
  if (!profile) return null;

  const qualityColor =
    profile.quality_rating === "GREEN"
      ? "bg-emerald-500/15 text-emerald-600 dark:text-emerald-400"
      : profile.quality_rating === "YELLOW"
        ? "bg-amber-500/15 text-amber-600"
        : "bg-destructive/15 text-destructive";

  return (
    <div className="grid gap-5 lg:grid-cols-12" data-testid="whatsapp-live-preview">
      {/* Business Profile Card */}
      <div className="lg:col-span-6 overflow-hidden rounded-2xl border border-border bg-card shadow-sm">
        <div className="bg-gradient-to-r from-[#075E54] to-[#128C7E] px-5 py-4 text-white">
          <div className="flex items-center gap-3.5">
            <div className="h-14 w-14 overflow-hidden rounded-full border-2 border-white/40 bg-white/15 flex items-center justify-center font-heading text-xl font-bold shrink-0">
              {profile.profile_picture_url ? (
                // eslint-disable-next-line @next/next/no-img-element
                <img
                  src={profile.profile_picture_url}
                  alt={profile.verified_name}
                  className="h-full w-full object-cover"
                />
              ) : (
                (profile.verified_name || "W").slice(0, 1).toUpperCase()
              )}
            </div>
            <div className="min-w-0">
              <div className="flex items-center gap-1.5">
                <h3 className="truncate font-heading text-base font-bold">
                  {profile.verified_name || "WhatsApp Business"}
                </h3>
                <BadgeCheck className="h-4 w-4 text-[#25D366] shrink-0" />
              </div>
              <p className="font-mono text-xs text-white/85">
                {profile.display_phone_number || profile.phone_number_id}
              </p>
            </div>
          </div>
        </div>

        <div className="space-y-3 p-5 text-xs">
          <div className="flex flex-wrap gap-2">
            <span className={`rounded-full px-2.5 py-0.5 font-semibold ${qualityColor}`}>
              Quality: {profile.quality_rating || "GREEN"}
            </span>
            <span className="rounded-full bg-surface-subtle px-2.5 py-0.5 font-medium text-muted-foreground border border-border">
              {profile.messaging_limit_tier || "TIER_1K"}
            </span>
            <span className="rounded-full bg-surface-subtle px-2.5 py-0.5 font-medium text-muted-foreground border border-border">
              {profile.vertical || "RETAIL"}
            </span>
          </div>

          {profile.about ? (
            <div>
              <p className="text-[11px] font-semibold uppercase text-muted-foreground">About</p>
              <p className="mt-0.5 text-foreground">{profile.about}</p>
            </div>
          ) : null}

          {profile.description ? (
            <div>
              <p className="text-[11px] font-semibold uppercase text-muted-foreground">
                Description
              </p>
              <p className="mt-0.5 text-foreground-secondary leading-relaxed">
                {profile.description}
              </p>
            </div>
          ) : null}

          <div className="space-y-1.5 border-t border-border pt-3 text-muted-foreground">
            {profile.address ? (
              <p className="flex items-center gap-2">
                <MapPin className="h-3.5 w-3.5 shrink-0" /> {profile.address}
              </p>
            ) : null}
            {profile.websites?.[0] ? (
              <p className="flex items-center gap-2 text-[#128C7E] truncate">
                <Globe className="h-3.5 w-3.5 shrink-0" /> {profile.websites[0]}
              </p>
            ) : null}
          </div>

          {sanitizeExternalUrl(profile.wa_me_url) ? (
            <a
              href={sanitizeExternalUrl(profile.wa_me_url) || "#"}
              target="_blank"
              rel="noopener noreferrer"
              className="mt-2 inline-flex w-full items-center justify-center gap-2 rounded-xl bg-[#25D366] px-4 py-2 text-xs font-semibold text-white hover:bg-[#1ebe5d]"
            >
              <MessageCircle className="h-4 w-4" /> Open Live WhatsApp Chat
            </a>
          ) : null}
        </div>
      </div>

      {/* Interactive WhatsApp Chat Preview */}
      <div className="lg:col-span-6 overflow-hidden rounded-2xl border border-border bg-[#efeae2] dark:bg-zinc-900 shadow-sm flex flex-col">
        <div className="flex items-center gap-2.5 bg-[#075E54] px-4 py-3 text-white">
          <div className="h-8 w-8 rounded-full bg-white/20 flex items-center justify-center text-xs font-bold">
            {(profile.verified_name || "S").slice(0, 1).toUpperCase()}
          </div>
          <div>
            <p className="text-xs font-semibold">{profile.verified_name || "Your Store"}</p>
            <p className="text-[10px] text-white/75">Official Business Account · Automated Alerts</p>
          </div>
        </div>
        <div className="flex-1 space-y-3 p-4 text-xs">
          <div className="ml-auto max-w-[85%] rounded-2xl rounded-tr-sm bg-[#d9fdd3] dark:bg-emerald-950/80 px-3.5 py-2.5 text-zinc-900 dark:text-zinc-100 shadow-xs">
            <p className="font-semibold text-[11px] text-emerald-700 dark:text-emerald-400">
              Order Confirmation ({preview.notifications.order_confirmed_template})
            </p>
            <p className="mt-1 leading-relaxed">
              Hi Customer! Your order <strong>#EC-84920A</strong> has been confirmed. Total:{" "}
              <strong>৳ 1,450.00</strong>. Thank you for shopping with{" "}
              {profile.verified_name || "us"}!
            </p>
            <div className="mt-1 flex items-center justify-end gap-1 text-[10px] text-muted-foreground">
              <span>11:24 AM</span>
              <CheckCheck className="h-3.5 w-3.5 text-sky-500" />
            </div>
          </div>

          <div className="ml-auto max-w-[85%] rounded-2xl rounded-tr-sm bg-[#d9fdd3] dark:bg-emerald-950/80 px-3.5 py-2.5 text-zinc-900 dark:text-zinc-100 shadow-xs">
            <p className="font-semibold text-[11px] text-emerald-700 dark:text-emerald-400">
              Courier Dispatched ({preview.notifications.order_shipped_template})
            </p>
            <p className="mt-1 leading-relaxed">
              Your parcel for <strong>#EC-84920A</strong> is on the way via{" "}
              <strong>SteadFast Courier</strong>. Tracking code:{" "}
              <span className="font-mono">SF-9948210</span>.
            </p>
            <div className="mt-1 flex items-center justify-end gap-1 text-[10px] text-muted-foreground">
              <span>2:10 PM</span>
              <CheckCheck className="h-3.5 w-3.5 text-sky-500" />
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
