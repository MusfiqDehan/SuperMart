"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Bell, BellRing, CheckCheck } from "lucide-react";
import { notificationsApi } from "@/lib/api/modules/notifications.api";
import { queryKeys } from "@/lib/api/query-keys";
import { subscribeToWebPush, unsubscribeFromWebPush } from "@/lib/pwa/push";
import { PageHeader } from "@/components/dashboard/page-header";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { formatDateTime } from "@/lib/utils/format";

export default function PlatformNotificationsPage() {
  const queryClient = useQueryClient();
  const [pushBusy, setPushBusy] = useState(false);

  const { data, isLoading } = useQuery({
    queryKey: queryKeys.notifications.list("platform"),
    queryFn: () => notificationsApi.list("platform"),
  });

  const markReadMut = useMutation({
    mutationFn: (id: string) => notificationsApi.markRead(id, "platform"),
    onSuccess: () =>
      queryClient.invalidateQueries({ queryKey: queryKeys.notifications.list("platform") }),
  });

  const markAllMut = useMutation({
    mutationFn: () => notificationsApi.markAllRead("platform"),
    onSuccess: () => {
      toast.success("All notifications marked as read.");
      queryClient.invalidateQueries({ queryKey: queryKeys.notifications.list("platform") });
    },
  });

  async function enablePush() {
    setPushBusy(true);
    try {
      const ok = await subscribeToWebPush();
      if (ok) toast.success("Browser push notifications enabled.");
      else toast.error("Push notifications unavailable or permission denied.");
    } finally {
      setPushBusy(false);
    }
  }

  async function disablePush() {
    setPushBusy(true);
    try {
      await unsubscribeFromWebPush();
      toast.success("Browser push notifications disabled.");
    } finally {
      setPushBusy(false);
    }
  }

  const items = data?.items ?? [];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Platform Notifications"
        description="System alerts, tenant registrations, subscription events, and browser push settings."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <Button size="sm" variant="outline" onClick={enablePush} disabled={pushBusy} className="gap-1.5">
              <BellRing className="h-3.5 w-3.5" /> Enable Push
            </Button>
            <Button size="sm" variant="ghost" onClick={disablePush} disabled={pushBusy}>
              Disable Push
            </Button>
            <Button size="sm" onClick={() => markAllMut.mutate()} disabled={markAllMut.isPending} className="gap-1.5">
              <CheckCheck className="h-3.5 w-3.5" /> Mark All Read
            </Button>
          </div>
        }
      />

      {isLoading ? (
        <div className="space-y-2">
          {Array.from({ length: 4 }).map((_, i) => (
            <div key={i} className="h-16 animate-pulse rounded-xl border border-border bg-card" />
          ))}
        </div>
      ) : items.length === 0 ? (
        <EmptyState
          icon={Bell}
          title="You're all caught up"
          description="New tenant signups, contact inquiries, and billing alerts appear here in real time."
        />
      ) : (
        <div className="space-y-2.5">
          {items.map((n) => (
            <Card key={n.id} className={n.is_read ? "opacity-75" : "border-primary/30"}>
              <CardContent className="flex flex-col justify-between gap-3 py-4 sm:flex-row sm:items-center">
                <div>
                  <div className="flex items-center gap-2">
                    <p className="text-sm font-semibold text-foreground">{n.title}</p>
                    <Badge variant={n.is_read ? "outline" : "success"}>
                      {n.is_read ? "Read" : "New"}
                    </Badge>
                  </div>
                  <p className="mt-1 text-xs text-muted-foreground">{n.body}</p>
                  <p className="mt-1 text-[11px] text-muted-foreground">
                    {formatDateTime(n.created_at)}
                  </p>
                </div>
                {!n.is_read ? (
                  <Button size="sm" variant="outline" onClick={() => markReadMut.mutate(n.id)}>
                    Mark Read
                  </Button>
                ) : null}
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
