"use client";

import { useEffect } from "react";
import Link from "next/link";
import { RefreshCw, ShoppingBag, WifiOff } from "lucide-react";
import { Button } from "@/components/ui/button";

export default function OfflineFallbackPage() {
  useEffect(() => {
    const onOnline = () => {
      window.location.reload();
    };
    window.addEventListener("online", onOnline);
    return () => window.removeEventListener("online", onOnline);
  }, []);

  return (
    <main className="flex min-h-dvh flex-col items-center justify-center bg-background px-6 py-16 text-center">
      <div className="max-w-md rounded-2xl border border-border bg-card p-8 shadow-sm">
        <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-warning/15 text-warning">
          <WifiOff className="h-6 w-6" />
        </div>
        <h1 className="mt-4 font-heading text-2xl font-bold text-foreground">
          You&apos;re currently offline
        </h1>
        <p className="mt-2 text-sm text-muted-foreground">
          Check your internet connection and try again. If you&apos;re shopping, your saved cart
          remains stored on this device and will sync automatically once you&apos;re back online.
        </p>
        <div className="mt-6 flex flex-wrap items-center justify-center gap-3">
          <Button
            onClick={() => window.location.reload()}
            className="gap-1.5"
          >
            <RefreshCw className="h-4 w-4" />
            Try Again
          </Button>
          <Link href="/cart">
            <Button variant="outline" className="gap-1.5">
              <ShoppingBag className="h-4 w-4" />
              Review Saved Cart
            </Button>
          </Link>
        </div>
      </div>
    </main>
  );
}
