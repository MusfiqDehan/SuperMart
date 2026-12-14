"use client";

import { apiList, apiRequest } from "@/lib/api/client";
import { API } from "@/lib/api/endpoints";

export const inventoryApi = {
  listWarehouses: () => apiList<Record<string, unknown>>(API.inventory.warehouses, { realm: "tenant" }),
  createWarehouse: (body: Record<string, unknown>) =>
    apiRequest<Record<string, unknown>>(API.inventory.warehouses, { method: "POST", body, realm: "tenant" }),
  updateWarehouse: (id: string, body: Record<string, unknown>) =>
    apiRequest<Record<string, unknown>>(`${API.inventory.warehouses}/${id}`, { method: "PATCH", body, realm: "tenant" }),
  deleteWarehouse: (id: string) =>
    apiRequest<void>(`${API.inventory.warehouses}/${id}`, { method: "DELETE", realm: "tenant" }),

  listStockLevels: (params?: Record<string, string | number | undefined>) =>
    apiList<Record<string, unknown>>(API.inventory.stockLevels, { query: params, realm: "tenant" }),
  listStockAdjustments: (params?: Record<string, string | number | undefined>) =>
    apiList<Record<string, unknown>>(API.inventory.stockAdjustments, { query: params, realm: "tenant" }),
  createStockAdjustment: (body: Record<string, unknown>) =>
    apiRequest<Record<string, unknown>>(API.inventory.stockAdjustments, { method: "POST", body, realm: "tenant" }),

  listStockTransfers: (params?: Record<string, string | number | undefined>) =>
    apiList<Record<string, unknown>>(API.inventory.stockTransfers, { query: params, realm: "tenant" }),
  createStockTransfer: (body: Record<string, unknown>) =>
    apiRequest<Record<string, unknown>>(API.inventory.stockTransfers, { method: "POST", body, realm: "tenant" }),
  dispatchStockTransfer: (id: string) =>
    apiRequest<Record<string, unknown>>(`${API.inventory.stockTransfers}/${id}/dispatch`, {
      method: "POST",
      body: {},
      realm: "tenant",
    }),
  receiveStockTransfer: (id: string) =>
    apiRequest<Record<string, unknown>>(`${API.inventory.stockTransfers}/${id}/receive`, {
      method: "POST",
      body: {},
      realm: "tenant",
    }),

  listStockRequests: (params?: Record<string, string | number | undefined>) =>
    apiList<Record<string, unknown>>(API.inventory.stockRequests, { query: params, realm: "tenant" }),
  listStockMovements: (params?: Record<string, string | number | undefined>) =>
    apiList<Record<string, unknown>>(API.inventory.stockMovements, { query: params, realm: "tenant" }),
  listLowStock: () => apiList<Record<string, unknown>>(API.inventory.lowStockProducts, { realm: "tenant" }),
  listExpired: () => apiList<Record<string, unknown>>(API.inventory.expiredProducts, { realm: "tenant" }),

  listSuppliers: () => apiList<Record<string, unknown>>(API.inventory.suppliers, { realm: "tenant" }),
  createSupplier: (body: Record<string, unknown>) =>
    apiRequest<Record<string, unknown>>(API.inventory.suppliers, { method: "POST", body, realm: "tenant" }),
  listPurchaseOrders: (params?: Record<string, string | number | undefined>) =>
    apiList<Record<string, unknown>>(API.inventory.purchaseOrders, { query: params, realm: "tenant" }),
  createPurchaseOrder: (body: Record<string, unknown>) =>
    apiRequest<Record<string, unknown>>(API.inventory.purchaseOrders, { method: "POST", body, realm: "tenant" }),
  listGoodsReceipts: () => apiList<Record<string, unknown>>(API.inventory.goodsReceipts, { realm: "tenant" }),

  listLabelPresets: () => apiList<Record<string, unknown>>(API.inventory.labelPresets, { realm: "tenant" }),
  generateBarcode: (body: Record<string, unknown>) =>
    apiRequest<Record<string, unknown>>(API.inventory.barcodeGenerate, { method: "POST", body, realm: "tenant" }),
  renderLabelPreview: (body: Record<string, unknown>) =>
    apiRequest<Record<string, unknown>>(API.inventory.labelPreview, { method: "POST", body, realm: "tenant" }),
  publicScan: (code: string) =>
    apiRequest<Record<string, unknown>>(`${API.inventory.publicScan}/${encodeURIComponent(code)}`, {
      realm: "public",
    }),

  listPromotions: () => apiList<Record<string, unknown>>(API.inventory.promotions, { realm: "tenant" }),
  createPromotion: (body: Record<string, unknown>) =>
    apiRequest<Record<string, unknown>>(API.inventory.promotions, { method: "POST", body, realm: "tenant" }),
  updatePromotion: (id: string, body: Record<string, unknown>) =>
    apiRequest<Record<string, unknown>>(`${API.inventory.promotions}/${id}`, { method: "PATCH", body, realm: "tenant" }),
  deletePromotion: (id: string) =>
    apiRequest<void>(`${API.inventory.promotions}/${id}`, { method: "DELETE", realm: "tenant" }),

  listCoupons: () => apiList<Record<string, unknown>>(API.inventory.coupons, { realm: "tenant" }),
  createCoupon: (body: Record<string, unknown>) =>
    apiRequest<Record<string, unknown>>(API.inventory.coupons, { method: "POST", body, realm: "tenant" }),
  updateCoupon: (id: string, body: Record<string, unknown>) =>
    apiRequest<Record<string, unknown>>(`${API.inventory.coupons}/${id}`, { method: "PATCH", body, realm: "tenant" }),
  deleteCoupon: (id: string) =>
    apiRequest<void>(`${API.inventory.coupons}/${id}`, { method: "DELETE", realm: "tenant" }),

  listGiftVouchers: () => apiList<Record<string, unknown>>(API.inventory.giftVouchers, { realm: "tenant" }),
  createGiftVoucher: (body: Record<string, unknown>) =>
    apiRequest<Record<string, unknown>>(API.inventory.giftVouchers, { method: "POST", body, realm: "tenant" }),
};
