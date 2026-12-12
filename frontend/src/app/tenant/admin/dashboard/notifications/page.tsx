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

export default function TenantNotificationsPage() {
  const queryClient = useQueryClient();
  const [pushBusy, setPushBusy] = useState(false);

  const { data, isLoading } = useQuery({
    queryKey: queryKeys.notifications.list("tenant"),
    queryFn: () => notificationsApi.list("tenant"),
  });

  const markReadMut = useMutation({
    mutationFn: (id: string) => notificationsApi.markRead(id, "tenant"),
    onSuccess: () =>
      queryClient.invalidateQueries({ queryKey: queryKeys.notifications.list("tenant") }),
  });

  const markAllMut = useMutation({
    mutationFn: () => notificationsApi.markAllRead("tenant"),
    onSuccess: () => {
      toast.success("All notifications marked read.");
      queryClient.invalidateQueries({ queryKey: queryKeys.notifications.list("tenant") });
    },
  });

  const items = data?.items ?? [];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Store Notifications"
        description="Real-time order updates, low-stock alerts, and browser push subscription controls."
        actions={
          <div className="flex flex-wrap gap-2">
            <Button
              size="sm"
              variant="outline"
              disabled={pushBusy}
              onClick={async () => {
                setPushBusy(true);
                try {
                  const ok = await subscribeToWebPush();
                  if (ok) toast.success("Web Push enabled for this device.");
                  else toast.error("Push notifications unavailable or blocked.");
                } finally {
                  setPushBusy(false);
                }
              }}
              className="gap-1.5"
            >
              <BellRing className="h-3.5 w-3.5" /> Enable Push
            </Button>
            <Button
              size="sm"
              variant="ghost"
              disabled={pushBusy}
              onClick={async () => {
                setPushBusy(true);
                try {
                  await unsubscribeFromWebPush();
                  toast.success("Web Push unsubscribed.");
                } finally {
                  setPushBusy(false);
                }
              }}
            >
              Disable Push
            </Button>
            <Button size="sm" onClick={() => markAllMut.mutate()} className="gap-1.5">
              <CheckCheck className="h-3.5 w-3.5" /> Mark All Read
            </Button>
          </div>
        }
      />

      {isLoading ? (
        <div className="space-y-2">
          {Array.from({ length: 3 }).map((_, i) => (
            <div key={i} className="h-16 animate-pulse rounded-xl border border-border bg-card" />
          ))}
        </div>
      ) : items.length === 0 ? (
        <EmptyState
          icon={Bell}
          title="No store notifications"
          description="Live online orders, stock alerts, and payment confirmations appear here."
        />
      ) : (
        <div className="space-y-2.5">
          {items.map((n) => (
            <Card key={n.id} className={n.is_read ? "opacity-75" : "border-primary/30"}>
              <CardContent className="flex flex-col justify-between gap-2 py-4 sm:flex-row sm:items-center">
                <div>
                  <div className="flex items-center gap-2">
                    <p className="text-sm font-semibold text-foreground">{n.title}</p>
                    <Badge variant={n.is_read ? "outline" : "success"}>
                      {n.is_read ? "Read" : "Unread"}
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
