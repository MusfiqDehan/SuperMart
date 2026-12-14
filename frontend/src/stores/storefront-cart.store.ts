"use client";

import { create } from "zustand";
import { get as idbGet, set as idbSet } from "idb-keyval";

export interface LocalCartItem {
  product_id: string;
  variant_id?: string | null;
  productId: string;
  variantId?: string | null;
  name: string;
  slug?: string;
  sku?: string;
  image?: string;
  imageUrl?: string;
  unit_price: number;
  unitPrice: number;
  quantity: number;
}

export interface CartItemInput {
  product_id?: string;
  productId?: string;
  variant_id?: string | null;
  variantId?: string | null;
  name: string;
  slug?: string;
  sku?: string;
  image?: string;
  imageUrl?: string;
  unit_price?: number;
  unitPrice?: number;
  quantity: number;
}

function normalizeCartItem(input: CartItemInput): LocalCartItem {
  const pid = input.product_id ?? input.productId ?? "";
  const vid = input.variant_id ?? input.variantId ?? null;
  const price = Number(input.unit_price ?? input.unitPrice ?? 0);
  const img = input.image ?? input.imageUrl;
  return {
    product_id: pid,
    productId: pid,
    variant_id: vid,
    variantId: vid,
    name: input.name,
    slug: input.slug,
    sku: input.sku ?? "",
    image: img,
    imageUrl: img,
    unit_price: price,
    unitPrice: price,
    quantity: input.quantity,
  };
}

function currentHostKey(): string {
  if (typeof window === "undefined") return "default";
  return window.location.host || "default";
}

function safeIdbSet(key: string, val: unknown) {
  if (typeof indexedDB === "undefined") return;
  try {
    void idbSet(key, val).catch(() => {});
  } catch {
    // IndexedDB blocked
  }
}

function storageKey(hostKey: string) {
  return `supermart:offline-cart:${hostKey}`;
}

export function calculateLocalSubtotal(items: LocalCartItem[]): number {
  return Number(
    items.reduce((acc, item) => acc + (item.unit_price ?? item.unitPrice ?? 0) * item.quantity, 0).toFixed(2)
  );
}

interface StorefrontCartState {
  items: LocalCartItem[];
  couponCode: string;
  shippingMethodId: string | null;
  dirtyOffline: boolean;
  hydrated: boolean;
  drawerOpen: boolean;
  openDrawer: () => void;
  closeDrawer: () => void;
  hydrate: (hostKey?: string) => Promise<void>;
  setFromServer: (hostKey: string, items: CartItemInput[]) => void;
  replaceFromServer: (items: CartItemInput[]) => void;
  addLocal: (hostKey: string, item: CartItemInput) => void;
  addOrIncrement: (item: CartItemInput) => void;
  updateLocalQty: (hostKey: string, productId: string, variantId: string | null | undefined, qty: number) => void;
  setQuantity: (productId: string, qty: number, variantId?: string | null) => void;
  removeLocal: (hostKey: string, productId: string, variantId?: string | null) => void;
  removeItem: (productId: string, variantId?: string | null) => void;
  clearLocal: (hostKey: string) => void;
  clear: () => void;
  setCouponCode: (code: string) => void;
  setShippingMethodId: (id: string | null) => void;
  markSynced: () => void;
}

export const useStorefrontCartStore = create<StorefrontCartState>((set, get) => ({
  items: [],
  couponCode: "",
  shippingMethodId: null,
  dirtyOffline: false,
  hydrated: false,
  drawerOpen: false,

  openDrawer: () => set({ drawerOpen: true }),
  closeDrawer: () => set({ drawerOpen: false }),

  hydrate: async (hostKey = currentHostKey()) => {
    try {
      const saved = await idbGet<{ items: CartItemInput[]; dirtyOffline?: boolean }>(
        storageKey(hostKey)
      );
      if (saved && Array.isArray(saved.items)) {
        set({
          items: saved.items.map(normalizeCartItem),
          dirtyOffline: Boolean(saved.dirtyOffline),
          hydrated: true,
        });
        return;
      }
    } catch {
      // IndexedDB unavailable
    }
    set({ hydrated: true });
  },

  setFromServer: (hostKey, rawItems) => {
    const items = rawItems.map(normalizeCartItem);
    set({ items, dirtyOffline: false, hydrated: true });
    safeIdbSet(storageKey(hostKey), { items, dirtyOffline: false });
  },

  replaceFromServer: (rawItems) => {
    get().setFromServer(currentHostKey(), rawItems);
  },

  addLocal: (hostKey, rawItem) => {
    const item = normalizeCartItem(rawItem);
    const current = get().items;
    const idx = current.findIndex(
      (x) => x.product_id === item.product_id && (x.variant_id || null) === (item.variant_id || null)
    );
    const next =
      idx >= 0
        ? current.map((x, i) =>
            i === idx ? { ...x, quantity: x.quantity + item.quantity } : x
          )
        : [...current, item];
    const isOffline = typeof navigator !== "undefined" && !navigator.onLine;
    set({ items: next, dirtyOffline: get().dirtyOffline || isOffline });
    safeIdbSet(storageKey(hostKey), { items: next, dirtyOffline: get().dirtyOffline || isOffline });
  },

  addOrIncrement: (item) => {
    get().addLocal(currentHostKey(), item);
  },

  updateLocalQty: (hostKey, productId, variantId, qty) => {
    const next =
      qty <= 0
        ? get().items.filter(
            (x) => !(x.product_id === productId && (x.variant_id || null) === (variantId || null))
          )
        : get().items.map((x) =>
            x.product_id === productId && (x.variant_id || null) === (variantId || null)
              ? { ...x, quantity: qty }
              : x
          );
    const isOffline = typeof navigator !== "undefined" && !navigator.onLine;
    set({ items: next, dirtyOffline: get().dirtyOffline || isOffline });
    safeIdbSet(storageKey(hostKey), { items: next, dirtyOffline: get().dirtyOffline || isOffline });
  },

  setQuantity: (productId, qty, variantId) => {
    get().updateLocalQty(currentHostKey(), productId, variantId, qty);
  },

  removeLocal: (hostKey, productId, variantId) => {
    get().updateLocalQty(hostKey, productId, variantId, 0);
  },

  removeItem: (productId, variantId) => {
    get().updateLocalQty(currentHostKey(), productId, variantId, 0);
  },

  clearLocal: (hostKey) => {
    set({ items: [], dirtyOffline: false, couponCode: "" });
    safeIdbSet(storageKey(hostKey), { items: [], dirtyOffline: false });
  },

  clear: () => {
    get().clearLocal(currentHostKey());
  },

  setCouponCode: (code) => set({ couponCode: code }),
  setShippingMethodId: (id) => set({ shippingMethodId: id }),
  markSynced: () => set({ dirtyOffline: false }),
}));
