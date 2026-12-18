"use client";

import { useEffect, useMemo, useState } from "react";
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useDebouncedValue } from "@/lib/hooks/use-debounced-value";
import { toast } from "sonner";
import {
  Bot,
  Check,
  CheckCheck,
  CheckCircle2,
  MessageSquare,
  RotateCcw,
  Search,
  Send,
} from "lucide-react";
import { metaApi, type MetaInboxChannel } from "@/lib/api/modules/meta.api";
import { queryKeys } from "@/lib/api/query-keys";
import { ApiError } from "@/lib/api/errors";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { PluginBrandIcon } from "@/components/integrations/plugin-brand-icon";
import { formatDateTime } from "@/lib/utils/format";

const CHANNEL_FILTERS: Array<{ value: "" | MetaInboxChannel; label: string }> = [
  { value: "", label: "All Channels" },
  { value: "facebook_messenger", label: "Messenger" },
  { value: "instagram_dm", label: "Instagram DM" },
  { value: "whatsapp", label: "WhatsApp" },
];

export function MetaUnifiedInbox({
  defaultChannel = "",
  canEdit,
}: {
  defaultChannel?: "" | MetaInboxChannel;
  canEdit: boolean;
}) {
  const queryClient = useQueryClient();
  const [channelFilter, setChannelFilter] = useState<"" | MetaInboxChannel>(defaultChannel);
  const [statusFilter, setStatusFilter] = useState<"" | "open" | "resolved">("");
  const [search, setSearch] = useState("");
  const debouncedSearch = useDebouncedValue(search, 250);
  const [selectedThreadId, setSelectedThreadId] = useState<string | null>(null);
  const [replyText, setReplyText] = useState("");

  const { data: threadsData, isLoading } = useQuery({
    queryKey: queryKeys.meta.inboxThreads({
      channelFilter,
      statusFilter,
      search: debouncedSearch,
    }),
    queryFn: () =>
      metaApi.listInboxThreads({
        channel: channelFilter || undefined,
        status: statusFilter || undefined,
        search: debouncedSearch.trim() || undefined,
      }),
    placeholderData: keepPreviousData,
  });

  const threads = useMemo(() => threadsData?.items ?? [], [threadsData?.items]);

  useEffect(() => {
    const first = threads[0];
    if (!selectedThreadId && first) {
      setSelectedThreadId(first.id);
    }
  }, [threads, selectedThreadId]);

  const { data: messagesData } = useQuery({
    queryKey: queryKeys.meta.inboxMessages(selectedThreadId ?? ""),
    queryFn: () => metaApi.listInboxMessages(selectedThreadId!),
    enabled: Boolean(selectedThreadId),
  });

  const sendMut = useMutation({
    mutationFn: () => metaApi.sendInboxReply(selectedThreadId!, replyText),
    onSuccess: () => {
      setReplyText("");
      queryClient.invalidateQueries({ queryKey: ["meta", "inbox"] });
      queryClient.invalidateQueries({ queryKey: queryKeys.meta.overview });
    },
    onError: (err) =>
      toast.error(err instanceof ApiError ? err.message : "Failed to send message."),
  });

  const statusMut = useMutation({
    mutationFn: ({ id, status }: { id: string; status: "open" | "resolved" }) =>
      metaApi.updateInboxThread(id, { status }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["meta", "inbox"] });
      toast.success("Conversation updated.");
    },
  });

  const activeThread = messagesData?.thread ?? threads.find((t) => t.id === selectedThreadId);

  return (
    <Card className="overflow-hidden">
      <div className="grid min-h-[540px] lg:grid-cols-12">
        {/* Left: Thread List */}
        <div className="flex flex-col border-b border-border lg:col-span-4 lg:border-b-0 lg:border-r">
          <div className="space-y-2.5 border-b border-border p-3.5">
            <div className="flex flex-wrap gap-1">
              {CHANNEL_FILTERS.map((f) => (
                <button
                  key={f.value || "all"}
                  type="button"
                  onClick={() => setChannelFilter(f.value)}
                  className={`rounded-lg px-2.5 py-1 text-[11px] font-medium transition-colors ${
                    channelFilter === f.value
                      ? "bg-primary text-primary-foreground"
                      : "bg-surface-subtle text-muted-foreground hover:text-foreground"
                  }`}
                >
                  {f.label}
                </button>
              ))}
            </div>
            <div className="flex gap-2">
              <div className="relative flex-1">
                <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-muted-foreground" />
                <Input
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Search conversations..."
                  className="h-8 pl-8 text-xs"
                />
              </div>
              <Select
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value as "" | "open" | "resolved")}
                className="h-8 w-28 text-xs"
                aria-label="Filter thread status"
              >
                <option value="">All</option>
                <option value="open">Open</option>
                <option value="resolved">Resolved</option>
              </Select>
            </div>
          </div>

          <div className="flex-1 divide-y divide-border overflow-y-auto max-h-[500px]">
            {isLoading ? (
              <p className="p-6 text-center text-xs text-muted-foreground">Loading inbox...</p>
            ) : threads.length === 0 ? (
              <div className="p-8 text-center text-xs text-muted-foreground space-y-2">
                <MessageSquare className="mx-auto h-8 w-8 opacity-40" />
                <p>No conversations yet.</p>
                <p className="text-[11px]">
                  Inbound Messenger, Instagram DMs, and WhatsApp chats arrive here in real time via Meta Webhooks.
                </p>
              </div>
            ) : (
              threads.map((t) => {
                const selected = t.id === selectedThreadId;
                return (
                  <button
                    key={t.id}
                    type="button"
                    onClick={() => setSelectedThreadId(t.id)}
                    className={`flex w-full items-start gap-2.5 p-3.5 text-left transition-colors ${
                      selected ? "bg-primary-soft/25" : "hover:bg-surface-subtle/50"
                    }`}
                  >
                    <PluginBrandIcon slug={t.channel} size="sm" />
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center justify-between gap-2">
                        <p className="truncate text-xs font-semibold text-foreground">
                          {t.sender_name}
                        </p>
                        {t.unread_count > 0 ? (
                          <span className="inline-flex h-5 min-w-5 items-center justify-center rounded-full bg-primary px-1.5 text-[10px] font-bold text-primary-foreground">
                            {t.unread_count}
                          </span>
                        ) : null}
                      </div>
                      <p className="truncate text-[11px] text-muted-foreground mt-0.5">
                        {t.last_message_preview || "No messages"}
                      </p>
                      <p className="text-[10px] text-muted-foreground/80 mt-0.5">
                        {t.last_message_at ? formatDateTime(t.last_message_at) : ""}
                      </p>
                    </div>
                  </button>
                );
              })
            )}
          </div>
        </div>

        {/* Right: Active Conversation */}
        <div className="flex flex-col lg:col-span-8">
          {!activeThread ? (
            <div className="flex flex-1 items-center justify-center p-10 text-xs text-muted-foreground">
              Select a conversation to view messages and reply.
            </div>
          ) : (
            <>
              <div className="flex items-center justify-between gap-3 border-b border-border px-4 py-3">
                <div className="flex items-center gap-2.5 min-w-0">
                  <PluginBrandIcon slug={activeThread.channel} size="sm" />
                  <div className="min-w-0">
                    <p className="truncate text-sm font-semibold text-foreground">
                      {activeThread.sender_name}
                    </p>
                    <p className="truncate text-[11px] text-muted-foreground">
                      {activeThread.sender_handle || activeThread.external_user_id}
                    </p>
                  </div>
                </div>
                {canEdit ? (
                  <Button
                    size="sm"
                    variant="outline"
                    className="h-7 gap-1 text-xs"
                    onClick={() =>
                      statusMut.mutate({
                        id: activeThread.id,
                        status: activeThread.status === "open" ? "resolved" : "open",
                      })
                    }
                  >
                    {activeThread.status === "open" ? (
                      <>
                        <CheckCircle2 className="h-3.5 w-3.5 text-success" /> Mark Resolved
                      </>
                    ) : (
                      <>
                        <RotateCcw className="h-3.5 w-3.5" /> Reopen
                      </>
                    )}
                  </Button>
                ) : null}
              </div>

              <div className="flex-1 space-y-3 overflow-y-auto bg-surface-subtle/25 p-4 max-h-[420px]">
                {(messagesData?.items ?? []).map((m) => {
                  const isInbound = m.direction === "inbound";
                  return (
                    <div
                      key={m.id}
                      className={`flex ${isInbound ? "justify-start" : "justify-end"}`}
                    >
                      <div
                        className={`max-w-[78%] rounded-2xl px-3.5 py-2 text-xs shadow-xs ${
                          isInbound
                            ? "rounded-tl-sm border border-border bg-card text-foreground"
                            : m.direction === "auto_reply"
                              ? "rounded-tr-sm border border-primary/30 bg-primary-soft/30 text-foreground"
                              : "rounded-tr-sm bg-primary text-primary-foreground"
                        }`}
                      >
                        {m.direction === "auto_reply" ? (
                          <p className="mb-1 inline-flex items-center gap-1 text-[10px] font-semibold text-primary">
                            <Bot className="h-3 w-3" /> Auto-Reply
                          </p>
                        ) : null}
                        <p className="whitespace-pre-line leading-relaxed">{m.text}</p>
                        <div className="mt-1 flex items-center justify-end gap-1 text-[10px] opacity-75">
                          <span>{formatDateTime(m.sent_at)}</span>
                          {!isInbound ? (
                            m.delivery_status === "read" || m.delivery_status === "delivered" ? (
                              <CheckCheck className="h-3 w-3" />
                            ) : (
                              <Check className="h-3 w-3" />
                            )
                          ) : null}
                        </div>
                      </div>
                    </div>
                  );
                })}
              </div>

              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  if (!replyText.trim()) return;
                  sendMut.mutate();
                }}
                className="flex items-center gap-2 border-t border-border p-3"
              >
                <Input
                  value={replyText}
                  onChange={(e) => setReplyText(e.target.value)}
                  placeholder={`Reply to ${activeThread.sender_name}...`}
                  disabled={!canEdit || sendMut.isPending}
                />
                <Button
                  type="submit"
                  size="sm"
                  disabled={!canEdit || !replyText.trim() || sendMut.isPending}
                  className="gap-1.5"
                >
                  <Send className="h-3.5 w-3.5" /> Send
                </Button>
              </form>
            </>
          )}
        </div>
      </div>
    </Card>
  );
}
