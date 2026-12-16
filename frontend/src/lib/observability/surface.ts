export type AppSurface = "storefront" | "admin" | "pos" | "platform" | "marketing";

const TENANT_ADMIN_PREFIXES = [
  "/dashboard",
  "/login",
  "/setup-password",
  "/forgot-password",
  "/invite",
  "/tenant/admin",
];

/**
 * Map a pathname (and optional host kind) into a bounded, low-cardinality surface tag
 * used for Web Vitals histograms and Sentry tagging.
 */
export function getSurface(pathname: string, isTenantHost = false): AppSurface {
  const path = (pathname || "/").split("?")[0] ?? "/";

  if (path === "/platform" || path.startsWith("/platform/")) {
    return "platform";
  }
  if (
    path === "/pos" ||
    path.startsWith("/pos/") ||
    path === "/tenant/admin/pos" ||
    path.startsWith("/tenant/admin/pos/")
  ) {
    return "pos";
  }
  if (
    TENANT_ADMIN_PREFIXES.some(
      (prefix) => path === prefix || path.startsWith(`${prefix}/`)
    )
  ) {
    return "admin";
  }
  if (path === "/tenant/storefront" || path.startsWith("/tenant/storefront/")) {
    return "storefront";
  }
  return isTenantHost ? "storefront" : "marketing";
}
