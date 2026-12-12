"use client";

import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { toast } from "sonner";
import { Printer, QrCode } from "lucide-react";
import { inventoryApi } from "@/lib/api/modules/inventory.api";
import { productsApi } from "@/lib/api/modules/products.api";
import { queryKeys } from "@/lib/api/query-keys";
import { ApiError } from "@/lib/api/errors";
import { PageHeader } from "@/components/dashboard/page-header";
import { TenantPermissionGate } from "@/components/dashboard/permission-gate";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";

export default function LabelsStudioPage() {
  const [productId, setProductId] = useState("");
  const [previewData, setPreviewData] = useState<Record<string, unknown> | null>(null);

  const { data: products } = useQuery({
    queryKey: queryKeys.inventory.products(),
    queryFn: () => productsApi.list({ page_size: 100 }),
  });

  const { data: presets } = useQuery({
    queryKey: queryKeys.inventory.labelPresets,
    queryFn: () => inventoryApi.listLabelPresets(),
  });

  const generateMut = useMutation({
    mutationFn: () => inventoryApi.generateBarcode({ product_id: productId }),
    onSuccess: (res) => {
      setPreviewData(res);
      toast.success("Barcode generated for SKU.");
    },
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "Could not generate barcode."),
  });

  return (
    <TenantPermissionGate feature={["barcodes", "qrcodes"]} level="view">
      <div className="space-y-6">
        <PageHeader
          title="Barcode & Shelf-Label Studio"
          description="Generate SKU barcodes, inspect label presets, and print shelf tags."
        />

        <div className="grid gap-6 lg:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <QrCode className="h-4 w-4 text-primary" /> Generate Barcode / QR
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="space-y-1.5">
                <Label htmlFor="lb-prod">Select Product</Label>
                <Select id="lb-prod" value={productId} onChange={(e) => setProductId(e.target.value)}>
                  <option value="">Choose a product...</option>
                  {(products?.items ?? []).map((p) => (
                    <option key={p.id} value={p.id}>{p.name} ({p.sku})</option>
                  ))}
                </Select>
              </div>
              <div className="flex gap-2">
                <Button
                  disabled={!productId || generateMut.isPending}
                  onClick={() => generateMut.mutate()}
                >
                  Generate Barcode
                </Button>
                <Button variant="outline" onClick={() => window.print()} className="gap-1.5">
                  <Printer className="h-4 w-4" /> Print Page
                </Button>
              </div>
              {previewData ? (
                <pre className="rounded-lg border border-border bg-surface-subtle p-3 font-mono text-xs">
                  {JSON.stringify(previewData, null, 2)}
                </pre>
              ) : null}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Label Presets ({(presets?.items ?? []).length})</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2 text-sm">
              {(presets?.items ?? []).length === 0 ? (
                <p className="text-xs text-muted-foreground">Default thermal 50×30mm preset active.</p>
              ) : (
                (presets?.items ?? []).map((pr) => (
                  <div key={String(pr.id)} className="rounded-lg border border-border p-3">
                    <p className="font-medium text-foreground">{String(pr.name ?? "Preset")}</p>
                    <p className="text-xs text-muted-foreground">
                      {String(pr.width_mm ?? 50)}mm × {String(pr.height_mm ?? 30)}mm
                    </p>
                  </div>
                ))
              )}
            </CardContent>
          </Card>
        </div>
      </div>
    </TenantPermissionGate>
  );
}
