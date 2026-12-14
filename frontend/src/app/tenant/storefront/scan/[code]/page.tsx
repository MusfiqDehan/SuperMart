"use client";

import { use } from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { QrCode } from "lucide-react";
import { inventoryApi } from "@/lib/api/modules/inventory.api";
import { Button } from "@/components/ui/button";
import { formatMoney } from "@/lib/utils/format";

export default function PublicBarcodeScanPage({
  params,
}: {
  params: Promise<{ code: string }>;
}) {
  const { code } = use(params);
  const { data, isLoading, isError } = useQuery({
    queryKey: ["public-scan", code],
    queryFn: () => inventoryApi.publicScan(code),
    retry: false,
  });

  return (
    <div className="mx-auto max-w-lg px-4 py-16 text-center">
      <div className="rounded-2xl border border-border bg-card p-8">
        <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-xl bg-primary-soft text-primary">
          <QrCode className="h-6 w-6" />
        </div>
        <p className="mt-3 font-mono text-xs text-muted-foreground">Scanned Code: {code}</p>
        {isLoading ? (
          <p className="mt-4 text-sm text-muted-foreground">Resolving product...</p>
        ) : isError || !data ? (
          <p className="mt-4 text-sm text-muted-foreground">
            No matching product found for this barcode.
          </p>
        ) : (
          <div className="mt-4 space-y-2">
            <h1 className="font-heading text-2xl font-bold text-foreground">
              {String(data.name ?? data.product_name ?? "Product")}
            </h1>
            <p className="font-mono text-lg font-bold text-primary">
              {formatMoney(Number(data.selling_price ?? data.price ?? 0))}
            </p>
            <div className="pt-4">
              <Link href={`/products/${encodeURIComponent(String(data.slug ?? data.id ?? ""))}`}>
                <Button>View Product Details</Button>
              </Link>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
