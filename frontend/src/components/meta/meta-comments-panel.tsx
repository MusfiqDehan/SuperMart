"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Eye, EyeOff, MessageCircle, Send, Trash2 } from "lucide-react";
import { metaApi } from "@/lib/api/modules/meta.api";
import { queryKeys } from "@/lib/api/query-keys";
import { ApiError } from "@/lib/api/errors";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { formatDateTime } from "@/lib/utils/format";

export function MetaCommentsPanel({
  channel,
  posts,
  initialPostId,
  canEdit,
}: {
  channel: "facebook_page" | "instagram" | "threads";
  posts: Array<{ id: string; label: string; created_time?: string }>;
  initialPostId?: string | null;
  canEdit: boolean;
}) {
  const queryClient = useQueryClient();
  const [selectedPostId, setSelectedPostId] = useState<string>(
    initialPostId || posts[0]?.id || ""
  );
  const [replyDrafts, setReplyDrafts] = useState<Record<string, string>>({});

  const activePostId = selectedPostId || posts[0]?.id || "";

  const { data, isLoading } = useQuery({
    queryKey: queryKeys.meta.comments(channel, activePostId),
    queryFn: () => metaApi.listComments(channel, activePostId),
    enabled: Boolean(activePostId),
  });

  const replyMut = useMutation({
    mutationFn: ({ commentId, message }: { commentId: string; message: string }) =>
      metaApi.replyComment(channel, commentId, message),
    onSuccess: (_, vars) => {
      toast.success("Reply posted!");
      setReplyDrafts((prev) => ({ ...prev, [vars.commentId]: "" }));
      queryClient.invalidateQueries({
        queryKey: queryKeys.meta.comments(channel, activePostId),
      });
    },
    onError: (err) =>
      toast.error(err instanceof ApiError ? err.message : "Could not send reply."),
  });

  const hideMut = useMutation({
    mutationFn: ({ commentId, isHidden }: { commentId: string; isHidden: boolean }) =>
      metaApi.toggleCommentHidden(channel, commentId, isHidden),
    onSuccess: () => {
      toast.success("Comment visibility updated.");
      queryClient.invalidateQueries({
        queryKey: queryKeys.meta.comments(channel, activePostId),
      });
    },
  });

  const deleteMut = useMutation({
    mutationFn: (commentId: string) => metaApi.deleteComment(channel, commentId),
    onSuccess: () => {
      toast.success("Comment deleted.");
      queryClient.invalidateQueries({
        queryKey: queryKeys.meta.comments(channel, activePostId),
      });
    },
  });

  return (
    <div className="grid gap-5 lg:grid-cols-12">
      <Card className="lg:col-span-4">
        <CardHeader className="pb-2">
          <CardTitle className="text-sm font-semibold">Select Post</CardTitle>
        </CardHeader>
        <CardContent className="space-y-2 max-h-[460px] overflow-y-auto">
          {posts.length === 0 ? (
            <p className="py-6 text-center text-xs text-muted-foreground">No posts found.</p>
          ) : (
            posts.map((p) => (
              <button
                key={p.id}
                type="button"
                onClick={() => setSelectedPostId(p.id)}
                className={`w-full rounded-xl border p-3 text-left text-xs transition-colors ${
                  activePostId === p.id
                    ? "border-primary bg-primary-soft/25"
                    : "border-border hover:bg-surface-subtle/50"
                }`}
              >
                <p className="line-clamp-2 font-medium text-foreground">
                  {p.label || `Post ${p.id}`}
                </p>
                {p.created_time ? (
                  <p className="mt-1 text-[10px] text-muted-foreground">
                    {formatDateTime(p.created_time)}
                  </p>
                ) : null}
              </button>
            ))
          )}
        </CardContent>
      </Card>

      <Card className="lg:col-span-8">
        <CardHeader className="pb-2">
          <CardTitle className="text-sm font-semibold">
            {channel === "threads" ? "Thread Replies" : "Comments Moderation"}
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          {!activePostId ? (
            <p className="py-10 text-center text-xs text-muted-foreground">
              Select a post to load comments.
            </p>
          ) : isLoading ? (
            <p className="py-10 text-center text-xs text-muted-foreground">
              Loading comments...
            </p>
          ) : (data?.items ?? []).length === 0 ? (
            <div className="py-10 text-center text-xs text-muted-foreground space-y-1">
              <MessageCircle className="mx-auto h-7 w-7 opacity-40" />
              <p>No comments on this post yet.</p>
            </div>
          ) : (
            (data?.items ?? []).map((c) => (
              <div
                key={c.id}
                className={`rounded-xl border p-3.5 space-y-2.5 text-xs ${
                  c.is_hidden ? "border-warning/40 bg-warning/5 opacity-80" : "border-border"
                }`}
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-semibold text-foreground">{c.author_name}</span>
                      {c.is_hidden ? (
                        <span className="rounded bg-warning/20 px-1.5 py-0.5 text-[10px] font-semibold text-warning">
                          Hidden
                        </span>
                      ) : null}
                    </div>
                    <p className="mt-1 text-foreground-secondary">{c.message}</p>
                    <p className="mt-1 text-[10px] text-muted-foreground">
                      {c.created_time ? formatDateTime(c.created_time) : ""}
                    </p>
                  </div>
                  {canEdit ? (
                    <div className="flex items-center gap-1">
                      <Button
                        size="icon"
                        variant="ghost"
                        className="h-7 w-7"
                        onClick={() =>
                          hideMut.mutate({ commentId: c.id, isHidden: !c.is_hidden })
                        }
                        aria-label={c.is_hidden ? "Unhide comment" : "Hide comment"}
                      >
                        {c.is_hidden ? (
                          <Eye className="h-3.5 w-3.5" />
                        ) : (
                          <EyeOff className="h-3.5 w-3.5" />
                        )}
                      </Button>
                      {channel !== "threads" ? (
                        <Button
                          size="icon"
                          variant="ghost"
                          className="h-7 w-7 text-destructive"
                          onClick={() => deleteMut.mutate(c.id)}
                          aria-label="Delete comment"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </Button>
                      ) : null}
                    </div>
                  ) : null}
                </div>

                {c.replies.length > 0 ? (
                  <div className="ml-4 space-y-1.5 border-l-2 border-border pl-3">
                    {c.replies.map((r) => (
                      <div key={r.id} className="rounded-lg bg-surface-subtle/60 p-2">
                        <span className="font-semibold text-foreground">{r.author_name}: </span>
                        <span className="text-foreground-secondary">{r.message}</span>
                      </div>
                    ))}
                  </div>
                ) : null}

                {canEdit ? (
                  <form
                    onSubmit={(e) => {
                      e.preventDefault();
                      const text = (replyDrafts[c.id] ?? "").trim();
                      if (!text) return;
                      replyMut.mutate({ commentId: c.id, message: text });
                    }}
                    className="flex gap-2 pt-1"
                  >
                    <Input
                      value={replyDrafts[c.id] ?? ""}
                      onChange={(e) =>
                        setReplyDrafts((prev) => ({ ...prev, [c.id]: e.target.value }))
                      }
                      placeholder="Write a public reply..."
                      className="h-8 text-xs"
                    />
                    <Button type="submit" size="sm" className="h-8 gap-1" disabled={replyMut.isPending}>
                      <Send className="h-3 w-3" /> Reply
                    </Button>
                  </form>
                ) : null}
              </div>
            ))
          )}
        </CardContent>
      </Card>
    </div>
  );
}
