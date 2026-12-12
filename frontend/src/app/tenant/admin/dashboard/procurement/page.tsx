"use client";

import { useState } from "react";
import { API } from "@/lib/api/endpoints";
import { queryKeys } from "@/lib/api/query-keys";
import { SimpleResourcePage } from "@/components/tenant/simple-resource-page";
import { Button } from "@/components/ui/button";

export default function ProcurementPage() {
  const [tab, setTab] = useState<"suppliers" | "purchase_orders" | "receipts">("suppliers");

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap gap-2">
        {(
          [
            ["suppliers", "Suppliers"],
            ["purchase_orders", "Purchase Orders"],
            ["receipts", "Goods Receipts"],
          ] as const
        ).map(([id, label]) => (
          <Button
            key={id}
            size="sm"
            variant={tab === id ? "default" : "outline"}
            onClick={() => setTab(id)}
          >
            {label}
          </Button>
        ))}
      </div>

      {tab === "suppliers" ? (
        <SimpleResourcePage
          title="Suppliers"
          description="Wholesale vendors and replenishment partners."
          endpoint={API.inventory.suppliers}
          queryKey={queryKeys.inventory.suppliers}
          feature="inventory"
          createLabel="Add Supplier"
          fields={[
            { name: "name", label: "Supplier Name", required: true },
            { name: "email", label: "Email", type: "email" },
            { name: "phone", label: "Phone" },
            { name: "address", label: "Address" },
          ]}
        />
      ) : tab === "purchase_orders" ? (
        <SimpleResourcePage
          title="Purchase Orders"
          description="Track supplier purchase orders and incoming restock batches."
          endpoint={API.inventory.purchaseOrders}
          queryKey={queryKeys.inventory.purchaseOrders()}
          feature="inventory"
          createLabel="New PO"
          allowDelete={false}
          fields={[
            { name: "reference_number", label: "PO Reference", required: true, placeholder: "PO-2026-001" },
            { name: "notes", label: "Notes" },
          ]}
        />
      ) : (
        <SimpleResourcePage
          title="Goods Receipts"
          description="Verified warehouse receiving notes for delivered stock."
          endpoint={API.inventory.goodsReceipts}
          queryKey={queryKeys.inventory.goodsReceipts()}
          feature="inventory"
          createLabel="Record Receipt"
          allowDelete={false}
          fields={[
            { name: "reference_number", label: "Receipt Reference", required: true },
            { name: "notes", label: "Receiving Notes" },
          ]}
        />
      )}
    </div>
  );
}
