import { describe, expect, it } from "vitest";
import {
  hasPlatformPermission,
  hasTenantPermission,
  isTenantFeatureEnabled,
  type PlatformAccessState,
  type TenantAccessState,
} from "@/lib/permissions/rbac";
import { ALL_PLUGIN_FEATURE_KEYS } from "@/lib/api/modules/integrations.api";

function makeTenantAccess(overrides: Partial<TenantAccessState> = {}): TenantAccessState {
  return {
    user_id: "u1",
    email: "owner@demo.localhost",
    full_name: "Demo Owner",
    role_slugs: ["admin"],
    is_tenant_admin: true,
    is_read_only: false,
    permissions: {},
    enabled_features: ["dashboard"],
    package_gated_features: ["dashboard", "integrations", ...ALL_PLUGIN_FEATURE_KEYS],
    ...overrides,
  };
}

describe("Integrations 4-layer hierarchical gating", () => {
  it("hides integrations when neither parent nor plugins are enabled", () => {
    const access = makeTenantAccess({ enabled_features: ["dashboard"] });
    expect(isTenantFeatureEnabled(access, "integrations")).toBe(false);
    expect(isTenantFeatureEnabled(access, [...ALL_PLUGIN_FEATURE_KEYS])).toBe(false);
    expect(hasTenantPermission(access, "integration_steadfast", "view")).toBe(false);
  });

  it("exposes strictly the entitled plugin and blocks unentitled siblings", () => {
    const access = makeTenantAccess({
      enabled_features: ["dashboard", "integrations", "integration_steadfast"],
    });
    expect(hasTenantPermission(access, "integrations", "view")).toBe(true);
    expect(hasTenantPermission(access, "integration_steadfast", "edit")).toBe(true);
    expect(hasTenantPermission(access, "integration_pathao", "view")).toBe(false);
    expect(hasTenantPermission(access, "integration_bkash_merchant", "view")).toBe(false);
    expect(hasTenantPermission(access, "integration_stripe", "view")).toBe(false);
    expect(ALL_PLUGIN_FEATURE_KEYS).toContain("integration_stripe");
  });

  it("enforces non-admin role permission levels on entitled plugins", () => {
    const viewer = makeTenantAccess({
      is_tenant_admin: false,
      role_slugs: ["staff"],
      enabled_features: ["integrations", "integration_gmail_smtp"],
      permissions: {
        integrations: "view",
        integration_gmail_smtp: "view",
      },
    });
    expect(hasTenantPermission(viewer, "integration_gmail_smtp", "view")).toBe(true);
    expect(hasTenantPermission(viewer, "integration_gmail_smtp", "edit")).toBe(false);
  });

  it("blocks edits on enabled plugins when tenant is read-only", () => {
    const roAdmin = makeTenantAccess({
      is_read_only: true,
      enabled_features: ["integrations", "integration_sslcommerz"],
    });
    expect(hasTenantPermission(roAdmin, "integration_sslcommerz", "view")).toBe(true);
    expect(hasTenantPermission(roAdmin, "integration_sslcommerz", "edit")).toBe(false);
  });

  it("checks platform.integrations module permission accurately", () => {
    const manager: PlatformAccessState = {
      user_id: "p1",
      email: "mgr@supermart.test",
      full_name: "Manager",
      platform_roles: ["platform_manager"],
      permissions: { "platform.integrations": "view" },
    };
    const superadmin: PlatformAccessState = {
      user_id: "p0",
      email: "sa@supermart.test",
      full_name: "Superadmin",
      platform_roles: ["superadmin"],
      permissions: {},
    };
    expect(hasPlatformPermission(manager, "platform.integrations", "view")).toBe(true);
    expect(hasPlatformPermission(manager, "platform.integrations", "edit")).toBe(false);
    expect(hasPlatformPermission(superadmin, "platform.integrations", "full")).toBe(true);
  });
});
