"use client";

import * as React from "react";
import { WifiOff, RefreshCw } from "lucide-react";

export function OfflineBanner() {
  const [offline, setOffline] = React.useState(false);
  const [recovered, setRecovered] = React.useState(false);

  React.useEffect(() => {
    setOffline(!navigator.onLine);
    const onOffline = () => {
      setOffline(true);
      setRecovered(false);
    };
    const onOnline = () => {
      setOffline(false);
      setRecovered(true);
      const t = setTimeout(() => setRecovered(false), 3500);
      return () => clearTimeout(t);
    };
    window.addEventListener("offline", onOffline);
    window.addEventListener("online", onOnline);
    return () => {
      window.removeEventListener("offline", onOffline);
      window.removeEventListener("online", onOnline);
    };
  }, []);

  if (!offline && !recovered) return null;

  return (
    <div
      role="status"
      aria-live="polite"
      className={`fixed bottom-4 left-4 z-50 flex items-center gap-2 rounded-md border px-3 py-2 text-xs font-medium shadow-md ${
        offline
          ? "border-warning/40 bg-card text-warning"
          : "border-success/40 bg-card text-success"
      }`}
    >
      {offline ? (
        <>
          <WifiOff className="h-3.5 w-3.5" />
          <span>Offline mode — viewing cached content; cart changes will sync on reconnect.</span>
        </>
      ) : (
        <>
          <RefreshCw className="h-3.5 w-3.5" />
          <span>Connection restored — syncing latest data.</span>
        </>
      )}
    </div>
  );
}
