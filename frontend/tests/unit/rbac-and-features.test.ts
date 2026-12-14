import { describe, expect, it } from "vitest";
import {
  hasPlatformPermission,
  hasTenantPermission,
  isTenantFeatureEnabled,
  type PlatformAccessState,
  type TenantAccessState,
} from "@/lib/permissions/rbac";
import { classifyHost } from "@/lib/tenant/host";

describe("RBAC & 4-Layer Feature Entitlements", () => {
  const baseTenantAccess: TenantAccessState = {
    user_id: "u1",
    email: "cashier@demo.localhost",
    full_name: "Demo Cashier",
    role_slugs: ["cashier"],
    is_tenant_admin: false,
    permissions: {
      pos: "edit",
      products: "view",
      warehouses: "full",
    },
    enabled_features: ["pos", "products"],
    package_gated_features: ["pos", "products", "warehouses", "hrm"],
  };

  it("denies a feature even if user has full role permission when subscription/global disables it", () => {
    expect(isTenantFeatureEnabled(baseTenantAccess, "warehouses")).toBe(false);
    expect(hasTenantPermission(baseTenantAccess, "warehouses", "view")).toBe(false);
  });

  it("enforces role permission rank when feature is enabled", () => {
    expect(hasTenantPermission(baseTenantAccess, "products", "view")).toBe(true);
    expect(hasTenantPermission(baseTenantAccess, "products", "edit")).toBe(false);
    expect(hasTenantPermission(baseTenantAccess, "pos", "edit")).toBe(true);
    expect(hasTenantPermission(baseTenantAccess, "pos", "full")).toBe(false);
  });

  it("allows tenant admins full access to enabled features while still respecting subscription gating", () => {
    const adminAccess: TenantAccessState = {
      ...baseTenantAccess,
      is_tenant_admin: true,
    };
    expect(hasTenantPermission(adminAccess, "products", "full")).toBe(true);
    expect(hasTenantPermission(adminAccess, "warehouses", "view")).toBe(false);
  });

  it("blocks edit and full permissions while preserving view when tenant is in read-only mode", () => {
    const readOnlyAdmin: TenantAccessState = {
      ...baseTenantAccess,
      is_tenant_admin: true,
      is_read_only: true,
    };
    expect(hasTenantPermission(readOnlyAdmin, "products", "view")).toBe(true);
    expect(hasTenantPermission(readOnlyAdmin, "products", "edit")).toBe(false);
    expect(hasTenantPermission(readOnlyAdmin, "products", "full")).toBe(false);

    const readOnlyStaff: TenantAccessState = {
      ...baseTenantAccess,
      is_read_only: true,
    };
    expect(hasTenantPermission(readOnlyStaff, "pos", "view")).toBe(true);
    expect(hasTenantPermission(readOnlyStaff, "pos", "edit")).toBe(false);
  });

  it("fails closed for unknown or unenabled feature keys and supports multi-key gates", () => {
    expect(isTenantFeatureEnabled(baseTenantAccess, "storefront")).toBe(false);
    expect(isTenantFeatureEnabled(baseTenantAccess, "invented_key")).toBe(false);
    expect(isTenantFeatureEnabled(baseTenantAccess, ["warehouses", "pos"])).toBe(true);
    expect(hasTenantPermission(baseTenantAccess, ["warehouses", "pos"], "edit")).toBe(true);
    expect(hasTenantPermission(baseTenantAccess, ["warehouses", "storefront"], "view")).toBe(false);
  });

  it("evaluates platform permissions and superadmin bypass", () => {
    const analyst: PlatformAccessState = {
      user_id: "p1",
      email: "analyst@supermart.musfiqdehan.com",
      full_name: "Analyst",
      platform_roles: ["support_agent"],
      permissions: { "platform.tenants": "view" },
    };
    expect(hasPlatformPermission(analyst, "platform.tenants", "view")).toBe(true);
    expect(hasPlatformPermission(analyst, "platform.tenants", "edit")).toBe(false);

    const superadmin: PlatformAccessState = {
      ...analyst,
      platform_roles: ["superadmin"],
    };
    expect(hasPlatformPermission(superadmin, "platform.features", "full")).toBe(true);
  });
});

describe("Multi-Tenant Host Classification", () => {
  it("recognizes apex marketing/platform hosts", () => {
    expect(classifyHost("localhost:3002").kind).toBe("apex");
    expect(classifyHost("supermart.musfiqdehan.com").kind).toBe("apex");
  });

  it("resolves tenant subdomains on localhost and production domain", () => {
    const localTenant = classifyHost("demo.localhost:3002");
    expect(localTenant.kind).toBe("tenant");
    if (localTenant.kind === "tenant") {
      expect(localTenant.subdomain).toBe("demo");
      expect(localTenant.isCustomDomain).toBe(false);
    }

    const prodTenant = classifyHost("kamal.supermart.musfiqdehan.com");
    expect(prodTenant.kind).toBe("tenant");
    if (prodTenant.kind === "tenant") {
      expect(prodTenant.subdomain).toBe("kamal");
      expect(prodTenant.isCustomDomain).toBe(false);
    }
  });

  it("identifies verified custom domains", () => {
    const custom = classifyHost("shop.freshmarket.com");
    expect(custom.kind).toBe("tenant");
    if (custom.kind === "tenant") {
      expect(custom.isCustomDomain).toBe(true);
      expect(custom.subdomain).toBeNull();
    }
  });
});
