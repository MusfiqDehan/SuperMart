import type { ReactNode } from "react";
import { TenantShell } from "@/components/tenant/tenant-shell";

export default function TenantDashboardLayout({ children }: { children: ReactNode }) {
  return <TenantShell>{children}</TenantShell>;
}
