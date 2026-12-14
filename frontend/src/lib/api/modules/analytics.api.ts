"use client";

import { apiDownloadBlob, apiRequest } from "@/lib/api/client";
import { API } from "@/lib/api/endpoints";

export const analyticsApi = {
  getDashboardSummary: (params?: { branch_id?: string; days?: number }) =>
    apiRequest<Record<string, unknown>>(API.inventory.dashboardSummary, {
      query: params,
      realm: "tenant",
    }),
  getDashboardSales: (params?: { branch_id?: string; days?: number }) =>
    apiRequest<Record<string, unknown>>(API.inventory.dashboardSales, {
      query: params,
      realm: "tenant",
    }),
  getDashboardLowStock: () =>
    apiRequest<Record<string, unknown>>(API.inventory.dashboardLowStock, { realm: "tenant" }),
  getDashboardPending: () =>
    apiRequest<Record<string, unknown>>(API.inventory.dashboardPending, { realm: "tenant" }),

  getReport: (
    kind: "sales" | "products" | "inventory" | "customers" | "orders",
    params?: { from_date?: string; to_date?: string; branch_id?: string; channel?: string }
  ) => {
    const endpointMap = {
      sales: API.inventory.reportSales,
      products: API.inventory.reportProducts,
      inventory: API.inventory.reportInventory,
      customers: API.inventory.reportCustomers,
      orders: API.inventory.reportOrders,
    } as const;
    return apiRequest<Record<string, unknown>>(endpointMap[kind], {
      query: params,
      realm: "tenant",
    });
  },
  downloadReportCsv: (
    kind: "sales" | "products" | "inventory" | "customers" | "orders",
    params?: { from_date?: string; to_date?: string; branch_id?: string; channel?: string }
  ) => {
    const endpointMap = {
      sales: API.inventory.reportSales,
      products: API.inventory.reportProducts,
      inventory: API.inventory.reportInventory,
      customers: API.inventory.reportCustomers,
      orders: API.inventory.reportOrders,
    } as const;
    return apiDownloadBlob(
      endpointMap[kind],
      { ...params, format: "csv" },
      `supermart-${kind}-report.csv`
    );
  },
};
