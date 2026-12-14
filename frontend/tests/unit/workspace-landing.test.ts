import { describe, expect, it } from "vitest";
import {
  canAccessBackofficeDashboard,
  resolveWorkspaceHomeRoute,
} from "@/lib/auth/workspace-landing";
import type { TenantAccessState } from "@/lib/permissions/rbac";

function makeAccess(overrides: Partial<TenantAccessState>): TenantAccessState {
  return {
    user_id: "u-1",
    email: "staff@demo.test",
    full_name: "Staff User",
    role_slugs: ["cashier"],
    is_tenant_admin: false,
    permissions: {},
    enabled_features: ["dashboard", "pos", "inventory", "products"],
    package_gated_features: [],
    ...overrides,
  };
}

describe("resolveWorkspaceHomeRoute", () => {
  it("routes store owners with dashboard access to /dashboard/overview", () => {
    const access = makeAccess({ is_tenant_admin: true, role_slugs: ["owner"] });
    expect(resolveWorkspaceHomeRoute(access)).toBe("/dashboard/overview");
    expect(canAccessBackofficeDashboard(access)).toBe(true);
  });

  it("routes POS-only cashiers directly to /pos and hides back-office link", () => {
    const access = makeAccess({
      role_slugs: ["cashier"],
      permissions: { pos: "full", dashboard: "none" },
    });
    expect(resolveWorkspaceHomeRoute(access)).toBe("/pos");
    expect(canAccessBackofficeDashboard(access)).toBe(false);
  });

  it("routes inventory-only clerks to /dashboard/inventory", () => {
    const access = makeAccess({
      role_slugs: ["stock-clerk"],
      permissions: { inventory: "edit", pos: "none", dashboard: "none" },
    });
    expect(resolveWorkspaceHomeRoute(access)).toBe("/dashboard/inventory");
    expect(canAccessBackofficeDashboard(access)).toBe(true);
  });

  it("routes unauthenticated users to /login", () => {
    expect(resolveWorkspaceHomeRoute(undefined)).toBe("/login");
    expect(canAccessBackofficeDashboard(undefined)).toBe(false);
  });
});
