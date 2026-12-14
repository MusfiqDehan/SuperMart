"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useTenantAccess } from "@/lib/auth/use-tenant-access";
import { resolveWorkspaceHomeRoute } from "@/lib/auth/workspace-landing";

export default function TenantDashboardRootPage() {
  const router = useRouter();
  const { access, isLoading, isError } = useTenantAccess();

  useEffect(() => {
    if (isLoading) return;
    if (isError || !access) {
      router.replace("/login");
      return;
    }
    router.replace(resolveWorkspaceHomeRoute(access));
  }, [access, isError, isLoading, router]);

  return (
    <div className="flex min-h-[60vh] items-center justify-center text-sm text-muted-foreground">
      Opening workspace...
    </div>
  );
}
