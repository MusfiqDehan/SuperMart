"use client";

import { API } from "@/lib/api/endpoints";
import { queryKeys } from "@/lib/api/query-keys";
import { SimpleResourcePage } from "@/components/tenant/simple-resource-page";

export default function TenantShippingPage() {
  return (
    <SimpleResourcePage
      title="Shipping & Delivery Methods"
      description="Configure flat-rate delivery tiers, express courier options, and free-shipping thresholds."
      endpoint={API.ecommerce.adminShippingMethods}
      queryKey={queryKeys.ecommerce.adminShippingMethods}
      feature="storefront"
      createLabel="Add Delivery Method"
      fields={[
        { name: "name", label: "Method Name", required: true, placeholder: "Same-Day Grocery Express" },
        { name: "description", label: "Description", placeholder: "Delivered within 2 hours" },
        { name: "flat_fee", label: "Delivery Fee", type: "number", required: true, defaultValue: "5" },
        { name: "free_above", label: "Free Shipping Threshold (optional)", type: "number", placeholder: "75" },
        { name: "estimated_days", label: "Estimated Window", placeholder: "Same day / 1-2 days" },
      ]}
    />
  );
}
