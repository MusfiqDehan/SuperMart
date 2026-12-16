"use client";

import { useSystemHealth } from "@/features/platform/system-health/use-system-health";
import { SystemHealthView } from "@/features/platform/system-health/system-health-view";

export default function PlatformSystemHealthPage() {
  const { data, isLoading, isError, isFetching, refetch } = useSystemHealth();

  return (
    <SystemHealthView
      data={data}
      isLoading={isLoading}
      isError={isError}
      isFetching={isFetching}
      onRefresh={() => void refetch()}
    />
  );
}
