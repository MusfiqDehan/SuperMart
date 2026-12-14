"use client";

import * as React from "react";
import { RefreshCw, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  applyServiceWorkerUpdate,
  subscribeToServiceWorkerUpdates,
} from "@/lib/pwa/register-sw";

export function SwUpdateBanner() {
  const [updateReady, setUpdateReady] = React.useState(false);
  const [dismissed, setDismissed] = React.useState(false);

  React.useEffect(() => {
    return subscribeToServiceWorkerUpdates((ready) => {
      setUpdateReady(ready);
      if (ready) setDismissed(false);
    });
  }, []);

  if (!updateReady || dismissed) return null;

  return (
    <div
      role="status"
      aria-live="polite"
      className="fixed bottom-4 right-4 z-50 flex items-center gap-3 rounded-lg border border-primary/30 bg-card px-3.5 py-2.5 text-xs shadow-lg"
    >
      <RefreshCw className="h-4 w-4 shrink-0 text-primary" />
      <span className="font-medium text-foreground">
        A new app version is ready.
      </span>
      <Button size="sm" onClick={() => applyServiceWorkerUpdate()}>
        Reload
      </Button>
      <button
        type="button"
        aria-label="Dismiss update notification"
        onClick={() => setDismissed(true)}
        className="p-1 text-muted-foreground hover:text-foreground cursor-pointer"
      >
        <X className="h-3.5 w-3.5" />
      </button>
    </div>
  );
}
