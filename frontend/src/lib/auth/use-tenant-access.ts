"use client";

import { useQuery } from "@tanstack/react-query";
import { tenantsApi } from "@/lib/api/modules/tenants.api";
import { queryKeys } from "@/lib/api/query-keys";
import {
  hasTenantPermission,
  isTenantFeatureEnabled,
  type PermissionLevel,
} from "@/lib/permissions/rbac";

export function useTenantAccess() {
  const query = useQuery({
    queryKey: queryKeys.tenant.accessMe,
    queryFn: () => tenantsApi.getAccessMe(),
    staleTime: 60_000,
    gcTime: 10 * 60_000,
    retry: false,
  });

  return {
    ...query,
    access: query.data,
    isReadOnly: Boolean(query.data?.is_read_only),
    can: (featureKey: string | string[], level: PermissionLevel = "view") =>
      hasTenantPermission(query.data, featureKey, level),
    hasFeature: (featureKey: string | string[]) =>
      isTenantFeatureEnabled(query.data, featureKey),
  };
}
