"use client";

import { apiDownloadBlob, apiList, apiRequest } from "@/lib/api/client";
import { API } from "@/lib/api/endpoints";

export const ordersApi = {
  listOnlineOrders: (params?: Record<string, string | number | undefined>) =>
    apiList<Record<string, unknown>>(API.ecommerce.adminOrders, { query: params, realm: "tenant" }),
  getOnlineOrder: (id: string) =>
    apiRequest<Record<string, unknown>>(`${API.ecommerce.adminOrders}/${id}`, { realm: "tenant" }),
  updateOnlineOrderStatus: (id: string, body: { status: string; notes?: string }) =>
    apiRequest<Record<string, unknown>>(`${API.ecommerce.adminOrders}/${id}/status`, {
      method: "PATCH",
      body,
      realm: "tenant",
    }),
  downloadOnlineInvoice: (id: string, orderNumber?: string) =>
    apiDownloadBlob(
      `${API.ecommerce.adminOrders}/${id}/invoice`,
      undefined,
      `invoice-${orderNumber || id}.pdf`
    ),
  verifyManualPayment: (id: string, body: { action: "approve" | "reject"; note?: string }) =>
    apiRequest<Record<string, unknown>>(`${API.ecommerce.adminOrders}/${id}/verify-payment`, {
      method: "POST",
      body,
      realm: "tenant",
    }),

  listPosOrders: (params?: Record<string, string | number | undefined>) =>
    apiList<Record<string, unknown>>(API.pos.orders, { query: params, realm: "tenant" }),
  getPosOrder: (id: string) =>
    apiRequest<Record<string, unknown>>(`${API.pos.orders}/${id}`, { realm: "tenant" }),
  refundPosOrder: (id: string, body: Record<string, unknown>) =>
    apiRequest<Record<string, unknown>>(`${API.pos.orders}/${id}/refund`, {
      method: "POST",
      body,
      realm: "tenant",
    }),
};
