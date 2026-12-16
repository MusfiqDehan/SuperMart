"use client";

import { useEffect, useMemo, type ReactNode } from "react";
import { usePathname, useRouter } from "next/navigation";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import {
  Activity,
  BarChart3,
  Bell,
  Building2,
  CreditCard,
  FileSearch,
  HeartPulse,
  KeyRound,
  LayoutDashboard,
  Layers,
  Package,
  Plug,
  Settings,
  Shield,
  Sliders,
  TicketPercent,
  Users,
  Wallet,
} from "lucide-react";
import { DashboardShell, type NavGroup } from "@/components/dashboard/dashboard-shell";
import { BrandThemeSync } from "@/components/brand/brand-theme-sync";
import { usePlatformAccess } from "@/lib/auth/use-platform-access";
import { authApi } from "@/lib/api/modules/auth.api";
import { platformApi } from "@/lib/api/modules/platform.api";
import { clearPrivateCachesOnLogout } from "@/lib/pwa/register-sw";
import { connectRealtimeSocket } from "@/lib/realtime/ws-client";
import { queryKeys } from "@/lib/api/query-keys";

const PLATFORM_NAV_GROUPS: Array<NavGroup & { moduleMap?: Record<string, string> }> = [
  {
    label: "Overview",
    items: [
      { label: "Dashboard", href: "/platform/dashboard", icon: LayoutDashboard },
      { label: "Analytics", href: "/platform/analytics", icon: BarChart3 },
      { label: "Notifications", href: "/platform/notifications", icon: Bell },
    ],
  },
  {
    label: "Tenants & Billing",
    items: [
      { label: "Tenants", href: "/platform/tenants", icon: Building2 },
      { label: "Subscriptions", href: "/platform/subscriptions", icon: Activity },
      { label: "Plans", href: "/platform/plans", icon: Package },
      { label: "Coupons", href: "/platform/coupons", icon: TicketPercent },
      { label: "Billing", href: "/platform/billing", icon: CreditCard },
      { label: "Payments", href: "/platform/payments", icon: Wallet },
    ],
  },
  {
    label: "Governance",
    items: [
      { label: "Feature Management", href: "/platform/feature-management", icon: Sliders },
      { label: "Feature Registry", href: "/platform/features", icon: Layers },
      { label: "Platform Users", href: "/platform/users", icon: Users },
      { label: "Roles", href: "/platform/roles", icon: Shield },
      { label: "Permissions", href: "/platform/permissions", icon: KeyRound },
      { label: "Audit Logs", href: "/platform/audit-logs", icon: FileSearch },
    ],
  },
  {
    label: "System",
    items: [
      { label: "System Health", href: "/platform/system-health", icon: HeartPulse },
      { label: "Settings", href: "/platform/settings", icon: Settings },
      { label: "Integrations", href: "/platform/integrations", icon: Plug },
    ],
  },
];

const ROUTE_TO_MODULE: Record<string, string> = {
  "/platform/dashboard": "platform.dashboard",
  "/platform/analytics": "platform.dashboard",
  "/platform/system-health": "platform.dashboard",
  "/platform/tenants": "platform.tenants",
  "/platform/subscriptions": "platform.subscriptions",
  "/platform/plans": "platform.packages",
  "/platform/coupons": "platform.billing",
  "/platform/billing": "platform.billing",
  "/platform/payments": "platform.invoices",
  "/platform/feature-management": "platform.features",
  "/platform/features": "platform.features",
  "/platform/users": "platform.platform_users",
  "/platform/roles": "platform.platform_users",
  "/platform/permissions": "platform.platform_users",
  "/platform/audit-logs": "platform.audit_logs",
  "/platform/settings": "platform.settings",
  "/platform/integrations": "platform.integrations",
};

export function PlatformShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const queryClient = useQueryClient();
  const { access, isLoading, isError, can } = usePlatformAccess();

  const isLoginRoute = pathname === "/platform/login";
  const isAuthenticated = Boolean(access);

  const { data: platformSettings } = useQuery({
    queryKey: queryKeys.platform.settings,
    queryFn: () => platformApi.getSettings(),
    enabled: !isLoginRoute && isAuthenticated,
    staleTime: 5 * 60_000,
  });

  useEffect(() => {
    if (!isLoginRoute && !isLoading && (isError || !isAuthenticated)) {
      router.replace("/platform/login");
    }
  }, [isAuthenticated, isError, isLoading, isLoginRoute, router]);

  useEffect(() => {
    if (isLoginRoute || !isAuthenticated) return;
    const disconnect = connectRealtimeSocket("/ws/platform/", (event) => {
      if (event.type === "notification") {
        toast.info(String(event.title ?? "Platform update"), {
          description: event.body ? String(event.body) : undefined,
        });
        queryClient.invalidateQueries({ queryKey: queryKeys.notifications.list("platform") });
      }
    });
    return disconnect;
  }, [isAuthenticated, isLoginRoute, queryClient]);

  const filteredGroups: NavGroup[] = useMemo(
    () =>
      PLATFORM_NAV_GROUPS.map((group) => ({
        label: group.label,
        items: group.items.filter((item) => {
          const mod = ROUTE_TO_MODULE[item.href];
          return !mod || can(mod, "view");
        }),
      })).filter((g) => g.items.length > 0),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [access]
  );

  if (isLoginRoute) {
    return <>{children}</>;
  }

  if (isLoading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-background text-sm text-muted-foreground">
        Loading Platform Console...
      </div>
    );
  }

  if (!access) {
    return null;
  }

  async function handleLogout() {
    try {
      await authApi.platformLogout();
    } catch {
      // proceed with client cleanup regardless
    }
    await clearPrivateCachesOnLogout();
    queryClient.clear();
    router.push("/platform/login");
  }

  return (
    <>
      <BrandThemeSync
        primaryColor={
          typeof platformSettings?.primary_color === "string"
            ? platformSettings.primary_color
            : undefined
        }
        secondaryColor={
          typeof platformSettings?.secondary_color === "string"
            ? platformSettings.secondary_color
            : undefined
        }
        faviconUrl={
          platformSettings?.favicon &&
          typeof platformSettings.favicon === "object" &&
          "url" in platformSettings.favicon &&
          typeof (platformSettings.favicon as { url?: unknown }).url === "string"
            ? (platformSettings.favicon as { url: string }).url
            : undefined
        }
      />
      <DashboardShell
        brandTitle="SuperMart"
        brandSubtitle="Platform Owner"
        brandHref="/platform/dashboard"
        navGroups={filteredGroups}
        userEmail={access.email}
        userName={access.full_name}
        userRoleLabel={access.platform_roles?.join(", ") || "Platform Admin"}
        notificationsHref="/platform/notifications"
        pwaConfig={{
          surface: "platform",
          appName: "SuperMart Platform",
          enabled: true,
        }}
        onLogout={handleLogout}
      >
        {children}
      </DashboardShell>
    </>
  );
}
