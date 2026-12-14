"use client";

import type { ReactNode } from "react";
import Link from "next/link";
import { Lock, Sparkles } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useTenantAccess } from "@/lib/auth/use-tenant-access";
import { usePlatformAccess } from "@/lib/auth/use-platform-access";
import type { PermissionLevel } from "@/lib/permissions/rbac";

export function TenantPermissionGate({
  feature,
  level = "view",
  fallback,
  children,
}: {
  feature: string | string[];
  level?: PermissionLevel;
  fallback?: ReactNode;
  children: ReactNode;
}) {
  const { access, isLoading, hasFeature, can } = useTenantAccess();
  if (isLoading) return null;

  const featureLabel = Array.isArray(feature) ? feature.join(" / ") : feature;

  if (!hasFeature(feature)) {
    return (
      fallback ?? (
        <div className="mx-auto my-12 max-w-lg rounded-xl border border-border bg-card p-8 text-center">
          <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-xl bg-primary-soft text-primary">
            <Sparkles className="h-5 w-5" />
          </div>
          <h2 className="font-heading text-lg font-semibold text-foreground">
            Feature not enabled for your store
          </h2>
          <p className="mt-1 text-sm text-muted-foreground">
            This capability (<span className="font-mono text-xs">{featureLabel}</span>) is not
            included in your current subscription package or has been disabled by the platform
            administrator.
          </p>
          <div className="mt-5">
            <Link href="/dashboard/subscription">
              <Button>View Subscription Plans</Button>
            </Link>
          </div>
        </div>
      )
    );
  }

  if (!can(feature, level)) {
    return (
      fallback ?? (
        <div className="mx-auto my-12 max-w-lg rounded-xl border border-border bg-card p-8 text-center">
          <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-xl bg-surface-subtle text-muted-foreground">
            <Lock className="h-5 w-5" />
          </div>
          <h2 className="font-heading text-lg font-semibold text-foreground">
            Insufficient permissions
          </h2>
          <p className="mt-1 text-sm text-muted-foreground">
            Your account ({access?.email}) needs <span className="font-medium">{level}</span> access to{" "}
            <span className="font-mono text-xs">{featureLabel}</span>.
          </p>
        </div>
      )
    );
  }

  return <>{children}</>;
}

export function PlatformPermissionGate({
  moduleKey,
  level = "view",
  fallback,
  children,
}: {
  moduleKey: string;
  level?: PermissionLevel;
  fallback?: ReactNode;
  children: ReactNode;
}) {
  const { access, isLoading, can } = usePlatformAccess();
  if (isLoading) return null;

  if (!can(moduleKey, level)) {
    return (
      fallback ?? (
        <div className="mx-auto my-12 max-w-lg rounded-xl border border-border bg-card p-8 text-center">
          <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-xl bg-surface-subtle text-muted-foreground">
            <Lock className="h-5 w-5" />
          </div>
          <h2 className="font-heading text-lg font-semibold text-foreground">
            Access restricted
          </h2>
          <p className="mt-1 text-sm text-muted-foreground">
            Your platform role ({access?.platform_roles?.join(", ") || "none"}) does not grant{" "}
            <span className="font-medium">{level}</span> access to{" "}
            <span className="font-mono text-xs">{moduleKey}</span>.
          </p>
        </div>
      )
    );
  }

  return <>{children}</>;
}
