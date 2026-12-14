"use client";

import { apiList, apiRequest } from "@/lib/api/client";
import { API } from "@/lib/api/endpoints";

export const customersApi = {
  listPosCustomers: (params?: Record<string, string | number | undefined>) =>
    apiList<Record<string, unknown>>(API.inventory.customers, { query: params, realm: "tenant" }),
  createPosCustomer: (body: Record<string, unknown>) =>
    apiRequest<Record<string, unknown>>(API.inventory.customers, { method: "POST", body, realm: "tenant" }),
  updatePosCustomer: (id: string, body: Record<string, unknown>) =>
    apiRequest<Record<string, unknown>>(`${API.inventory.customers}/${id}`, { method: "PATCH", body, realm: "tenant" }),

  listStorefrontCustomers: (params?: Record<string, string | number | undefined>) =>
    apiList<Record<string, unknown>>(API.ecommerce.adminCustomers, { query: params, realm: "tenant" }),
  getStorefrontCustomer: (id: string) =>
    apiRequest<Record<string, unknown>>(`${API.ecommerce.adminCustomers}/${id}`, { realm: "tenant" }),

  listReviews: (params?: Record<string, string | number | undefined>) =>
    apiList<Record<string, unknown>>(API.ecommerce.adminReviews, { query: params, realm: "tenant" }),
  moderateReview: (id: string, body: { is_approved: boolean }) =>
    apiRequest<Record<string, unknown>>(`${API.ecommerce.adminReviews}/${id}`, {
      method: "PATCH",
      body,
      realm: "tenant",
    }),
};
