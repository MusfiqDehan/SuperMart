"use client";

import { useEffect, useMemo, useState, type ReactNode } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import {
  BarChart3,
  Bell,
  Boxes,
  Building2,
  CreditCard,
  ExternalLink,
  FileSpreadsheet,
  FolderTree,
  Globe,
  KeyRound,
  LayoutDashboard,
  Layers,
  Lock,
  MessageSquare,
  Package,
  Palette,
  Percent,
  Plug,
  QrCode,
  Receipt,
  Settings,
  Shield,
  ShoppingBag,
  ShoppingCart,
  Sliders,
  Store,
  Tag,
  TicketPercent,
  Truck,
  UserCheck,
  Users,
  Wallet,
  Warehouse,
} from "lucide-react";
import { DashboardShell, type NavGroup } from "@/components/dashboard/dashboard-shell";
import { BrandThemeSync } from "@/components/brand/brand-theme-sync";
import { useTenantAccess } from "@/lib/auth/use-tenant-access";
import { tenantsApi } from "@/lib/api/modules/tenants.api";
import { authApi } from "@/lib/api/modules/auth.api";
import { queryKeys } from "@/lib/api/query-keys";
import { clearPrivateCachesOnLogout } from "@/lib/pwa/register-sw";
import { connectRealtimeSocket } from "@/lib/realtime/ws-client";
import { useUiStore } from "@/stores/ui.store";
import { Select } from "@/components/ui/select";

interface TenantNavItemDef {
  label: string;
  href: string;
  icon: React.ComponentType<{ className?: string }>;
  feature?: string | string[];
  requireAlsoAnyFeature?: string[];
}

const INTEGRATION_PLUGIN_KEYS = [
  "integration_google_oauth",
  "integration_meta_oauth",
  "integration_gmail_smtp",
  "integration_bkash_personal",
  "integration_bkash_merchant",
  "integration_sslcommerz",
  "integration_stripe",
  "integration_steadfast",
  "integration_pathao",
  "integration_meta_suite",
  "integration_facebook_page",
  "integration_instagram",
  "integration_threads",
  "integration_whatsapp",
];

const META_SOCIAL_CHANNEL_KEYS = [
  "integration_facebook_page",
  "integration_instagram",
  "integration_threads",
  "integration_whatsapp",
];

const HRM_FEATURE_KEYS = [
  "employees",
  "departments",
  "designations",
  "shifts",
  "attendance",
  "leaves",
  "holidays",
  "payroll",
];

const TENANT_NAV_SPEC: Array<{ title: string; items: TenantNavItemDef[] }> = [
  {
    title: "Overview",
    items: [
      { label: "Dashboard", href: "/dashboard/overview", icon: LayoutDashboard, feature: "dashboard" },
      { label: "Web POS", href: "/pos", icon: ShoppingCart, feature: "pos" },
      { label: "Notifications", href: "/dashboard/notifications", icon: Bell },
    ],
  },
  {
    title: "Catalog & Inventory",
    items: [
      { label: "Products", href: "/dashboard/products", icon: Package, feature: "products" },
      { label: "Categories", href: "/dashboard/categories", icon: FolderTree, feature: "products" },
      { label: "Brands", href: "/dashboard/brands", icon: Tag, feature: "products" },
      { label: "Attributes & Units", href: "/dashboard/attributes", icon: Sliders, feature: "products" },
      { label: "Inventory", href: "/dashboard/inventory", icon: Boxes, feature: "inventory" },
      { label: "Warehouses", href: "/dashboard/warehouses", icon: Warehouse, feature: "warehouses" },
      { label: "Branches", href: "/dashboard/branches", icon: Building2, feature: "branches" },
      { label: "Procurement", href: "/dashboard/procurement", icon: Receipt, feature: "inventory" },
      { label: "Barcode & Labels", href: "/dashboard/labels", icon: QrCode, feature: ["barcodes", "qrcodes"] },
    ],
  },
  {
    title: "Sales & Marketing",
    items: [
      { label: "Orders", href: "/dashboard/orders", icon: ShoppingBag, feature: ["ecommerce_orders", "pos_orders"] },
      { label: "Customers", href: "/dashboard/customers", icon: Users, feature: ["customers", "ecommerce_customers", "ecommerce_reviews"] },
      { label: "Coupons", href: "/dashboard/coupons", icon: TicketPercent, feature: "pos" },
      { label: "Discounts & Promos", href: "/dashboard/discounts", icon: Percent, feature: "pos" },
      { label: "Shipping", href: "/dashboard/shipping", icon: Truck, feature: "storefront" },
      { label: "Payments", href: "/dashboard/payments", icon: Wallet, feature: "storefront" },
      {
        label: "Meta Studio",
        href: "/dashboard/meta",
        icon: MessageSquare,
        feature: "integration_meta_suite",
        requireAlsoAnyFeature: META_SOCIAL_CHANNEL_KEYS,
      },
    ],
  },
  {
    title: "Storefront",
    items: [
      { label: "Visual Builder", href: "/dashboard/storefront", icon: Palette, feature: "storefront" },
      { label: "Themes", href: "/dashboard/storefront/themes", icon: Layers, feature: "storefront" },
      { label: "Pages", href: "/dashboard/storefront/pages", icon: FileSpreadsheet, feature: "storefront" },
      { label: "Navigation", href: "/dashboard/storefront/navigation", icon: Store, feature: "storefront" },
      { label: "Branding", href: "/dashboard/storefront/branding", icon: Sliders, feature: "storefront" },
      { label: "Domains", href: "/dashboard/domains", icon: Globe, feature: "storefront" },
    ],
  },
  {
    title: "Insights & Team",
    items: [
      { label: "Reports", href: "/dashboard/reports", icon: FileSpreadsheet, feature: "dashboard" },
      { label: "Analytics", href: "/dashboard/analytics", icon: BarChart3, feature: "dashboard" },
      { label: "HRM & Payroll", href: "/dashboard/hrm", icon: UserCheck, feature: HRM_FEATURE_KEYS },
      { label: "Staff", href: "/dashboard/staff", icon: Users },
      { label: "Roles", href: "/dashboard/roles", icon: Shield },
      { label: "Permissions", href: "/dashboard/permissions", icon: KeyRound },
      { label: "Subscription", href: "/dashboard/subscription", icon: CreditCard },
      {
        label: "Integrations",
        href: "/dashboard/integrations",
        icon: Plug,
        feature: "integrations",
        requireAlsoAnyFeature: INTEGRATION_PLUGIN_KEYS,
      },
      { label: "Settings", href: "/dashboard/settings", icon: Settings },
    ],
  },
];

