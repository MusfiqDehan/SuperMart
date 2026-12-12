"use client";

import { API } from "@/lib/api/endpoints";
import { queryKeys } from "@/lib/api/query-keys";
import { SimpleResourcePage } from "@/components/tenant/simple-resource-page";

export default function BrandsPage() {
  return (
    <SimpleResourcePage
      title="Brands"
      description="Manage supplier and private-label brands available for storefront filtering."
      endpoint={API.inventory.brands}
      queryKey={queryKeys.inventory.brands}
      feature="products"
      createLabel="Add Brand"
      fields={[
        { name: "name", label: "Brand Name", required: true, placeholder: "Green Valley Organics" },
        { name: "description", label: "Description" },
      ]}
    />
  );
}
