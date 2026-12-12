"use client";

import { useState } from "react";
import { API } from "@/lib/api/endpoints";
import { queryKeys } from "@/lib/api/query-keys";
import { SimpleResourcePage } from "@/components/tenant/simple-resource-page";
import { Button } from "@/components/ui/button";

export default function TenantDiscountsPage() {
  const [tab, setTab] = useState<"promotions" | "vouchers">("promotions");

  return (
    <div className="space-y-4">
      <div className="flex gap-2">
        <Button size="sm" variant={tab === "promotions" ? "default" : "outline"} onClick={() => setTab("promotions")}>
          Discount Campaigns
        </Button>
        <Button size="sm" variant={tab === "vouchers" ? "default" : "outline"} onClick={() => setTab("vouchers")}>
          Gift Vouchers
        </Button>
      </div>

      {tab === "promotions" ? (
        <SimpleResourcePage
          title="Discount Campaigns"
          description="Automatic seasonal sales, flash markdowns, and eligibility rules."
          endpoint={API.inventory.promotions}
          queryKey={queryKeys.inventory.promotions}
          feature="pos"
          createLabel="New Campaign"
          fields={[
            { name: "name", label: "Campaign Name", required: true, placeholder: "Weekend Produce Sale" },
            {
              name: "discount_type",
              label: "Type",
              type: "select",
              defaultValue: "percentage",
              options: [
                { value: "percentage", label: "Percentage (%)" },
                { value: "fixed", label: "Fixed Amount" },
              ],
            },
            { name: "discount_value", label: "Discount Value", type: "number", required: true, defaultValue: "15" },
          ]}
        />
      ) : (
        <SimpleResourcePage
          title="Gift Vouchers"
          description="Issue prepaid gift cards redeemable at POS and online checkout."
          endpoint={API.inventory.giftVouchers}
          queryKey={queryKeys.inventory.giftVouchers}
          feature="pos"
          createLabel="Issue Voucher"
          fields={[
            { name: "code", label: "Voucher Code", required: true, placeholder: "GIFT-500" },
            { name: "initial_amount", label: "Face Value", type: "number", required: true, defaultValue: "50" },
          ]}
        />
      )}
    </div>
  );
}
