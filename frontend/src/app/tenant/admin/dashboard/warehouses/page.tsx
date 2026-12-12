"use client";

import { API } from "@/lib/api/endpoints";
import { queryKeys } from "@/lib/api/query-keys";
import { SimpleResourcePage } from "@/components/tenant/simple-resource-page";

export default function WarehousesPage() {
  return (
    <SimpleResourcePage
      title="Warehouses"
      description="Manage fulfillment centers, cold-storage rooms, and stockroom locations."
      endpoint={API.inventory.warehouses}
      queryKey={queryKeys.inventory.warehouses}
      feature="warehouses"
      createLabel="Add Warehouse"
      fields={[
        { name: "name", label: "Warehouse Name", required: true, placeholder: "Central Fulfillment Hub" },
        { name: "code", label: "Warehouse Code", required: true, placeholder: "WH-01" },
        { name: "address", label: "Address" },
      ]}
    />
  );
}
