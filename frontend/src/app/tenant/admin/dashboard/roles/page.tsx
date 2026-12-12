"use client";

import Link from "next/link";
import { KeyRound } from "lucide-react";
import { API } from "@/lib/api/endpoints";
import { queryKeys } from "@/lib/api/query-keys";
import { SimpleResourcePage } from "@/components/tenant/simple-resource-page";
import { Button } from "@/components/ui/button";

export default function TenantRolesPage() {
  return (
    <div className="space-y-4">
      <div className="flex justify-end">
        <Link href="/dashboard/permissions">
          <Button variant="outline" size="sm" className="gap-1.5">
            <KeyRound className="h-3.5 w-3.5" /> Configure Permission Matrix
          </Button>
        </Link>
      </div>
      <SimpleResourcePage
        title="Store Roles"
        description="Define custom operational roles such as Cashier, Inventory Lead, and Store Manager."
        endpoint={API.access.roles}
        queryKey={queryKeys.tenant.roles}
        createLabel="Create Role"
        fields={[
          { name: "name", label: "Role Name", required: true, placeholder: "Warehouse Supervisor" },
          { name: "slug", label: "Slug", placeholder: "warehouse_supervisor" },
          { name: "description", label: "Description" },
        ]}
      />
    </div>
  );
}
