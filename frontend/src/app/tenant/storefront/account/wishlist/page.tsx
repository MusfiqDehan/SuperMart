"use client";

import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Trash2 } from "lucide-react";
import { storefrontApi } from "@/lib/api/modules/storefront.api";
import { queryKeys } from "@/lib/api/query-keys";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { formatMoney } from "@/lib/utils/format";

export default function CustomerWishlistPage() {
  const queryClient = useQueryClient();
  const { data, isLoading } = useQuery({
    queryKey: queryKeys.ecommerce.wishlist,
    queryFn: () => storefrontApi.listWishlist(),
    retry: false,
  });

  const removeMut = useMutation({
    mutationFn: (productId: string) => storefrontApi.removeFromWishlist(productId),
    onSuccess: () => {
      toast.success("Removed from wishlist.");
      queryClient.invalidateQueries({ queryKey: queryKeys.ecommerce.wishlist });
    },
  });

  return (
    <div className="mx-auto max-w-4xl space-y-6 px-4 py-10 sm:px-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="font-heading text-3xl font-bold">Saved Wishlist</h1>
        <Link href="/account/orders"><Button size="sm" variant="outline">Back to Orders</Button></Link>
      </div>

      {isLoading ? (
        <div className="h-36 animate-pulse rounded-xl border border-border bg-card" />
      ) : (data?.items ?? []).length === 0 ? (
        <Card>
          <CardContent className="py-12 text-center text-sm text-muted-foreground">
            Your wishlist is empty.
          </CardContent>
        </Card>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2">
          {(data?.items ?? []).map((item) => {
            const pid = String(item.product_id ?? item.product ?? item.id);
            return (
              <Card key={pid}>
                <CardContent className="flex items-center justify-between gap-3 py-4 text-sm">
                  <div>
                    <Link
                      href={`/products/${encodeURIComponent(String(item.product_slug ?? pid))}`}
                      className="font-semibold text-foreground hover:text-primary hover:underline"
                    >
                      {String(item.product_name ?? item.name ?? "Saved Item")}
                    </Link>
                    {item.selling_price !== undefined ? (
                      <p className="font-mono text-xs text-primary">
                        {formatMoney(Number(item.selling_price))}
                      </p>
                    ) : null}
                  </div>
                  <Button size="icon" variant="ghost" onClick={() => removeMut.mutate(pid)}>
                    <Trash2 className="h-4 w-4 text-destructive" />
                  </Button>
                </CardContent>
              </Card>
            );
          })}
        </div>
      )}
    </div>
  );
}
