"use client";

import { useEffect } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { Download } from "lucide-react";
import { storefrontApi } from "@/lib/api/modules/storefront.api";
import { queryKeys } from "@/lib/api/query-keys";
import { StatusBadge } from "@/components/dashboard/status-badge";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { formatDateTime, formatMoney } from "@/lib/utils/format";

export default function CustomerOrdersPage() {
  const router = useRouter();
  const { data, isLoading, isError } = useQuery({
    queryKey: queryKeys.ecommerce.orders,
    queryFn: () => storefrontApi.listCustomerOrders(),
    retry: false,
  });

  useEffect(() => {
    if (isError) router.replace("/account/login");
  }, [isError, router]);

  return (
    <div className="mx-auto max-w-4xl space-y-6 px-4 py-10 sm:px-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="font-heading text-3xl font-bold">Order History</h1>
        <div className="flex flex-wrap gap-2">
          <Link href="/account/profile"><Button size="sm" variant="outline">Profile</Button></Link>
          <Link href="/account/addresses"><Button size="sm" variant="outline">Addresses</Button></Link>
          <Link href="/account/wishlist"><Button size="sm" variant="outline">Wishlist</Button></Link>
        </div>
      </div>

      {isLoading ? (
        <div className="h-40 animate-pulse rounded-xl border border-border bg-card" />
      ) : (data?.items ?? []).length === 0 ? (
        <Card>
          <CardContent className="py-12 text-center text-sm text-muted-foreground">
            You have not placed any orders yet.{" "}
            <Link href="/products" className="text-primary hover:underline">Start shopping</Link>
          </CardContent>
        </Card>
      ) : (
        <div className="space-y-3">
          {(data?.items ?? []).map((ord) => {
            const ordNum = String(ord.order_number ?? ord.id);
            return (
              <Card key={String(ord.id)}>
                <CardContent className="flex flex-wrap items-center justify-between gap-3 py-4 text-sm">
                  <div>
                    <Link
                      href={`/store/order?order=${encodeURIComponent(ordNum)}`}
                      className="font-mono font-semibold text-primary hover:underline"
                    >
                      {ordNum}
                    </Link>
                    <p className="text-xs text-muted-foreground">
                      {formatDateTime(ord.created_at as string | undefined)}
                    </p>
                  </div>
                  <div className="flex items-center gap-3">
                    <StatusBadge status={String(ord.status ?? "pending")} />
                    <span className="font-mono font-bold">
                      {formatMoney(Number(ord.grand_total ?? ord.total ?? 0))}
                    </span>
                    <Button
                      size="icon"
                      variant="ghost"
                      onClick={() => storefrontApi.downloadCustomerOrderInvoice(ordNum)}
                      aria-label="Download invoice"
                    >
                      <Download className="h-4 w-4" />
                    </Button>
                  </div>
                </CardContent>
              </Card>
            );
          })}
        </div>
      )}
    </div>
  );
}
