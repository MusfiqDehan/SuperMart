"use client";

import { API } from "@/lib/api/endpoints";
import { queryKeys } from "@/lib/api/query-keys";
import { SimpleResourcePage } from "@/components/tenant/simple-resource-page";

export default function TenantCouponsPage() {
  return (
    <SimpleResourcePage
      title="Coupons"
      description="Create promotional discount codes usable across your online storefront checkout and POS."
      endpoint={API.inventory.coupons}
      queryKey={queryKeys.inventory.coupons}
      feature="pos"
      createLabel="Create Coupon"
      fields={[
        { name: "code", label: "Coupon Code", required: true, placeholder: "FRESH15" },
        {
          name: "discount_type",
          label: "Discount Type",
          type: "select",
          defaultValue: "percentage",
          options: [
            { value: "percentage", label: "Percentage (%)" },
            { value: "fixed", label: "Fixed Amount" },
          ],
        },
        { name: "discount_value", label: "Value", type: "number", required: true, defaultValue: "10" },
        { name: "min_order_amount", label: "Minimum Order Amount", type: "number", defaultValue: "0" },
      ]}
    />
  );
}
