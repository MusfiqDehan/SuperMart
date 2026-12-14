"use client";

import { useQuery } from "@tanstack/react-query";
import { platformApi } from "@/lib/api/modules/platform.api";
import { queryKeys } from "@/lib/api/query-keys";
import { hasPlatformPermission, type PermissionLevel } from "@/lib/permissions/rbac";

export function usePlatformAccess() {
  const query = useQuery({
    queryKey: queryKeys.platform.permissions,
    queryFn: () => platformApi.getPermissions(),
    staleTime: 2 * 60_000,
    gcTime: 10 * 60_000,
    retry: false,
  });

  return {
    ...query,
    access: query.data,
    can: (moduleKey: string, level: PermissionLevel = "view") =>
      hasPlatformPermission(query.data, moduleKey, level),
  };
}
