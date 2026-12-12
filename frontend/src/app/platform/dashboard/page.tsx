"use client";

import { useState } from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import {
  Activity,
  Building2,
  CheckCircle2,
  Clock,
  DollarSign,
  PauseCircle,
  TrendingUp,
} from "lucide-react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { platformApi } from "@/lib/api/modules/platform.api";
import { queryKeys } from "@/lib/api/query-keys";
import { PageHeader } from "@/components/dashboard/page-header";
import { KpiCard } from "@/components/dashboard/kpi-card";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Select } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { Button } from "@/components/ui/button";
import { formatDateTime, formatMoney } from "@/lib/utils/format";

export default function PlatformDashboardPage() {
  const [days, setDays] = useState(30);

  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: queryKeys.platform.dashboard({ days }),
    queryFn: () => platformApi.getDashboardOverview({ days }),
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="Platform Overview"
        description="Real-time multi-tenant health, recurring revenue, subscriptions, and governance activity."
        actions={
          <div className="flex items-center gap-2">
            <Select
              value={String(days)}
              onChange={(e) => setDays(Number(e.target.value))}
              className="w-36"
              aria-label="Date range"
            >
              <option value="7">Last 7 days</option>
              <option value="30">Last 30 days</option>
              <option value="90">Last 90 days</option>
            </Select>
            <Link href="/platform/tenants">
              <Button size="sm">Manage Tenants</Button>
            </Link>
          </div>
        }
      />

      {isError ? (
        <Card>
          <CardContent className="flex flex-col items-center justify-center gap-3 py-12 text-center">
            <p className="text-sm text-muted-foreground">Failed to load platform metrics.</p>
            <Button size="sm" variant="outline" onClick={() => refetch()}>
              Retry
            </Button>
          </CardContent>
        </Card>
      ) : null}

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <KpiCard
          title="Total Tenants"
          value={data?.tenants?.total ?? 0}
          subtitle={`+${data?.tenants?.new_in_period ?? 0} in last ${days}d`}
          icon={Building2}
          loading={isLoading}
        />
        <KpiCard
          title="Active Tenants"
          value={data?.tenants?.active ?? 0}
          subtitle={`${data?.tenants?.trial ?? 0} in trial · ${data?.tenants?.suspended ?? 0} suspended`}
          icon={CheckCircle2}
          loading={isLoading}
        />
        <KpiCard
          title="Monthly Recurring Revenue"
          value={formatMoney(data?.revenue?.mrr ?? 0, data?.revenue?.currency ?? "USD")}
          subtitle={`${data?.revenue?.total_transactions ?? 0} paid transactions`}
          icon={DollarSign}
          loading={isLoading}
        />
        <KpiCard
          title="Active Subscriptions"
          value={data?.subscriptions?.active ?? 0}
          subtitle={`${data?.subscriptions?.total ?? 0} total · ${data?.subscriptions?.cancelled ?? 0} cancelled`}
          icon={TrendingUp}
          loading={isLoading}
        />
      </div>

      <div className="grid gap-6 lg:grid-cols-12">
        <Card className="lg:col-span-8">
          <CardHeader>
            <CardTitle>Tenant & Revenue Growth ({days}d)</CardTitle>
          </CardHeader>
          <CardContent>
            {isLoading ? (
              <Skeleton className="h-72 w-full" />
            ) : (
              <div className="h-72 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={data?.growth ?? []}>
                    <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
                    <XAxis dataKey="date" tick={{ fontSize: 11 }} stroke="var(--muted-foreground)" />
                    <YAxis tick={{ fontSize: 11 }} stroke="var(--muted-foreground)" />
                    <Tooltip />
                    <Area
                      type="monotone"
                      dataKey="tenants"
                      name="New Tenants"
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
          <CardHeader>
            <CardTitle>Plan Distribution</CardTitle>
          </CardHeader>
          <CardContent>
            {isLoading ? (
              <Skeleton className="h-72 w-full" />
            ) : (data?.subscriptions?.distribution ?? []).length === 0 ? (
              <div className="flex h-72 items-center justify-center text-sm text-muted-foreground">
                No active subscriptions yet.
              </div>
            ) : (
              <div className="h-72 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data?.subscriptions?.distribution ?? []} layout="vertical">
                    <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
                    <XAxis type="number" tick={{ fontSize: 11 }} />
                    <YAxis
                      type="category"
                      dataKey="package_name"
                      width={96}
                      tick={{ fontSize: 11 }}
                    />
                    <Tooltip />
                    <Bar dataKey="count" name="Subscriptions" fill="var(--primary)" radius={[0, 6, 6, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        <KpiCard
          title="Trial Tenants"
          value={data?.tenants?.trial ?? 0}
          icon={Clock}
          loading={isLoading}
        />
        <KpiCard
          title="Suspended Tenants"
          value={data?.tenants?.suspended ?? 0}
          icon={PauseCircle}
          loading={isLoading}
        />
        <KpiCard
          title="Period Revenue"
          value={formatMoney(data?.revenue?.period_revenue ?? 0, data?.revenue?.currency ?? "USD")}
          icon={Activity}
          loading={isLoading}
        />
      </div>

      <Card>
        <CardHeader className="flex flex-row items-center justify-between">
          <CardTitle>Recent Platform Activity</CardTitle>
          <Link href="/platform/audit-logs" className="text-xs font-medium text-primary hover:underline">
            View all audit logs
          </Link>
        </CardHeader>
        <CardContent>
          {isLoading ? (
            <div className="space-y-2">
              <Skeleton className="h-10 w-full" />
              <Skeleton className="h-10 w-full" />
              <Skeleton className="h-10 w-full" />
            </div>
          ) : (data?.recent_activity ?? []).length === 0 ? (
            <p className="py-8 text-center text-sm text-muted-foreground">
              No recent platform activity recorded yet.
            </p>
          ) : (
            <div className="divide-y divide-border">
              {(data?.recent_activity ?? []).map((evt) => (
                <div
                  key={evt.id}
                  className="flex flex-col justify-between gap-1 py-3 text-sm sm:flex-row sm:items-center"
                >
                  <div>
                    <span className="font-mono text-xs font-semibold text-primary">
                      {evt.action}
                    </span>
                    <span className="ml-2 text-muted-foreground">
                      {evt.actor_email || "system"}
                    </span>
                  </div>
                  <span className="text-xs text-muted-foreground">
                    {formatDateTime(evt.created_at)}
                  </span>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
