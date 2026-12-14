import Link from "next/link";
import { AlertTriangle, Ban, Store } from "lucide-react";

const PLATFORM_URL =
  process.env.NEXT_PUBLIC_PLATFORM_URL || "https://supermart.musfiqdehan.com";

export function UnknownStorefrontView({ host }: { host?: string }) {
  return (
    <main className="flex min-h-screen flex-col items-center justify-center bg-background px-6 py-16 text-center">
      <div className="max-w-md rounded-2xl border border-border bg-card p-8 shadow-sm">
        <div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-surface-subtle text-muted-foreground">
          <Store className="h-6 w-6" />
        </div>
        <h1 className="font-heading text-2xl font-bold text-foreground">
          Storefront not found
        </h1>
        <p className="mt-2 text-sm text-muted-foreground">
          {host ? (
            <>
              We could not find an active SuperMart store connected to{" "}
              <span className="font-mono text-foreground">{host}</span>.
            </>
          ) : (
            "We could not find an active SuperMart store at this address."
          )}
        </p>
        <div className="mt-6 flex flex-wrap justify-center gap-3">
          <a
            href={PLATFORM_URL}
            className="inline-flex h-10 items-center justify-center rounded-lg bg-primary px-5 text-sm font-medium text-primary-foreground hover:bg-primary-hover"
          >
            Go to SuperMart Platform
          </a>
        </div>
      </div>
    </main>
  );
}

export function SuspendedStorefrontView({ storeName }: { storeName?: string }) {
  return (
    <main className="flex min-h-screen flex-col items-center justify-center bg-background px-6 py-16 text-center">
      <div className="max-w-md rounded-2xl border border-border bg-card p-8 shadow-sm">
        <div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-warning/10 text-warning">
          <Ban className="h-6 w-6" />
        </div>
        <h1 className="font-heading text-2xl font-bold text-foreground">
          {storeName ? `${storeName} is currently unavailable` : "Store temporarily suspended"}
        </h1>
        <p className="mt-2 text-sm text-muted-foreground">
          This store is temporarily paused by its administrator or platform billing. If you are the
          store owner, sign in to resolve your account status.
        </p>
        <div className="mt-6 flex flex-wrap justify-center gap-3">
          <Link
            href="/login"
            className="inline-flex h-10 items-center justify-center rounded-lg border border-border bg-card px-5 text-sm font-medium text-foreground hover:bg-surface-subtle"
          >
            Store Owner Sign In
          </Link>
        </div>
      </div>
    </main>
  );
}

export function StorefrontUnavailableView({ storeName }: { storeName?: string }) {
  return (
    <main className="flex min-h-screen flex-col items-center justify-center bg-background px-6 py-16 text-center">
      <div className="max-w-md rounded-2xl border border-border bg-card p-8 shadow-sm">
        <div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-surface-subtle text-muted-foreground">
          <AlertTriangle className="h-6 w-6" />
        </div>
        <h1 className="font-heading text-2xl font-bold text-foreground">
          Online storefront coming soon
        </h1>
        <p className="mt-2 text-sm text-muted-foreground">
          {storeName || "This merchant"} has not published their online storefront yet. Staff
          members can continue managing store operations from the dashboard.
        </p>
        <div className="mt-6 flex flex-wrap justify-center gap-3">
          <Link
            href="/login"
            className="inline-flex h-10 items-center justify-center rounded-lg bg-primary px-5 text-sm font-medium text-primary-foreground hover:bg-primary-hover"
          >
            Staff Dashboard Login
          </Link>
        </div>
      </div>
    </main>
  );
}
