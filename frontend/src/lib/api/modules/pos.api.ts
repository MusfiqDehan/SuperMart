"use client";

import { apiList, apiRequest } from "@/lib/api/client";
import { API } from "@/lib/api/endpoints";

export const posApi = {
  listProducts: (params?: Record<string, string | number | undefined>) =>
    apiList<Record<string, unknown>>(API.pos.products, { query: params, realm: "tenant" }),
  scanBarcode: (barcode: string) =>
    apiRequest<Record<string, unknown>>(API.pos.scan, {
      query: { barcode },
      realm: "tenant",
    }),
  listPaymentMethods: () =>
    apiList<Record<string, unknown>>(API.pos.paymentMethods, { realm: "tenant" }),
  getConfig: () => apiRequest<Record<string, unknown>>(API.pos.config, { realm: "tenant" }),
  validateCart: (body: Record<string, unknown>) =>
    apiRequest<Record<string, unknown>>(API.pos.cartValidate, { method: "POST", body, realm: "tenant" }),
  checkout: (body: Record<string, unknown>) =>
    apiRequest<Record<string, unknown>>(API.pos.checkout, { method: "POST", body, realm: "tenant" }),
  getCashRegister: () =>
    apiRequest<Record<string, unknown>>(API.pos.cashRegister, { realm: "tenant" }),
  openCashRegister: (body: { opening_balance: number; notes?: string }) =>
    apiRequest<Record<string, unknown>>(API.pos.cashRegisterOpen, { method: "POST", body, realm: "tenant" }),
  closeCashRegister: (id: string, body: { closing_balance: number; notes?: string }) =>
    apiRequest<Record<string, unknown>>(`${API.pos.cashRegister}/${id}/close`, {
      method: "POST",
      body,
      realm: "tenant",
    }),
  getTodaySummary: () =>
    apiRequest<Record<string, unknown>>(API.pos.todaySummary, { realm: "tenant" }),
  getReceiptConfig: () =>
    apiRequest<Record<string, unknown>>(API.pos.receiptConfig, { realm: "tenant" }),
  updateReceiptConfig: (body: Record<string, unknown>) =>
    apiRequest<Record<string, unknown>>(API.pos.receiptConfig, { method: "PUT", body, realm: "tenant" }),
};
