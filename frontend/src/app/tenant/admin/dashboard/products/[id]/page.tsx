"use client";

import { use } from "react";
import { useQuery } from "@tanstack/react-query";
import { productsApi } from "@/lib/api/modules/products.api";
import { queryKeys } from "@/lib/api/query-keys";
import { PageHeader } from "@/components/dashboard/page-header";
import { ProductForm } from "@/components/tenant/product-form";
import { TenantPermissionGate } from "@/components/dashboard/permission-gate";
import { Skeleton } from "@/components/ui/skeleton";

export default function EditProductPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = use(params);
  const { data, isLoading } = useQuery({
    queryKey: queryKeys.inventory.product(id),
    queryFn: () => productsApi.get(id),
  });

  return (
    <TenantPermissionGate feature="products" level="edit">
      <div className="space-y-6">
        <PageHeader title="Edit Product" description={data ? `SKU: ${data.sku}` : "Loading SKU..."} />
        {isLoading ? <Skeleton className="h-96 w-full" /> : data ? <ProductForm initial={data} /> : null}
      </div>
    </TenantPermissionGate>
  );
}
