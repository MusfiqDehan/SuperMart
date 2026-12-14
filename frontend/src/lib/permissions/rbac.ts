export type PermissionLevel = "none" | "view" | "edit" | "full";

export const PERMISSION_RANK: Record<PermissionLevel, number> = {
  none: 0,
  view: 1,
  edit: 2,
  full: 3,
};

export interface TenantAccessState {
  user_id: string;
  email: string;
  full_name: string;
  role_slugs: string[];
  is_tenant_admin: boolean;
  is_read_only?: boolean;
  permissions: Record<string, PermissionLevel>;
  enabled_features: string[];
  package_gated_features: string[];
  profile_picture?: {
    id: string;
    url: string;
    mime_type: string;
    original_filename: string;
  } | null;
}

export interface PlatformAccessState {
  user_id: string;
  email: string;
  full_name: string;
  platform_roles: string[];
  permissions: Record<string, PermissionLevel>;
  profile_picture?: {
    id: string;
    url: string;
  } | null;
}

/**
 * Fail-closed check across all 4 authorization layers for tenant features:
 * 1-3: Global feature status + purchased subscription package + platform admin per-tenant override
 *      (all resolved authoritatively by backend into `access.enabled_features`)
 * 4: User role permission level >= required level (tenant admins get `full` ONLY on enabled features!)
 */
export function isTenantFeatureEnabled(
  access: TenantAccessState | null | undefined,
  featureKey: string | string[]
): boolean {
  if (!access) return false;
  const enabled = access.enabled_features ?? [];
  if (Array.isArray(featureKey)) {
    return featureKey.some((key) => enabled.includes(key));
  }
  return enabled.includes(featureKey);
}

export function hasTenantPermission(
  access: TenantAccessState | null | undefined,
  featureKey: string | string[],
  requiredLevel: PermissionLevel = "view"
): boolean {
  if (!access) return false;
  if (access.is_read_only && requiredLevel !== "view") {
    return false;
  }
  const keys = Array.isArray(featureKey) ? featureKey : [featureKey];
  return keys.some((key) => {
    if (!isTenantFeatureEnabled(access, key)) {
      return false;
    }
    if (access.is_tenant_admin) {
      return true;
    }
    const actual = access.permissions?.[key] ?? "none";
    return (PERMISSION_RANK[actual] ?? 0) >= (PERMISSION_RANK[requiredLevel] ?? 0);
  });
}

export function hasPlatformPermission(
  access: PlatformAccessState | null | undefined,
  moduleKey: string,
  requiredLevel: PermissionLevel = "view"
): boolean {
  if (!access) return false;
  if (access.platform_roles?.includes("superadmin")) {
    return true;
  }
  const actual = access.permissions?.[moduleKey] ?? "none";
  return (PERMISSION_RANK[actual] ?? 0) >= (PERMISSION_RANK[requiredLevel] ?? 0);
}
