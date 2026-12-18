"use client";

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { toast } from "sonner";
import { Download } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { analyticsApi } from "@/lib/api/modules/analytics.api";
import { queryKeys } from "@/lib/api/query-keys";
import { useUiStore } from "@/stores/ui.store";
import { PageHeader } from "@/components/dashboard/page-header";
import { TenantPermissionGate } from "@/components/dashboard/permission-gate";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Select } from "@/components/ui/select";
import {
  DateRangePicker,
  type DateRangeValue,
} from "@/components/ui/date-time-picker";
import { Skeleton } from "@/components/ui/skeleton";
import { formatMoney } from "@/lib/utils/format";

type ReportKind = "sales" | "products" | "inventory" | "customers" | "orders";

export default function TenantReportsPage() {
  const activeBranchId = useUiStore((s) => s.activeBranchId);
  const [kind, setKind] = useState<ReportKind>("sales");
  const [channel, setChannel] = useState("");
  const [dateRange, setDateRange] = useState<DateRangeValue>({ from: "", to: "" });

  const params = {
    branch_id: activeBranchId || undefined,
    channel: channel || undefined,
    start_date: dateRange.from || undefined,
    end_date: dateRange.to || undefined,
  };

  const { data, isLoading } = useQuery({
    queryKey: queryKeys.inventory.report(kind, params),
    queryFn: () => analyticsApi.getReport(kind, params),
  });

  const rows = Array.isArray(data?.items)
    ? (data.items as Array<Record<string, unknown>>)
    : Array.isArray(data?.series)
    ? (data.series as Array<Record<string, unknown>>)
    : [];

  return (
    <TenantPermissionGate feature="dashboard" level="view">
      <div className="space-y-6">
        <PageHeader
          title="Unified Reports"
          description="Cross-channel POS + Online Storefront reporting with CSV export."
          actions={
            <div className="flex flex-wrap items-center gap-2">
              <DateRangePicker
                value={dateRange}
                onChange={setDateRange}
                placeholder="Date range"
                className="w-52"
              />
              <Select
                value={channel}
                onChange={(e) => setChannel(e.target.value)}
                className="w-36"
              >
                <option value="">All Channels</option>
                <option value="online">Online Only</option>
                <option value="pos">POS Only</option>
              </Select>
              <Button
                size="sm"
                variant="outline"
                className="gap-1.5"
                onClick={() =>
                  analyticsApi
                    .downloadReportCsv(kind, params)
                    .catch(() => toast.error("Failed to download CSV."))
                }
              >
                <Download className="h-3.5 w-3.5" /> Export CSV
              </Button>
            </div>
          }
        />

        <div className="flex flex-wrap gap-2">
          {(["sales", "products", "inventory", "customers", "orders"] as const).map((k) => (
            <Button
              key={k}
              size="sm"
              variant={kind === k ? "default" : "outline"}
              onClick={() => setKind(k)}
              className="capitalize"
            >
              {k} Report
            </Button>
          ))}
        </div>

        {data?.summary && typeof data.summary === "object" ? (
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {Object.entries(data.summary as Record<string, unknown>).map(([k, v]) => (
              <div key={k} className="rounded-xl border border-border bg-card p-4">
                <p className="text-xs capitalize text-muted-foreground">{k.replace(/_/g, " ")}</p>
                <p className="mt-1 font-heading text-xl font-bold tabular-nums text-foreground">
                  {k.includes("revenue") || k.includes("total") || k.includes("value")
                    ? formatMoney(Number(v ?? 0))
                    : String(v ?? 0)}
                </p>
              </div>
            ))}
          </div>
        ) : null}

        <Card>
          <CardHeader>
            <CardTitle className="capitalize">{kind} Breakdown</CardTitle>
          </CardHeader>
          <CardContent>
            {isLoading ? (
              <Skeleton className="h-72 w-full" />
            ) : rows.length === 0 ? (
              <p className="py-12 text-center text-sm text-muted-foreground">
                No rows available for this report filter yet.
              </p>
            ) : (
              <div className="space-y-6">
                {kind === "sales" ? (
                  <div className="h-64 w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={rows}>
                        <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
                        <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                        <YAxis tick={{ fontSize: 11 }} />
                        <Tooltip />
                        <Bar dataKey="total" name="Sales" fill="var(--primary)" radius={[4, 4, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                ) : null}

                <div className="overflow-x-auto rounded-lg border border-border">
                  <table className="w-full text-left text-xs">
                    <thead className="border-b border-border bg-surface-subtle font-semibold uppercase text-muted-foreground">
                      <tr>
                        {Object.keys(rows[0]!).slice(0, 6).map((col) => (
                          <th key={col} className="px-3 py-2.5">
                            {col.replace(/_/g, " ")}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-border">
                      {rows.slice(0, 50).map((row, idx) => (
                        <tr key={idx}>
                          {Object.keys(rows[0]!).slice(0, 6).map((col) => (
                            <td key={col} className="px-3 py-2 text-foreground">
                              {String(row[col] ?? "—")}
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </TenantPermissionGate>
  );
}
