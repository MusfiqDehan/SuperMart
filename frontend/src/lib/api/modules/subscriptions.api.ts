"use client";

import { apiDownloadBlob, apiList, apiRequest } from "@/lib/api/client";
import { API } from "@/lib/api/endpoints";

export const subscriptionsApi = {
  listPublicPackages: () =>
    apiList<Record<string, unknown>>(API.billing.publicPackages, { realm: "public" }),
  getSummary: () =>
    apiRequest<Record<string, unknown>>(API.billing.subscriptionSummary, { realm: "tenant" }),
  initiateChange: (body: {
    package_slug: string;
    billing_cycle?: "monthly" | "yearly";
    software_product_slug?: string;
    coupon_code?: string;
    gateway_slug?: string;
    bkash_sender_number?: string;
    bkash_trx_id?: string;
  }) =>
    apiRequest<Record<string, unknown>>(API.billing.initiateChange, {
      method: "POST",
      body,
      realm: "tenant",
    }),
  listInvoices: () =>
    apiList<Record<string, unknown>>(API.billing.subscriptionInvoices, { realm: "tenant" }),
  downloadInvoicePdf: (id: string, invoiceNumber?: string) =>
    apiDownloadBlob(
      `${API.billing.subscriptionInvoices}/${id}/pdf`,
      undefined,
      `subscription-invoice-${invoiceNumber || id}.pdf`
    ),
  listTenantPaymentGateways: () =>
    apiList<Record<string, unknown>>(API.billing.tenantGateways, { realm: "tenant" }),
  upsertTenantPaymentGateway: (body: Record<string, unknown>) =>
    apiRequest<Record<string, unknown>>(API.billing.tenantGateways, {
      method: "POST",
      body,
      realm: "tenant",
    }),
  updateTenantPaymentGateway: (id: string, body: Record<string, unknown>) =>
    apiRequest<Record<string, unknown>>(`${API.billing.tenantGateways}/${id}`, {
      method: "PATCH",
      body,
      realm: "tenant",
    }),
};
