import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { SystemHealthView } from "../system-health-view";

describe("SystemHealthView", () => {
  it("renders healthy Prometheus telemetry and tenant table", () => {
    render(
      <SystemHealthView
        isLoading={false}
        isError={false}
        onRefresh={vi.fn()}
        data={{
          degraded: false,
          grafana_url: "https://grafana.musfiqdehan.com",
          metrics: {
            uptime_percent: 99.95,
            requests_per_second: 12.4,
            error_rate_percent: 0.12,
            p95_latency_ms: 210,
            pos_checkout_p95_ms: 340,
            celery_queue_depth: 3,
            celery_workers_online: 2,
            db_connections_percent: 32.5,
            redis_memory_percent: 41.0,
            payment_success_ratio_24h_percent: 98.5,
            slo_error_budget_remaining_percent: 92.4,
          },
          top_tenants_by_errors: [
            { tenant: "demo", error_rate_percent: 0.5, requests_per_second: 4.2 },
          ],
        }}
      />
    );

    expect(screen.getByText("System Health")).toBeInTheDocument();
    expect(screen.getByText("99.95%")).toBeInTheDocument();
    expect(screen.getByText("210 ms")).toBeInTheDocument();
    expect(screen.getByText("demo")).toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("renders degraded banner when Prometheus is unreachable", () => {
    render(
      <SystemHealthView
        isLoading={false}
        isError={false}
        onRefresh={vi.fn()}
        data={{
          degraded: true,
          degraded_reason: "connection refused",
          grafana_url: "https://grafana.musfiqdehan.com",
        }}
      />
    );

    expect(screen.getByRole("alert")).toHaveTextContent(
      "Telemetry degraded — Prometheus unreachable"
    );
    expect(screen.getByRole("alert")).toHaveTextContent("connection refused");
  });

  it("renders loading state cleanly", () => {
    render(
      <SystemHealthView
        isLoading={true}
        isError={false}
        onRefresh={vi.fn()}
      />
    );
    expect(screen.getByText("Loading tenant breakdown…")).toBeInTheDocument();
  });
});
