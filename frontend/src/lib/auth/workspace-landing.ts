import {
  hasTenantPermission,
  isTenantFeatureEnabled,
  type TenantAccessState,
} from "@/lib/permissions/rbac";

const WORKSPACE_ROUTE_PRIORITY: Array<{ href: string; feature: string | string[] }> = [
  { href: "/dashboard/overview", feature: "dashboard" },
  { href: "/pos", feature: "pos" },
  { href: "/dashboard/orders", feature: ["ecommerce_orders", "pos_orders"] },
  { href: "/dashboard/products", feature: "products" },
  { href: "/dashboard/inventory", feature: "inventory" },
  { href: "/dashboard/customers", feature: ["customers", "ecommerce_customers"] },
  { href: "/dashboard/storefront", feature: "storefront" },
  {
    href: "/dashboard/hrm",
    feature: [
      "employees",
      "departments",
      "designations",
      "shifts",
      "attendance",
      "leaves",
      "holidays",
      "payroll",
    ],
  },
];

function canView(
  access: TenantAccessState | undefined | null,
  feature: string | string[]
): boolean {
  return (
    isTenantFeatureEnabled(access, feature) &&
    hasTenantPermission(access, feature, "view")
  );
}

/**
 * Determine the best landing route when a staff member launches the Tenant Workspace PWA
 * or finishes signing in at /login.
 * - Owners / Managers with `dashboard` access land on `/dashboard/overview`.
 * - POS-only cashiers (no `dashboard`, has `pos`) land directly on `/pos`.
 * - Specialized staff land on their first permitted operational module.
 */
export function resolveWorkspaceHomeRoute(
  access: TenantAccessState | undefined | null
): string {
  if (!access) return "/login";

  for (const candidate of WORKSPACE_ROUTE_PRIORITY) {
    if (canView(access, candidate.feature)) {
      return candidate.href;
    }
  }

  return "/dashboard/notifications";
}

/**
 * Whether this staff user has access to at least one back-office dashboard route
 * outside `/pos` (used to decide whether the POS terminal displays a "Dashboard" back link).
 */
export function canAccessBackofficeDashboard(
  access: TenantAccessState | undefined | null
): boolean {
  if (!access) return false;
  if (access.is_tenant_admin) return true;
  return WORKSPACE_ROUTE_PRIORITY.some(
    (candidate) => candidate.href !== "/pos" && canView(access, candidate.feature)
  );
}
