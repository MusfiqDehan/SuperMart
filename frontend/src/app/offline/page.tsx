import Link from "next/link";
import { WifiOff } from "lucide-react";

export default function OfflineFallbackPage() {
  return (
    <main className="flex min-h-screen flex-col items-center justify-center bg-background px-6 py-16 text-center">
      <div className="max-w-md rounded-2xl border border-border bg-card p-8 shadow-sm">
        <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-warning/15 text-warning">
          <WifiOff className="h-6 w-6" />
        </div>
        <h1 className="mt-4 font-heading text-2xl font-bold text-foreground">
          You&apos;re currently offline
        </h1>
        <p className="mt-2 text-sm text-muted-foreground">
          Your shopping cart stays safely saved on this device and will automatically sync with live
          stock and pricing as soon as your connection returns.
        </p>
        <div className="mt-6 flex justify-center gap-3">
          <Link
            href="/cart"
            className="inline-flex h-10 items-center rounded-lg bg-primary px-5 text-sm font-semibold text-primary-foreground hover:bg-primary-hover"
          >
            Review Saved Cart
          </Link>
        </div>
      </div>
    </main>
  );
}
