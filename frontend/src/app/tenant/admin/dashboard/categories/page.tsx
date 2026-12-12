"use client";

import { API } from "@/lib/api/endpoints";
import { queryKeys } from "@/lib/api/query-keys";
import { SimpleResourcePage } from "@/components/tenant/simple-resource-page";

export default function CategoriesPage() {
  return (
    <SimpleResourcePage
      title="Categories"
      description="Organize your catalog aisles and storefront department taxonomy."
      endpoint={API.inventory.categories}
      queryKey={queryKeys.inventory.categories}
      feature="products"
      createLabel="Add Category"
      fields={[
        { name: "name", label: "Category Name", required: true, placeholder: "Fresh Produce" },
        { name: "description", label: "Description", placeholder: "Fruits, leafy greens, organic herbs" },
      ]}
    />
  );
}
