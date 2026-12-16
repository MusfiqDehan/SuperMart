"use client";

import { useQuery } from "@tanstack/react-query";
import { platformApi } from "@/lib/api/modules/platform.api";
import { queryKeys } from "@/lib/api/query-keys";

export function useSystemHealth() {
  return useQuery({
    queryKey: queryKeys.platform.systemHealth,
    queryFn: () => platformApi.getSystemHealth(),
    refetchInterval: 30_000,
    staleTime: 25_000,
  });
}
