"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import {
  AlertTriangle,
  DollarSign,
  Package,
  ShoppingBag,
  ShoppingCart,
  Users,
} from "lucide-react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { analyticsApi } from "@/lib/api/modules/analytics.api";
import { customersApi } from "@/lib/api/modules/customers.api";
import { ordersApi } from "@/lib/api/modules/orders.api";
import { queryKeys } from "@/lib/api/query-keys";
import { useTenantAccess } from "@/lib/auth/use-tenant-access";
import { useUiStore } from "@/stores/ui.store";
import { PageHeader } from "@/components/dashboard/page-header";
import { KpiCard } from "@/components/dashboard/kpi-card";
import { StatusBadge } from "@/components/dashboard/status-badge";
import { TenantPermissionGate } from "@/components/dashboard/permission-gate";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { formatDateTime, formatMoney } from "@/lib/utils/format";

export default function TenantOverviewPage() {
  const activeBranchId = useUiStore((s) => s.activeBranchId);
  const { hasFeature, can } = useTenantAccess();
  const branchParam = activeBranchId || undefined;
  const hasDashboard = hasFeature("dashboard");
  const hasOnlineOrders = hasFeature("ecommerce_orders") && can("ecommerce_orders", "view");
  const hasCustomers = hasFeature(["customers", "ecommerce_customers"]) && can(["customers", "ecommerce_customers"], "view");
  const hasPos = hasFeature("pos") && can("pos", "view");
  const canCreateProduct = hasFeature("products") && can("products", "edit");

  const { data: summary, isLoading } = useQuery({
    queryKey: queryKeys.inventory.dashboardSummary({ branch_id: branchParam }),
    queryFn: () => analyticsApi.getDashboardSummary({ branch_id: branchParam }),
    enabled: hasDashboard,
  });

  const { data: salesData, isLoading: salesLoading } = useQuery({
    queryKey: queryKeys.inventory.dashboardSales({ branch_id: branchParam, days: 30 }),
    queryFn: () => analyticsApi.getDashboardSales({ branch_id: branchParam, days: 30 }),
    enabled: hasDashboard,
  });

  const { data: lowStockData } = useQuery({
    queryKey: queryKeys.inventory.lowStock,
    queryFn: () => analyticsApi.getDashboardLowStock(),
    enabled: hasDashboard,
  });

  const { data: recentOrders, isLoading: ordersLoading } = useQuery({
    queryKey: queryKeys.ecommerce.adminOrders({ limit: 6 }),
    queryFn: () => ordersApi.listOnlineOrders({ page_size: 6 }),
    enabled: hasOnlineOrders,
  });

  const { data: customersData } = useQuery({
    queryKey: queryKeys.inventory.customers({ page_size: 50 }),
    queryFn: () => customersApi.listPosCustomers({ page_size: 50 }),
    enabled: hasCustomers,
  });

  const series = (() => {
    const recentSales = Array.isArray(salesData?.recent_sales)
      ? (salesData.recent_sales as Array<Record<string, unknown>>)
      : [];
    const trend = Array.isArray(salesData?.sales_trend)
      ? (salesData.sales_trend as Array<Record<string, unknown>>)
      : Array.isArray(salesData?.series)
      ? (salesData.series as Array<Record<string, unknown>>)
      : [];

    if (recentSales.length >= 2) {
      const byDay = new Map<string, number>();
      for (const row of [...recentSales].reverse()) {
        const dt = row.created_at ? new Date(String(row.created_at)) : null;
        const label = dt && !Number.isNaN(dt.getTime())
          ? dt.toLocaleDateString("en-US", { month: "short", day: "numeric" })
          : String(row.ref_number ?? "");
        byDay.set(label, Number(((byDay.get(label) ?? 0) + Number(row.total ?? 0)).toFixed(2)));
      }
      return Array.from(byDay.entries()).map(([date, total]) => ({ date, total }));
    }

    return trend.map((row) => ({
      date: String(row.label ?? row.date ?? row.period_key ?? ""),
      total: Number(row.total ?? 0),
    }));
  })();

  const lowStockItems = Array.isArray(lowStockData)
    ? (lowStockData as Array<Record<string, unknown>>)
    : Array.isArray(lowStockData?.items)
    ? (lowStockData.items as Array<Record<string, unknown>>)
    : [];

  const posOrderCount = Number(summary?.order_count ?? summary?.total_orders ?? 0);
  const onlineOrderItems = recentOrders?.items ?? [];
  const totalProducts = Number(summary?.product_count ?? summary?.total_products ?? 0);
  const totalCustomers = Number(
    summary?.total_customers ?? customersData?.items?.length ?? 0
  );

  return (
    <TenantPermissionGate feature="dashboard" level="view">
    <div className="space-y-6">
      <PageHeader
        title="Store Overview"
        description="Live revenue, orders, inventory health, and fulfillment queues across online & POS channels."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            {hasPos ? (
              <Link href="/pos">
                <Button variant="outline" size="sm" className="gap-1.5">
                  <ShoppingCart className="h-3.5 w-3.5" /> Open Web POS
                </Button>
              </Link>
            ) : null}
            {canCreateProduct ? (
              <Link href="/dashboard/products/new">
                <Button size="sm">Add Product</Button>
              </Link>
            ) : null}
          </div>
        }
      />

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <KpiCard
          title="Total Revenue"
          value={formatMoney(Number(summary?.total_revenue ?? summary?.total_sales ?? 0))}
          subtitle={`${posOrderCount} completed POS sales`}
          icon={DollarSign}
          loading={isLoading}
        />
        <KpiCard
          title="Orders"
          value={posOrderCount + onlineOrderItems.length}
          subtitle={`${posOrderCount} POS · ${onlineOrderItems.length}+ storefront`}
          icon={ShoppingBag}
          loading={isLoading}
        />
        <KpiCard
          title="Active Products"
          value={totalProducts}
          subtitle={`${Number(summary?.low_stock_count ?? lowStockItems.length)} low-stock alerts`}
          icon={Package}
          loading={isLoading}
        />
        <KpiCard
          title="Customers"
          value={totalCustomers}
          subtitle={`${Number(summary?.branch_count ?? 0)} branches · ${Number(summary?.warehouse_count ?? 0)} warehouses`}
          icon={Users}
          loading={isLoading}
        />
      </div>

      <div className="grid gap-6 lg:grid-cols-12">
        <Card className="lg:col-span-8">
          <CardHeader className="flex flex-row items-center justify-between">
            <CardTitle>Sales Trend (Last 30 Days)</CardTitle>
            <Link href="/dashboard/reports" className="text-xs font-medium text-primary hover:underline">
              Full Reports →
            </Link>
          </CardHeader>
          <CardContent>
            {salesLoading ? (
              <Skeleton className="h-72 w-full" />
            ) : series.length === 0 ? (
              <div className="flex h-72 items-center justify-center text-sm text-muted-foreground">
                No sales recorded in this period yet. Complete a POS or storefront checkout to see live charts.
              </div>
            ) : (
              <div className="h-72 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={series}>
                    <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
                    <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Area
                      type="monotone"
                      dataKey="total"
                      name="Revenue"
                      stroke="var(--primary)"
                      fill="var(--primary)"
                      fillOpacity={0.18}
                    />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            )}
          </CardContent>
        </Card>

        <Card className="lg:col-span-4">
          <CardHeader className="flex flex-row items-center justify-between">
            <CardTitle className="flex items-center gap-2">
              <AlertTriangle className="h-4 w-4 text-warning" /> Low Stock Alerts
            </CardTitle>
            <Link href="/dashboard/inventory" className="text-xs font-medium text-primary hover:underline">
              Inventory
            </Link>
          </CardHeader>
          <CardContent>
            {lowStockItems.length === 0 ? (
              <p className="py-12 text-center text-sm text-muted-foreground">
                All SKUs are above reorder thresholds.
              </p>
            ) : (
              <div className="divide-y divide-border">
                {lowStockItems.slice(0, 6).map((item, idx) => (
                  <div key={String(item.id ?? idx)} className="flex items-center justify-between py-2.5 text-sm">
                    <div className="min-w-0 pr-2">
                      <p className="truncate font-medium text-foreground">
                        {String(item.product_name ?? item.name ?? "SKU")}
                      </p>
                      <p className="font-mono text-xs text-muted-foreground">
                        {String(item.product_sku ?? item.sku ?? "")}
                      </p>
                    </div>
                    <span className="rounded bg-warning/15 px-2 py-0.5 font-mono text-xs font-semibold text-warning">
                      {Math.round(Number(item.quantity ?? item.stock_quantity ?? 0))} left
                    </span>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      {hasOnlineOrders ? (
      <Card>
        <CardHeader className="flex flex-row items-center justify-between">
          <CardTitle>Recent Online Orders</CardTitle>
          <Link href="/dashboard/orders" className="text-xs font-medium text-primary hover:underline">
            View All Orders
          </Link>
        </CardHeader>
        <CardContent>
          {ordersLoading ? (
            <Skeleton className="h-36 w-full" />
          ) : onlineOrderItems.length === 0 ? (
            <p className="py-8 text-center text-sm text-muted-foreground">
              No online orders placed yet.
            </p>
          ) : (
            <div className="divide-y divide-border">
              {onlineOrderItems.slice(0, 6).map((ord) => {
                const snap = ord.shipping_snapshot as { full_name?: string } | undefined;
                const customerLabel = String(
                  ord.customer_name ?? snap?.full_name ?? ord.email ?? ord.customer_email ?? "Guest"
                );
                return (
                <div
                  key={String(ord.id)}
                  className="flex flex-wrap items-center justify-between gap-2 py-3 text-sm"
                >
                  <div>
                    <Link
                      href={`/dashboard/orders/${String(ord.id)}`}
                      className="font-mono font-semibold text-primary hover:underline"
                    >
                      {String(ord.order_number ?? ord.id)}
                    </Link>
                    <p className="text-xs text-muted-foreground">
                      {customerLabel} ·{" "}
                      {formatDateTime(ord.created_at as string | undefined)}
                    </p>
                  </div>
                  <div className="flex items-center gap-3">
                    <StatusBadge status={String(ord.status ?? "pending")} />
                    <span className="font-mono font-semibold text-foreground">
                      {formatMoney(Number(ord.grand_total ?? ord.total ?? 0))}
                    </span>
                  </div>
                </div>
                );
              })}
            </div>
          )}
        </CardContent>
      </Card>
      ) : null}
    </div>
    </TenantPermissionGate>
  );
}
