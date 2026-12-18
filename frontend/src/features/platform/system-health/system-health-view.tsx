"use client";

import {
  Activity,
  AlertTriangle,
  Cpu,
  Database,
  ExternalLink,
  Gauge,
  HeartPulse,
  Layers,
  RefreshCw,
  ShieldCheck,
  Zap,
} from "lucide-react";
import type { PlatformSystemHealthSnapshot } from "@/lib/api/modules/platform.api";
import { PageHeader } from "@/components/dashboard/page-header";
import { sanitizeExternalUrl } from "@/lib/security/sanitize-url";
import { KpiCard } from "@/components/dashboard/kpi-card";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

interface SystemHealthViewProps {
  data?: PlatformSystemHealthSnapshot;
  isLoading: boolean;
  isError: boolean;
  isFetching?: boolean;
  onRefresh: () => void;
}

function fmtPercent(val: number | null | undefined, digits = 2): string {
  if (val === null || val === undefined) return "—";
  return `${val.toFixed(digits)}%`;
}

function fmtMs(val: number | null | undefined): string {
  if (val === null || val === undefined) return "—";
  return `${Math.round(val)} ms`;
}

function fmtNumber(val: number | null | undefined, digits = 2): string {
  if (val === null || val === undefined) return "—";
  return Number.isInteger(val) ? String(val) : val.toFixed(digits);
}

export function SystemHealthView({
  data,
  isLoading,
  isError,
  isFetching,
  onRefresh,
}: SystemHealthViewProps) {
  const m = data?.metrics;
  const topTenants = data?.top_tenants_by_errors ?? [];
  const grafanaUrl =
    sanitizeExternalUrl(data?.grafana_url) || "https://grafana.musfiqdehan.com";

  return (
    <div className="space-y-6">
      <PageHeader
        title="System Health"
        description="Live platform availability, latency, worker queues, datastores, and SLO error budget from Prometheus."
        actions={
          <div className="flex items-center gap-2">
            <Button
              size="sm"
              variant="outline"
              onClick={onRefresh}
              disabled={isFetching}
            >
              <RefreshCw
                className={`mr-1.5 h-3.5 w-3.5 ${isFetching ? "animate-spin" : ""}`}
              />
              Refresh
            </Button>
            <a href={grafanaUrl} target="_blank" rel="noopener noreferrer">
              <Button size="sm">
                Open in Grafana
                <ExternalLink className="ml-1.5 h-3.5 w-3.5" />
              </Button>
            </a>
          </div>
        }
      />

      {isError ? (
        <Card>
          <CardContent className="flex flex-col items-center justify-center gap-3 py-10 text-center">
            <p className="text-sm text-muted-foreground">
              Failed to fetch system health telemetry.
            </p>
            <Button size="sm" variant="outline" onClick={onRefresh}>
              Retry
            </Button>
          </CardContent>
        </Card>
      ) : null}

      {data?.degraded ? (
        <div
          role="alert"
          className="flex items-start gap-3 rounded-lg border border-amber-500/40 bg-amber-500/10 p-4 text-sm text-amber-900 dark:text-amber-200"
        >
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
          <div>
            <p className="font-medium">Telemetry degraded — Prometheus unreachable</p>
            {data.degraded_reason ? (
              <p className="mt-0.5 text-xs opacity-80">{data.degraded_reason}</p>
            ) : null}
          </div>
        </div>
      ) : null}

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <KpiCard
          title="Synthetic Uptime"
          value={fmtPercent(m?.uptime_percent, 2)}
          subtitle="Blackbox HTTP probes"
          icon={HeartPulse}
          loading={isLoading}
        />
        <KpiCard
          title="Request Throughput"
          value={m?.requests_per_second !== undefined && m?.requests_per_second !== null ? `${fmtNumber(m.requests_per_second)} req/s` : "—"}
          subtitle={`5xx error rate: ${fmtPercent(m?.error_rate_percent, 2)}`}
          icon={Activity}
          loading={isLoading}
        />
        <KpiCard
          title="API p95 Latency"
          value={fmtMs(m?.p95_latency_ms)}
          subtitle={`POS checkout p95: ${fmtMs(m?.pos_checkout_p95_ms)}`}
          icon={Gauge}
          loading={isLoading}
        />
        <KpiCard
          title="30d Error Budget Left"
          value={fmtPercent(m?.slo_error_budget_remaining_percent, 1)}
          subtitle="99.5% API availability SLO"
          icon={ShieldCheck}
          loading={isLoading}
        />
        <KpiCard
          title="Celery Queue Depth"
          value={fmtNumber(m?.celery_queue_depth, 0)}
          subtitle={`Workers online: ${fmtNumber(m?.celery_workers_online, 0)}`}
          icon={Layers}
          loading={isLoading}
        />
        <KpiCard
          title="Postgres Connections"
          value={fmtPercent(m?.db_connections_percent, 1)}
          subtitle="Of max_connections"
          icon={Database}
          loading={isLoading}
        />
        <KpiCard
          title="Redis Memory Used"
          value={fmtPercent(m?.redis_memory_percent, 1)}
          subtitle="Of configured maxmemory"
          icon={Cpu}
          loading={isLoading}
        />
        <KpiCard
          title="Payment Success (24h)"
          value={fmtPercent(m?.payment_success_ratio_24h_percent, 1)}
          subtitle="Across all gateways"
          icon={Zap}
          loading={isLoading}
        />
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">Top Tenants by 5xx Error Rate (15m)</CardTitle>
        </CardHeader>
        <CardContent>
          {isLoading ? (
            <p className="py-6 text-sm text-muted-foreground">Loading tenant breakdown…</p>
          ) : topTenants.length === 0 ? (
            <p className="py-6 text-sm text-muted-foreground">
              No per-tenant error data reported in the last 15 minutes.
            </p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead>
                  <tr className="border-b text-xs uppercase text-muted-foreground">
                    <th className="py-2 pr-4 font-medium">Tenant Schema</th>
                    <th className="py-2 pr-4 font-medium">5xx Error Rate</th>
                    <th className="py-2 font-medium">Throughput</th>
                  </tr>
                </thead>
                <tbody className="divide-y">
                  {topTenants.map((row) => (
                    <tr key={row.tenant}>
                      <td className="py-2.5 pr-4 font-mono text-xs">{row.tenant}</td>
                      <td className="py-2.5 pr-4">
                        <span
                          className={
                            row.error_rate_percent >= 2
                              ? "font-medium text-destructive"
                              : "text-foreground"
                          }
                        >
                          {row.error_rate_percent.toFixed(2)}%
                        </span>
                      </td>
                      <td className="py-2.5 text-muted-foreground">
                        {row.requests_per_second.toFixed(2)} req/s
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
