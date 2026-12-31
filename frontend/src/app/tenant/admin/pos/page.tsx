"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { ArrowLeft, LogOut, Minus, Plus, Search, ShoppingCart, Trash2 } from "lucide-react";
import { posApi } from "@/lib/api/modules/pos.api";
import { authApi } from "@/lib/api/modules/auth.api";
import { tenantsApi } from "@/lib/api/modules/tenants.api";
import { useTenantAccess } from "@/lib/auth/use-tenant-access";
import { canAccessBackofficeDashboard } from "@/lib/auth/workspace-landing";
import { clearPrivateCachesOnLogout } from "@/lib/pwa/register-sw";
import { useDebouncedValue } from "@/lib/hooks/use-debounced-value";
import { PwaInstallButton } from "@/components/pwa/install-prompt";
import { queryKeys } from "@/lib/api/query-keys";
import { ApiError } from "@/lib/api/errors";
import { Button } from "@/components/ui/button";
import { TenantPermissionGate } from "@/components/dashboard/permission-gate";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Badge } from "@/components/ui/badge";
import { formatMoney } from "@/lib/utils/format";

interface PosCartLine {
  productId: string;
  name: string;
  sku: string;
  unitPrice: number;
  quantity: number;
}

export default function WebPosTerminalPage() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const { access, isLoading: accessLoading, isError: accessError, hasFeature } = useTenantAccess();
  const [search, setSearch] = useState("");
  const debouncedSearch = useDebouncedValue(search, 250);
  const [cart, setCart] = useState<PosCartLine[]>([]);
  const [paymentMethod, setPaymentMethod] = useState("cash");

  useEffect(() => {
    if (!accessLoading && (accessError || !access)) {
      router.replace("/login?next=/pos");
    }
  }, [accessLoading, accessError, access, router]);

  const posEnabled = Boolean(access) && hasFeature("pos");

  const { data: branding } = useQuery({
    queryKey: queryKeys.tenant.branding,
    queryFn: () => tenantsApi.getBranding(),
    enabled: Boolean(access),
    staleTime: 2 * 60_000,
  });

  const showDashboardBack = canAccessBackofficeDashboard(access);

  async function handleLogout() {
    try {
      await authApi.tenantLogout();
    } catch {
      // ignore network failure
    }
    await clearPrivateCachesOnLogout();
    queryClient.clear();
    router.push("/login");
  }

  const { data: productsData, isLoading } = useQuery({
    queryKey: queryKeys.pos.products({ search: debouncedSearch }),
    queryFn: () =>
      posApi.listProducts({ search: debouncedSearch || undefined, page_size: 48 }),
    enabled: posEnabled,
    placeholderData: keepPreviousData,
  });

  const { data: methodsData } = useQuery({
    queryKey: queryKeys.pos.paymentMethods,
    queryFn: () => posApi.listPaymentMethods(),
    enabled: posEnabled,
  });

  const { data: todaySummary } = useQuery({
    queryKey: queryKeys.pos.todaySummary,
    queryFn: () => posApi.getTodaySummary(),
    enabled: posEnabled,
  });

  const checkoutMut = useMutation({
    mutationFn: () =>
      posApi.checkout({
        payment_method: paymentMethod,
        items: cart.map((line) => ({
          product_id: line.productId,
          quantity: line.quantity,
          unit_price: line.unitPrice,
        })),
      }),
    onSuccess: () => {
      toast.success("POS sale completed!");
      setCart([]);
      queryClient.invalidateQueries({ queryKey: queryKeys.pos.todaySummary });
      queryClient.invalidateQueries({ queryKey: ["pos", "orders"] });
    },
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "POS checkout failed."),
  });

  const addProduct = (p: Record<string, unknown>) => {
    const id = String(p.id);
    const price = Number(p.selling_price ?? p.price ?? 0);
    setCart((prev) => {
      const existing = prev.find((l) => l.productId === id);
      if (existing) {
        return prev.map((l) =>
          l.productId === id ? { ...l, quantity: l.quantity + 1 } : l
        );
      }
      return [
        ...prev,
        {
          productId: id,
          name: String(p.name ?? "Product"),
          sku: String(p.sku ?? ""),
          unitPrice: price,
          quantity: 1,
        },
      ];
    });
  };

  const subtotal = cart.reduce((acc, l) => acc + l.unitPrice * l.quantity, 0);

  return (
    <TenantPermissionGate feature="pos" level="view">
    <div className="flex min-h-screen flex-col bg-background text-foreground">
      <header className="flex h-14 items-center justify-between border-b border-border bg-card px-4">
        <div className="flex items-center gap-3">
          {showDashboardBack ? (
            <Link
              href="/dashboard/overview"
              className="inline-flex items-center gap-1.5 rounded-lg border border-border px-3 py-1.5 text-xs font-medium hover:bg-surface-subtle"
            >
              <ArrowLeft className="h-3.5 w-3.5" /> Dashboard
            </Link>
          ) : (
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => void handleLogout()}
              className="gap-1.5 text-xs"
            >
              <LogOut className="h-3.5 w-3.5" /> Sign Out
            </Button>
          )}
          <span className="font-heading text-base font-bold">
            {branding?.name ? `${branding.name} POS` : "Web POS Terminal"}
          </span>
        </div>
        <div className="flex items-center gap-2 text-xs">
          <PwaInstallButton
            surface="workspace"
            appName={`${branding?.name || "Store"} Workspace`}
            enabled={hasFeature("pwa_installable")}
            releases={branding?.app_releases?.workspace}
            variant="header"
          />
          <Badge variant="success">
            Today: {formatMoney(Number(todaySummary?.total_sales ?? todaySummary?.revenue ?? 0))}
          </Badge>
        </div>
      </header>

      <div className="grid flex-1 lg:grid-cols-12">
        {/* Product Grid */}
        <div className="border-r border-border p-4 lg:col-span-8">
          <div className="relative mb-4">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
            <Input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Scan barcode or search product name / SKU..."
              className="pl-9"
            />
          </div>

          {isLoading ? (
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 md:grid-cols-4">
              {Array.from({ length: 8 }).map((_, i) => (
                <div key={i} className="h-28 animate-pulse rounded-xl border border-border bg-card" />
              ))}
            </div>
          ) : (
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 md:grid-cols-4">
              {(productsData?.items ?? []).map((p) => (
                <button
                  key={String(p.id)}
                  type="button"
                  onClick={() => addProduct(p)}
                  className="flex flex-col justify-between rounded-xl border border-border bg-card p-3.5 text-left transition-colors hover:border-primary/50 hover:bg-primary-soft/20"
                >
                  <div>
                    <p className="line-clamp-2 text-sm font-semibold text-foreground">
                      {String(p.name)}
                    </p>
                    <p className="mt-0.5 font-mono text-[11px] text-muted-foreground">
                      {String(p.sku ?? "")}
                    </p>
                  </div>
                  <p className="mt-3 font-mono text-sm font-bold text-primary">
                    {formatMoney(Number(p.selling_price ?? p.price ?? 0))}
                  </p>
                </button>
              ))}
            </div>
          )}
        </div>

        {/* Cart & Checkout Panel */}
        <div className="flex flex-col justify-between bg-card p-4 lg:col-span-4">
          <div className="space-y-3">
            <div className="flex items-center justify-between border-b border-border pb-3">
              <div className="flex items-center gap-2 font-heading text-sm font-bold">
                <ShoppingCart className="h-4 w-4 text-primary" />
                Current Basket ({cart.reduce((s, l) => s + l.quantity, 0)})
              </div>
              {cart.length > 0 ? (
                <button
                  type="button"
                  onClick={() => setCart([])}
                  className="text-xs text-destructive hover:underline"
                >
                  Clear
                </button>
              ) : null}
            </div>

            {cart.length === 0 ? (
              <p className="py-12 text-center text-xs text-muted-foreground">
                Click any product or scan a barcode to add items to the register.
              </p>
            ) : (
              <div className="max-h-[50vh] space-y-2 overflow-y-auto">
                {cart.map((line) => (
                  <div
                    key={line.productId}
                    className="flex items-center justify-between gap-2 rounded-lg border border-border bg-background p-2.5 text-sm"
                  >
                    <div className="min-w-0 flex-1">
                      <p className="truncate font-medium text-foreground">{line.name}</p>
                      <p className="font-mono text-xs text-muted-foreground">
                        {formatMoney(line.unitPrice)} × {line.quantity}
                      </p>
                    </div>
                    <div className="flex items-center gap-1">
                      <Button
                        size="icon"
                        variant="outline"
                        className="h-7 w-7"
                        onClick={() =>
                          setCart((prev) =>
                            prev
                              .map((l) =>
                                l.productId === line.productId
                                  ? { ...l, quantity: l.quantity - 1 }
                                  : l
                              )
                              .filter((l) => l.quantity > 0)
                          )
                        }
                      >
                        <Minus className="h-3 w-3" />
                      </Button>
                      <span className="w-6 text-center font-mono text-xs">{line.quantity}</span>
                      <Button
                        size="icon"
                        variant="outline"
                        className="h-7 w-7"
                        onClick={() =>
                          setCart((prev) =>
                            prev.map((l) =>
                              l.productId === line.productId
                                ? { ...l, quantity: l.quantity + 1 }
                                : l
                            )
                          )
                        }
                      >
                        <Plus className="h-3 w-3" />
                      </Button>
                      <Button
                        size="icon"
                        variant="ghost"
                        className="h-7 w-7"
                        onClick={() =>
                          setCart((prev) => prev.filter((l) => l.productId !== line.productId))
                        }
                      >
                        <Trash2 className="h-3.5 w-3.5 text-destructive" />
                      </Button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="mt-6 space-y-4 border-t border-border pt-4">
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-muted-foreground">Payment Method</label>
              <Select value={paymentMethod} onChange={(e) => setPaymentMethod(e.target.value)}>
                {(methodsData?.items ?? []).length > 0 ? (
                  (methodsData?.items ?? []).map((m) => (
                    <option key={String(m.id ?? m.code)} value={String(m.code ?? m.name)}>
                      {String(m.name ?? m.code)}
                    </option>
                  ))
                ) : (
                  <>
                    <option value="cash">Cash</option>
                    <option value="card">Card</option>
                    <option value="mobile">Mobile Wallet</option>
                  </>
                )}
              </Select>
            </div>

            <div className="flex items-center justify-between text-base font-bold">
              <span>Total Due</span>
              <span className="font-mono text-primary">{formatMoney(subtotal)}</span>
            </div>

            <Button
              className="w-full"
              size="lg"
              disabled={cart.length === 0 || checkoutMut.isPending}
              onClick={() => checkoutMut.mutate()}
            >
              {checkoutMut.isPending ? "Processing Sale..." : `Complete Sale · ${formatMoney(subtotal)}`}
            </Button>
          </div>
        </div>
      </div>
    </div>
    </TenantPermissionGate>
  );
}
