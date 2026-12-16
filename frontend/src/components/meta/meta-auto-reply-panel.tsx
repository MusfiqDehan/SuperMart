"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Bot, Plus, Trash2 } from "lucide-react";
import { metaApi, type MetaInboxChannel } from "@/lib/api/modules/meta.api";
import { productsApi } from "@/lib/api/modules/products.api";
import { queryKeys } from "@/lib/api/query-keys";
import { ApiError } from "@/lib/api/errors";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import { Textarea } from "@/components/ui/textarea";
import { TimePicker } from "@/components/ui/date-time-picker";

const INBOX_CHANNELS: Array<{ id: MetaInboxChannel; label: string }> = [
  { id: "facebook_messenger", label: "Facebook Messenger" },
  { id: "instagram_dm", label: "Instagram DM" },
  { id: "whatsapp", label: "WhatsApp" },
];

export function MetaAutoReplyPanel({ canEdit }: { canEdit: boolean }) {
  const queryClient = useQueryClient();
  const [open, setOpen] = useState(false);
  const [name, setName] = useState("");
  const [ruleType, setRuleType] = useState<"welcome" | "keyword" | "away">("keyword");
  const [channels, setChannels] = useState<MetaInboxChannel[]>([
    "facebook_messenger",
    "instagram_dm",
    "whatsapp",
  ]);
  const [keywords, setKeywords] = useState("");
  const [matchMode, setMatchMode] = useState<"contains" | "exact">("contains");
  const [replyText, setReplyText] = useState(
    "Hi {customer_name}! Thanks for messaging {store_name}. Check out our store: {storefront_url}"
  );
  const [linkedProductId, setLinkedProductId] = useState("");
  const [startTime, setStartTime] = useState("22:00");
  const [endTime, setEndTime] = useState("08:00");

  const { data } = useQuery({
    queryKey: queryKeys.meta.autoReplies,
    queryFn: () => metaApi.listAutoReplies(),
  });

  const { data: productsData } = useQuery({
    queryKey: ["inventory", "products", "meta-autoreply"],
    queryFn: () => productsApi.list({ page_size: 40 }),
    enabled: open,
  });

  const createMut = useMutation({
    mutationFn: () =>
      metaApi.createAutoReply({
        name,
        rule_type: ruleType,
        channels,
        keywords: ruleType === "keyword" ? keywords : [],
        match_mode: matchMode,
        reply_text: replyText,
        linked_product_id: linkedProductId || null,
        schedule_start_time: ruleType === "away" ? startTime : null,
        schedule_end_time: ruleType === "away" ? endTime : null,
      }),
    onSuccess: () => {
      toast.success("Auto-reply rule saved!");
      setOpen(false);
      setName("");
      setKeywords("");
      queryClient.invalidateQueries({ queryKey: queryKeys.meta.autoReplies });
      queryClient.invalidateQueries({ queryKey: queryKeys.meta.overview });
    },
    onError: (err) =>
      toast.error(err instanceof ApiError ? err.message : "Could not create rule."),
  });

  const toggleMut = useMutation({
    mutationFn: ({ id, is_active }: { id: string; is_active: boolean }) =>
      metaApi.updateAutoReply(id, { is_active }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: queryKeys.meta.autoReplies });
    },
  });

  const deleteMut = useMutation({
    mutationFn: (id: string) => metaApi.deleteAutoReply(id),
    onSuccess: () => {
      toast.success("Rule deleted.");
      queryClient.invalidateQueries({ queryKey: queryKeys.meta.autoReplies });
    },
  });

  function toggleChannel(id: MetaInboxChannel) {
    setChannels((prev) =>
      prev.includes(id) ? prev.filter((c) => c !== id) : [...prev, id]
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-sm font-semibold text-foreground">
            Omnichannel Auto-Reply Automation
          </h3>
          <p className="text-xs text-muted-foreground">
            Automatically greet customers, answer keyword questions with live product prices & storefront links, or send away replies across Messenger, IG DM, and WhatsApp.
          </p>
        </div>
        {canEdit ? (
          <Button size="sm" onClick={() => setOpen(true)} className="gap-1.5">
            <Plus className="h-3.5 w-3.5" /> New Auto-Reply Rule
          </Button>
        ) : null}
      </div>

      <div className="grid gap-3 md:grid-cols-2">
        {(data?.items ?? []).length === 0 ? (
          <Card className="col-span-full">
            <CardContent className="py-10 text-center text-xs text-muted-foreground space-y-2">
              <Bot className="mx-auto h-7 w-7 opacity-40" />
              <p>No auto-reply rules configured yet.</p>
            </CardContent>
          </Card>
        ) : (
          (data?.items ?? []).map((rule) => (
            <Card key={rule.id}>
              <CardHeader className="flex flex-row items-start justify-between gap-2 pb-2">
                <div>
                  <CardTitle className="text-sm font-semibold">{rule.name}</CardTitle>
                  <div className="mt-1 flex flex-wrap gap-1.5 text-[10px]">
                    <span className="rounded bg-primary/10 px-1.5 py-0.5 font-semibold uppercase text-primary">
                      {rule.rule_type}
                    </span>
                    {rule.channels.map((ch) => (
                      <span
                        key={ch}
                        className="rounded bg-surface-subtle px-1.5 py-0.5 text-muted-foreground border border-border"
                      >
                        {ch.replace("_", " ")}
                      </span>
                    ))}
                    <span className="text-muted-foreground">
                      · Triggered {rule.trigger_count}x
                    </span>
                  </div>
                </div>
                <div className="flex items-center gap-1.5">
                  <Switch
                    checked={rule.is_active}
                    disabled={!canEdit}
                    onCheckedChange={(v) => toggleMut.mutate({ id: rule.id, is_active: v })}
                  />
                  {canEdit ? (
                    <Button
                      size="icon"
                      variant="ghost"
                      className="h-7 w-7 text-destructive"
                      onClick={() => deleteMut.mutate(rule.id)}
                      aria-label="Delete rule"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </Button>
                  ) : null}
                </div>
              </CardHeader>
              <CardContent className="space-y-1.5 text-xs">
                {rule.keywords.length > 0 ? (
                  <p className="text-[11px] text-muted-foreground">
                    Keywords ({rule.match_mode}):{" "}
                    <span className="font-mono text-foreground">
                      {rule.keywords.join(", ")}
                    </span>
                  </p>
                ) : null}
                {rule.rule_type === "away" && rule.schedule_start_time ? (
                  <p className="text-[11px] text-muted-foreground">
                    Away window: {rule.schedule_start_time} – {rule.schedule_end_time}
                  </p>
                ) : null}
                <p className="rounded-lg bg-surface-subtle/60 p-2.5 text-foreground-secondary whitespace-pre-line">
                  {rule.reply_text}
                </p>
              </CardContent>
            </Card>
          ))
        )}
      </div>

      <Dialog
        open={open}
        onClose={() => setOpen(false)}
        title="Create Auto-Reply Rule"
        maxWidthClass="max-w-lg"
      >
        <form
          onSubmit={(e) => {
            e.preventDefault();
            createMut.mutate();
          }}
          className="space-y-4"
        >
          <div className="grid gap-3 sm:grid-cols-2">
            <div className="space-y-1">
              <Label htmlFor="ar-name" className="text-xs">Rule Name *</Label>
              <Input
                id="ar-name"
                required
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="e.g. Price Inquiry Reply"
              />
            </div>
            <div className="space-y-1">
              <Label htmlFor="ar-type" className="text-xs">Rule Type</Label>
              <Select
                id="ar-type"
                value={ruleType}
                onChange={(e) => setRuleType(e.target.value as "welcome" | "keyword" | "away")}
              >
                <option value="welcome">Welcome Greeting</option>
                <option value="keyword">Keyword Trigger</option>
                <option value="away">Away / Off-Hours</option>
              </Select>
            </div>
          </div>

          <div className="space-y-1.5">
            <Label className="text-xs">Apply to Channels</Label>
            <div className="flex flex-wrap gap-2">
              {INBOX_CHANNELS.map((c) => (
                <button
                  key={c.id}
                  type="button"
                  onClick={() => toggleChannel(c.id)}
                  className={`rounded-lg border px-2.5 py-1 text-xs font-medium ${
                    channels.includes(c.id)
                      ? "border-primary bg-primary-soft/25 text-foreground"
                      : "border-border text-muted-foreground"
                  }`}
                >
                  {c.label}
                </button>
              ))}
            </div>
          </div>

          {ruleType === "keyword" ? (
            <div className="grid gap-3 sm:grid-cols-3">
              <div className="space-y-1 sm:col-span-2">
                <Label htmlFor="ar-kw" className="text-xs">Keywords (comma-separated) *</Label>
                <Input
                  id="ar-kw"
                  required
                  value={keywords}
                  onChange={(e) => setKeywords(e.target.value)}
                  placeholder="price, cost, delivery, order"
                />
              </div>
              <div className="space-y-1">
                <Label htmlFor="ar-mm" className="text-xs">Match</Label>
                <Select
                  id="ar-mm"
                  value={matchMode}
                  onChange={(e) => setMatchMode(e.target.value as "contains" | "exact")}
                >
                  <option value="contains">Contains</option>
                  <option value="exact">Exact</option>
                </Select>
              </div>
            </div>
          ) : null}

          {ruleType === "away" ? (
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="space-y-1">
                <Label className="text-xs">Away Start Time</Label>
                <TimePicker value={startTime} onChange={setStartTime} />
              </div>
              <div className="space-y-1">
                <Label className="text-xs">Away End Time</Label>
                <TimePicker value={endTime} onChange={setEndTime} />
              </div>
            </div>
          ) : null}

          <div className="space-y-1">
            <Label htmlFor="ar-prod" className="text-xs">
              Optional Linked Product (populates {"{product_name}"}, {"{product_price}"}, {"{product_url}"})
            </Label>
            <Select
              id="ar-prod"
              value={linkedProductId}
              onChange={(e) => setLinkedProductId(e.target.value)}
            >
              <option value="">None</option>
              {(productsData?.items ?? []).map((p) => (
                <option key={String(p.id)} value={String(p.id)}>
                  {String(p.name)} — {String(p.price ?? "")}
                </option>
              ))}
            </Select>
          </div>

          <div className="space-y-1">
            <Label htmlFor="ar-reply" className="text-xs">Reply Template *</Label>
            <Textarea
              id="ar-reply"
              required
              rows={3}
              value={replyText}
              onChange={(e) => setReplyText(e.target.value)}
            />
            <p className="text-[11px] text-muted-foreground">
              Variables: <code>{"{customer_name}"}</code>, <code>{"{store_name}"}</code>,{" "}
              <code>{"{storefront_url}"}</code>, <code>{"{product_name}"}</code>,{" "}
              <code>{"{product_price}"}</code>, <code>{"{product_url}"}</code>
            </p>
          </div>

          <div className="flex justify-end gap-2 border-t border-border pt-3">
            <Button type="button" variant="outline" onClick={() => setOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" disabled={createMut.isPending}>
              Save Rule
            </Button>
          </div>
        </form>
      </Dialog>
    </div>
  );
}
