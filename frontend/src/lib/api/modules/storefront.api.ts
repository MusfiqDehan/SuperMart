"use client";

import { apiDownloadBlob, apiList, apiRequest } from "@/lib/api/client";
import { API } from "@/lib/api/endpoints";

export const storefrontApi = {
  // Public storefront
  getConfig: () => apiRequest<Record<string, unknown>>(API.ecommerce.config, { realm: "storefront" }),
  listThemes: () => apiList<Record<string, unknown>>(API.ecommerce.themes, { realm: "public" }),
  getHome: () => apiRequest<Record<string, unknown>>(API.ecommerce.home, { realm: "storefront" }),
  listCatalog: (params?: Record<string, string | number | boolean | undefined>) =>
    apiList<Record<string, unknown>>(API.ecommerce.catalog, { query: params, realm: "storefront" }),
  getProduct: (idOrSlug: string) => {
    const isUuid =
      /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(idOrSlug);
    return apiRequest<Record<string, unknown>>(API.ecommerce.product, {
      query: isUuid ? { id: idOrSlug } : { slug: idOrSlug },
      realm: "storefront",
    });
  },
  listCategories: () =>
    apiList<Record<string, unknown>>(API.ecommerce.categories, { realm: "storefront" }),
  getPage: (slug: string) =>
    apiRequest<Record<string, unknown>>(`${API.ecommerce.pages}/${encodeURIComponent(slug)}`, {
      realm: "storefront",
    }),
  listShippingMethods: () =>
    apiList<Record<string, unknown>>(API.ecommerce.shippingMethods, { realm: "storefront" }),

  // Cart & Checkout
  getCart: () => apiRequest<Record<string, unknown>>(API.ecommerce.cart, { realm: "storefront" }),
  addToCart: (body: { product_id: string; variant_id?: string | null; quantity: number }) =>
    apiRequest<Record<string, unknown>>(API.ecommerce.cart, {
      method: "POST",
      body,
      realm: "storefront",
    }),
  updateCartItem: (itemId: string, quantity: number) =>
    apiRequest<Record<string, unknown>>(`${API.ecommerce.cart}/items/${itemId}`, {
      method: "PATCH",
      body: { quantity },
      realm: "storefront",
    }),
  removeCartItem: (itemId: string) =>
    apiRequest<Record<string, unknown>>(`${API.ecommerce.cart}/items/${itemId}`, {
      method: "DELETE",
      realm: "storefront",
    }),
  clearCart: () =>
    apiRequest<Record<string, unknown>>(API.ecommerce.cart, {
      method: "DELETE",
      realm: "storefront",
    }),
  applyCartCoupon: (code: string) =>
    apiRequest<Record<string, unknown>>(API.ecommerce.cartCoupon, {
      method: "POST",
      body: { code },
      realm: "storefront",
    }),
  removeCartCoupon: () =>
    apiRequest<Record<string, unknown>>(API.ecommerce.cartCoupon, {
      method: "DELETE",
      realm: "storefront",
    }),
  syncOfflineCart: (items: Array<{ product_id: string; variant_id?: string | null; quantity: number }>) =>
    apiRequest<Record<string, unknown>>(API.ecommerce.cartSync, {
      method: "PUT",
      body: { items },
      realm: "storefront",
    }),
  checkout: (body: Record<string, unknown>) =>
    apiRequest<Record<string, unknown>>(API.ecommerce.checkout, {
      method: "POST",
      body,
      realm: "storefront",
    }),
  trackOrder: (orderNumber: string, phoneOrEmail?: string) =>
    apiRequest<Record<string, unknown>>(`${API.ecommerce.order}/${encodeURIComponent(orderNumber)}`, {
      query: phoneOrEmail ? { contact: phoneOrEmail } : undefined,
      realm: "storefront",
    }),

  // Customer Account
  registerCustomer: (body: Record<string, unknown>) =>
    apiRequest<Record<string, unknown>>(API.ecommerce.register, {
      method: "POST",
      body,
      realm: "storefront",
    }),
  loginCustomer: (body: { email: string; password: string }) =>
    apiRequest<Record<string, unknown>>(API.ecommerce.login, {
      method: "POST",
      body,
      realm: "storefront",
    }),
  logoutCustomer: () =>
    apiRequest<void>(API.ecommerce.logout, { method: "POST", body: {}, realm: "storefront" }),
  getCustomerMe: () =>
    apiRequest<Record<string, unknown>>(API.ecommerce.me, { realm: "storefront" }),
  updateCustomerMe: (body: Record<string, unknown>) =>
    apiRequest<Record<string, unknown>>(API.ecommerce.me, {
      method: "PATCH",
      body,
      realm: "storefront",
    }),
  changeCustomerPassword: (body: { current_password: string; new_password: string }) =>
    apiRequest<Record<string, unknown>>(API.ecommerce.passwordChange, {
      method: "POST",
      body,
      realm: "storefront",
    }),
  requestCustomerPasswordReset: (email: string) =>
    apiRequest<Record<string, unknown>>(API.ecommerce.passwordResetRequest, {
      method: "POST",
      body: { email },
      realm: "storefront",
    }),
  listAddresses: () =>
    apiList<Record<string, unknown>>(API.ecommerce.addresses, { realm: "storefront" }),
  createAddress: (body: Record<string, unknown>) =>
    apiRequest<Record<string, unknown>>(API.ecommerce.addresses, {
      method: "POST",
      body,
      realm: "storefront",
    }),
  updateAddress: (id: string, body: Record<string, unknown>) =>
    apiRequest<Record<string, unknown>>(`${API.ecommerce.addresses}/${id}`, {
      method: "PATCH",
      body,
      realm: "storefront",
    }),
  deleteAddress: (id: string) =>
    apiRequest<void>(`${API.ecommerce.addresses}/${id}`, { method: "DELETE", realm: "storefront" }),
  listCustomerOrders: () =>
    apiList<Record<string, unknown>>(API.ecommerce.orders, { realm: "storefront" }),
  downloadCustomerOrderInvoice: (orderNumber: string) =>
    apiDownloadBlob(
      `${API.ecommerce.order}/${encodeURIComponent(orderNumber)}/invoice`,
      undefined,
      `order-${orderNumber}.pdf`
    ),
  listWishlist: () =>
    apiList<Record<string, unknown>>(API.ecommerce.wishlist, { realm: "storefront" }),
  addToWishlist: (productId: string) =>
    apiRequest<Record<string, unknown>>(API.ecommerce.wishlist, {
      method: "POST",
      body: { product_id: productId },
      realm: "storefront",
    }),
  removeFromWishlist: (productId: string) =>
    apiRequest<void>(`${API.ecommerce.wishlist}/${productId}`, {
      method: "DELETE",
      realm: "storefront",
    }),
  createReview: (body: { product_id: string; rating: number; comment: string }) =>
    apiRequest<Record<string, unknown>>(API.ecommerce.reviews, {
      method: "POST",
      body,
      realm: "storefront",
    }),

  // Tenant Admin Storefront Builder
  getAdminStorefront: () =>
    apiRequest<Record<string, unknown>>(API.ecommerce.adminStorefront, { realm: "tenant" }),
  updateAdminStorefront: (body: Record<string, unknown>) =>
    apiRequest<Record<string, unknown>>(API.ecommerce.adminStorefront, {
      method: "PATCH",
      body,
      realm: "tenant",
    }),
  publishStorefront: () =>
    apiRequest<Record<string, unknown>>(API.ecommerce.adminStorefrontPublish, {
      method: "POST",
      body: {},
      realm: "tenant",
    }),
  resetStorefrontDraft: () =>
    apiRequest<Record<string, unknown>>(API.ecommerce.adminStorefrontResetDraft, {
      method: "POST",
      body: {},
      realm: "tenant",
    }),
  uploadStorefrontMedia: (file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return apiRequest<{ id: string; url: string }>(API.ecommerce.adminStorefrontMedia, {
      method: "POST",
      body: fd,
      isFormData: true,
      realm: "tenant",
    });
  },
  uploadStorefrontLogo: (file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return apiRequest<{ storefront_logo: { id: string; url: string } | null }>(
      API.ecommerce.adminStorefrontLogo,
      {
        method: "PUT",
        body: fd,
        isFormData: true,
        realm: "tenant",
      }
    );
  },
  deleteStorefrontLogo: () =>
    apiRequest<{ storefront_logo: null }>(API.ecommerce.adminStorefrontLogo, {
      method: "DELETE",
      realm: "tenant",
    }),
  uploadStorefrontFavicon: (file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return apiRequest<{ favicon: { id: string; url: string } | null }>(
      API.ecommerce.adminStorefrontFavicon,
      {
        method: "PUT",
        body: fd,
        isFormData: true,
        realm: "tenant",
      }
    );
  },
  deleteStorefrontFavicon: () =>
    apiRequest<{ favicon: null }>(API.ecommerce.adminStorefrontFavicon, {
      method: "DELETE",
      realm: "tenant",
    }),
  uploadStorefrontSocialCover: (file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return apiRequest<{ social_cover: { id: string; url: string } | null }>(
      API.ecommerce.adminStorefrontSocialCover,
      {
        method: "PUT",
        body: fd,
        isFormData: true,
        realm: "tenant",
      }
    );
  },
  deleteStorefrontSocialCover: () =>
    apiRequest<{ social_cover: null }>(API.ecommerce.adminStorefrontSocialCover, {
      method: "DELETE",
      realm: "tenant",
    }),

  listAdminPages: () => apiList<Record<string, unknown>>(API.ecommerce.adminPages, { realm: "tenant" }),
  createAdminPage: (body: Record<string, unknown>) =>
    apiRequest<Record<string, unknown>>(API.ecommerce.adminPages, { method: "POST", body, realm: "tenant" }),
  updateAdminPage: (id: string, body: Record<string, unknown>) =>
    apiRequest<Record<string, unknown>>(`${API.ecommerce.adminPages}/${id}`, { method: "PATCH", body, realm: "tenant" }),
  deleteAdminPage: (id: string) =>
    apiRequest<void>(`${API.ecommerce.adminPages}/${id}`, { method: "DELETE", realm: "tenant" }),

  listAdminNavigation: () =>
    apiList<Record<string, unknown>>(API.ecommerce.adminNavigation, { realm: "tenant" }),
  upsertAdminNavigation: (body: Record<string, unknown>) =>
    apiRequest<Record<string, unknown>>(API.ecommerce.adminNavigation, { method: "POST", body, realm: "tenant" }),
  updateAdminNavigation: (id: string, body: Record<string, unknown>) =>
    apiRequest<Record<string, unknown>>(`${API.ecommerce.adminNavigation}/${id}`, { method: "PATCH", body, realm: "tenant" }),

  listAdminShippingMethods: () =>
    apiList<Record<string, unknown>>(API.ecommerce.adminShippingMethods, { realm: "tenant" }),
  createAdminShippingMethod: (body: Record<string, unknown>) =>
    apiRequest<Record<string, unknown>>(API.ecommerce.adminShippingMethods, { method: "POST", body, realm: "tenant" }),
  updateAdminShippingMethod: (id: string, body: Record<string, unknown>) =>
    apiRequest<Record<string, unknown>>(`${API.ecommerce.adminShippingMethods}/${id}`, {
      method: "PATCH",
      body,
      realm: "tenant",
    }),
  deleteAdminShippingMethod: (id: string) =>
    apiRequest<void>(`${API.ecommerce.adminShippingMethods}/${id}`, { method: "DELETE", realm: "tenant" }),
};
