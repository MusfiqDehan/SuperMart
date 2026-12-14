"use client";

import { apiList, apiRequest } from "@/lib/api/client";
import { API } from "@/lib/api/endpoints";

export interface ProductRecord {
  id: string;
  name: string;
  slug?: string;
  sku: string;
  barcode?: string;
  description?: string;
  category?: string | null;
  category_name?: string;
  sub_category?: string | null;
  brand?: string | null;
  brand_name?: string;
  unit?: string | null;
  price?: string | number;
  cost?: string | number;
  selling_price?: string | number;
  cost_price?: string | number;
  discount_price?: string | number | null;
  stock_quantity?: number;
  min_qty_alert?: number;
  reorder_level?: number;
  is_active: boolean;
  is_published?: boolean;
  storefront_featured?: boolean;
  images?: Array<string | { id?: string; url: string; is_primary?: boolean }>;
  variants?: Array<Record<string, unknown>>;
  created_at?: string;
}

export const productsApi = {
  list: (params?: Record<string, string | number | boolean | undefined>) =>
    apiList<ProductRecord>(API.inventory.products, { query: params, realm: "tenant" }),
  get: (id: string) =>
    apiRequest<ProductRecord>(`${API.inventory.products}/${id}`, { realm: "tenant" }),
  create: (body: Record<string, unknown>) =>
    apiRequest<ProductRecord>(API.inventory.products, { method: "POST", body, realm: "tenant" }),
  update: (id: string, body: Record<string, unknown>) =>
    apiRequest<ProductRecord>(`${API.inventory.products}/${id}`, {
      method: "PATCH",
      body,
      realm: "tenant",
    }),
  delete: (id: string) =>
    apiRequest<void>(`${API.inventory.products}/${id}`, { method: "DELETE", realm: "tenant" }),
  uploadImage: (file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return apiRequest<{ id: string; url: string }>(API.inventory.productImageUpload, {
      method: "POST",
      body: fd,
      isFormData: true,
      realm: "tenant",
    });
  },

  listCategories: () => apiList<Record<string, unknown>>(API.inventory.categories, { realm: "tenant" }),
  createCategory: (body: Record<string, unknown>) =>
    apiRequest<Record<string, unknown>>(API.inventory.categories, { method: "POST", body, realm: "tenant" }),
  updateCategory: (id: string, body: Record<string, unknown>) =>
    apiRequest<Record<string, unknown>>(`${API.inventory.categories}/${id}`, { method: "PATCH", body, realm: "tenant" }),
  deleteCategory: (id: string) =>
    apiRequest<void>(`${API.inventory.categories}/${id}`, { method: "DELETE", realm: "tenant" }),

  listSubCategories: () => apiList<Record<string, unknown>>(API.inventory.subCategories, { realm: "tenant" }),
  createSubCategory: (body: Record<string, unknown>) =>
    apiRequest<Record<string, unknown>>(API.inventory.subCategories, { method: "POST", body, realm: "tenant" }),

  listBrands: () => apiList<Record<string, unknown>>(API.inventory.brands, { realm: "tenant" }),
  createBrand: (body: Record<string, unknown>) =>
    apiRequest<Record<string, unknown>>(API.inventory.brands, { method: "POST", body, realm: "tenant" }),
  updateBrand: (id: string, body: Record<string, unknown>) =>
    apiRequest<Record<string, unknown>>(`${API.inventory.brands}/${id}`, { method: "PATCH", body, realm: "tenant" }),
  deleteBrand: (id: string) =>
    apiRequest<void>(`${API.inventory.brands}/${id}`, { method: "DELETE", realm: "tenant" }),

  listUnits: () => apiList<Record<string, unknown>>(API.inventory.units, { realm: "tenant" }),
  createUnit: (body: Record<string, unknown>) =>
    apiRequest<Record<string, unknown>>(API.inventory.units, { method: "POST", body, realm: "tenant" }),
  deleteUnit: (id: string) =>
    apiRequest<void>(`${API.inventory.units}/${id}`, { method: "DELETE", realm: "tenant" }),

  listWarranties: () => apiList<Record<string, unknown>>(API.inventory.warranties, { realm: "tenant" }),
  createWarranty: (body: Record<string, unknown>) =>
    apiRequest<Record<string, unknown>>(API.inventory.warranties, { method: "POST", body, realm: "tenant" }),

  listVariantAttributes: () =>
    apiList<Record<string, unknown>>(API.inventory.variantAttributes, { realm: "tenant" }),
  createVariantAttribute: (body: Record<string, unknown>) =>
    apiRequest<Record<string, unknown>>(API.inventory.variantAttributes, {
      method: "POST",
      body,
      realm: "tenant",
    }),
  deleteVariantAttribute: (id: string) =>
    apiRequest<void>(`${API.inventory.variantAttributes}/${id}`, {
      method: "DELETE",
      realm: "tenant",
    }),
};
