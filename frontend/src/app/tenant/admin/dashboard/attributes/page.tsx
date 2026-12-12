"use client";

import { useState } from "react";
import { API } from "@/lib/api/endpoints";
import { queryKeys } from "@/lib/api/query-keys";
import { SimpleResourcePage } from "@/components/tenant/simple-resource-page";
import { Button } from "@/components/ui/button";

export default function AttributesUnitsPage() {
  const [tab, setTab] = useState<"attributes" | "units" | "warranties">("attributes");

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap gap-2">
        {(["attributes", "units", "warranties"] as const).map((t) => (
          <Button
            key={t}
            size="sm"
            variant={tab === t ? "default" : "outline"}
            onClick={() => setTab(t)}
            className="capitalize"
          >
            {t}
          </Button>
        ))}
      </div>

      {tab === "attributes" ? (
        <SimpleResourcePage
          title="Variant Attributes"
          description="Define selectable attributes such as Weight, Pack Size, Flavor, or Color."
          endpoint={API.inventory.variantAttributes}
          queryKey={queryKeys.inventory.variantAttributes}
          feature="products"
          createLabel="Add Attribute"
          fields={[
            { name: "name", label: "Attribute Name", required: true, placeholder: "Pack Size" },
          ]}
        />
      ) : tab === "units" ? (
        <SimpleResourcePage
          title="Measurement Units"
          description="Units of measure for grocery weights, bottles, cartons, and packs."
          endpoint={API.inventory.units}
          queryKey={queryKeys.inventory.units}
          feature="products"
          createLabel="Add Unit"
          fields={[
            { name: "name", label: "Unit Name", required: true, placeholder: "Kilogram" },
            { name: "short_name", label: "Short Symbol", required: true, placeholder: "kg" },
          ]}
        />
      ) : (
        <SimpleResourcePage
          title="Warranties"
          description="Standard warranty policies attachable to electronics and appliances."
          endpoint={API.inventory.warranties}
          queryKey={queryKeys.inventory.warranties}
          feature="products"
          createLabel="Add Warranty"
          fields={[
            { name: "name", label: "Warranty Title", required: true, placeholder: "12 Month Replacement" },
            { name: "duration", label: "Duration (months)", type: "number", defaultValue: "12" },
          ]}
        />
      )}
    </div>
  );
}