export function TenantShell({ children }: { children: ReactNode }) {
  const router = useRouter();
  const queryClient = useQueryClient();
  const { access, isLoading, isError, can, hasFeature } = useTenantAccess();
  const activeBranchId = useUiStore((s) => s.activeBranchId);
  const setActiveBranchId = useUiStore((s) => s.setActiveBranchId);
  const [wsStatus, setWsStatus] = useState<"connected" | "reconnecting" | "offline">("offline");

  const isAuthenticated = Boolean(access);

  const { data: branchesData } = useQuery({
    queryKey: queryKeys.tenant.branches,
    queryFn: () => tenantsApi.listBranches(),
    enabled: isAuthenticated,
    staleTime: 5 * 60_000,
  });

  const { data: branding } = useQuery({
    queryKey: queryKeys.tenant.branding,
    queryFn: () => tenantsApi.getBranding(),
    enabled: isAuthenticated,
    staleTime: 2 * 60_000,
  });

  useEffect(() => {
    if (!isLoading && (isError || !isAuthenticated)) {
      router.replace("/login");
    }
  }, [isAuthenticated, isError, isLoading, router]);

  useEffect(() => {
    if (!isAuthenticated) return;
    const disconnect = connectRealtimeSocket(
      "/ws/tenant/",
      (event) => {
        const eventName = String(event.event ?? event.type ?? "");
        if (eventName.includes("order")) {
          queryClient.invalidateQueries({ queryKey: ["ecommerce", "admin", "orders"] });
          queryClient.invalidateQueries({ queryKey: ["inventory", "dashboard"] });
          toast.info(String(event.title ?? "New order update"), {
            description: event.body ? String(event.body) : undefined,
          });
        } else if (eventName.includes("stock") || eventName.includes("inventory")) {
          queryClient.invalidateQueries({ queryKey: ["inventory", "stock-levels"] });
          queryClient.invalidateQueries({ queryKey: ["inventory", "stock-adjustments"] });
          queryClient.invalidateQueries({ queryKey: ["inventory", "stock-movements"] });
          queryClient.invalidateQueries({ queryKey: queryKeys.inventory.lowStock });
          queryClient.invalidateQueries({ queryKey: ["inventory", "dashboard"] });
        } else if (eventName.includes("meta.inbox")) {
          queryClient.invalidateQueries({ queryKey: ["meta", "inbox"] });
          queryClient.invalidateQueries({ queryKey: queryKeys.meta.overview });
          toast.info(String(event.title ?? "New Meta message"), {
            description: event.body ? String(event.body) : undefined,
          });
        } else if (eventName.includes("meta.comment")) {
          queryClient.invalidateQueries({ queryKey: ["meta", "comments"] });
          queryClient.invalidateQueries({ queryKey: ["meta", "preview"] });
          toast.info(String(event.title ?? "New Meta comment"), {
            description: event.body ? String(event.body) : undefined,
          });
        } else if (eventName.includes("notification")) {
          queryClient.invalidateQueries({ queryKey: queryKeys.notifications.list("tenant") });
          toast.info(String(event.title ?? "Store notification"), {
            description: event.body ? String(event.body) : undefined,
          });
        }
      },
      setWsStatus
    );
    return disconnect;
  }, [isAuthenticated, queryClient]);

  const navGroups: NavGroup[] = useMemo(
    () =>
      TENANT_NAV_SPEC.map((group) => ({
        title: group.title,
        items: group.items
          .filter((item) => {
            if (item.feature && !(hasFeature(item.feature) && can(item.feature, "view"))) {
              return false;
            }
            if (
              item.requireAlsoAnyFeature &&
              !(
                hasFeature(item.requireAlsoAnyFeature) &&
                can(item.requireAlsoAnyFeature, "view")
              )
            ) {
              return false;
            }
            return true;
          })
          .map((item) => ({
            label: item.label,
            href: item.href,
            icon: item.icon,
          })),
      })).filter((g) => g.items.length > 0),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [access]
  );

  if (isLoading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-background text-sm text-muted-foreground">
        Loading Store Dashboard...
      </div>
    );
  }

  if (!access) {
    return null;
  }

  async function handleLogout() {
    try {
      await authApi.tenantLogout();
    } catch {
      // ignore network failure on logout
    }
    await clearPrivateCachesOnLogout();
    queryClient.clear();
    router.push("/login");
  }

  const branches = branchesData?.items ?? [];

  return (
    <>
      <BrandThemeSync
        primaryColor={branding?.primary_color}
        secondaryColor={branding?.secondary_color}
      />
      <DashboardShell
        brandName={branding?.name || "Store Admin"}
        brandSubtitle="Tenant Workspace"
        brandHref="/dashboard/overview"
        brandLogoUrl={branding?.company_logo?.url ?? null}
        navGroups={navGroups}
      userEmail={access.email}
      userName={access.full_name}
      userRoleLabel={access.is_tenant_admin ? "Store Owner" : access.role_slugs.join(", ")}
      notificationsHref="/dashboard/notifications"
      realtimeStatus={wsStatus}
      pwaConfig={{
        surface: "workspace",
        appName: `${branding?.name || "Store"} Workspace`,
        enabled: hasFeature("pwa_installable"),
        releases: branding?.app_releases?.workspace,
      }}
      onLogout={handleLogout}
      headerSlot={
        <div className="flex items-center gap-2">
          {access.is_read_only ? (
            <span className="inline-flex items-center gap-1 rounded-md border border-warning/30 bg-warning/10 px-2 py-1 text-xs font-medium text-warning">
              <Lock className="h-3 w-3" /> Read-Only
            </span>
          ) : null}
          {branches.length > 0 ? (
            <Select
              value={activeBranchId ?? ""}
              onChange={(e) => setActiveBranchId(e.target.value)}
              className="h-8 w-44 text-xs"
              aria-label="Active branch"
            >
              <option value="">All Branches</option>
              {branches.map((b) => (
                <option key={String(b.id)} value={String(b.id)}>
                  {String(b.name)}
                </option>
              ))}
            </Select>
          ) : null}
          <Link
            href="/"
            target="_blank"
            rel="noopener noreferrer"
            className="hidden sm:inline-flex items-center gap-1.5 rounded-md border border-border bg-background px-2.5 py-1.5 text-xs font-medium text-foreground hover:bg-surface-subtle"
          >
            View Storefront <ExternalLink className="h-3 w-3" />
          </Link>
        </div>
      }
    >
      {access.is_read_only ? (
        <div
          role="status"
          data-testid="tenant-read-only-banner"
          className="mb-4 flex items-start gap-2.5 rounded-xl border border-warning/35 bg-warning/10 px-4 py-3 text-sm text-foreground"
        >
          <Lock className="mt-0.5 h-4 w-4 shrink-0 text-warning" />
          <div>
            <p className="font-semibold text-warning">Read-Only Mode Active</p>
            <p className="text-xs text-muted-foreground">
              Your workspace is currently restricted to viewing only by the platform administrator. Creating, updating, and deleting records are temporarily disabled.
            </p>
          </div>
        </div>
      ) : null}
      {children}
    </DashboardShell>
    </>
  );
}
