import { PageHeader } from "@/components/dashboard/page-header";
import { ProductForm } from "@/components/tenant/product-form";
import { TenantPermissionGate } from "@/components/dashboard/permission-gate";

export default function NewProductPage() {
  return (
    <TenantPermissionGate feature="products" level="edit">
      <div className="space-y-6">
        <PageHeader
          title="Add Product"
          description="Create a new catalog SKU for both physical POS lanes and your online storefront."
        />
        <ProductForm />
      </div>
    </TenantPermissionGate>
  );
}
