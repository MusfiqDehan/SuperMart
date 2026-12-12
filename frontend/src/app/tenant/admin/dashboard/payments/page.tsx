"use client";

import { API } from "@/lib/api/endpoints";
import { queryKeys } from "@/lib/api/query-keys";
import { SimpleResourcePage } from "@/components/tenant/simple-resource-page";

export default function TenantPaymentsPage() {
  return (
    <SimpleResourcePage
      title="Storefront Payment Gateways"
      description="Configure your merchant SSLCommerz or cash-on-delivery credentials for customer checkout."
      endpoint={API.billing.tenantGateways}
      queryKey={queryKeys.tenant.paymentGateways}
      feature="storefront"
      createLabel="Configure Gateway"
      fields={[
        {
          name: "provider",
          label: "Provider",
          type: "select",
          defaultValue: "sslcommerz",
          options: [
            { value: "sslcommerz", label: "SSLCommerz" },
            { value: "cod", label: "Cash on Delivery" },
          ],
        },
        { name: "store_id", label: "Store ID", placeholder: "Merchant Store ID" },
        { name: "store_password", label: "Store Password / Secret" },
      ]}
    />
  );
}
