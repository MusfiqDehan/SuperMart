import { describe, expect, it } from "vitest";
import {
  calculateLocalSubtotal,
  useStorefrontCartStore,
} from "@/stores/storefront-cart.store";
import { formatCurrency } from "@/lib/utils/format";
import { extractListItems, normalizeFieldErrors } from "@/lib/api/errors";
import { normalizeStorefrontConfig } from "@/themes/schema";
import { getThemeDefinition, THEME_REGISTRY } from "@/themes/registry";

describe("Cart Math, Storefront Themes & API Helpers", () => {
  it("calculates cart totals accurately and supports add/update/remove", () => {
    const store = useStorefrontCartStore.getState();
    store.clear();
    store.addOrIncrement({
      productId: "p1",
      name: "Organic Honey",
      unitPrice: 12.5,
      quantity: 2,
    });
    store.addOrIncrement({
      productId: "p2",
      name: "Sourdough Loaf",
      unitPrice: 4.25,
      quantity: 1,
    });
    expect(calculateLocalSubtotal(useStorefrontCartStore.getState().items)).toBe(29.25);

    useStorefrontCartStore.getState().setQuantity("p1", 3);
    expect(calculateLocalSubtotal(useStorefrontCartStore.getState().items)).toBe(41.75);

    useStorefrontCartStore.getState().removeItem("p2");
    expect(useStorefrontCartStore.getState().items).toHaveLength(1);
    useStorefrontCartStore.getState().clear();
  });

  it("formats currencies and normalizes Django omit_empty list payloads", () => {
    expect(formatCurrency(1250.5, "USD")).toBe("$1,250.50");
    expect(extractListItems({ items: [{ id: 1 }] })).toEqual([{ id: 1 }]);
    expect(extractListItems(undefined)).toEqual([]);
    expect(normalizeFieldErrors({ email: ["Already in use."] })).toEqual({
      email: ["Already in use."],
    });
  });

  it("normalizes storefront config and resolves all 4 distinct themes", () => {
    const cfg = normalizeStorefrontConfig({
      active_theme: "boutique",
      store_name: "Kamal Reserve",
    });
    expect(cfg.activeTheme).toBe("boutique");
    expect(cfg.storeName).toBe("Kamal Reserve");
    expect(Object.keys(THEME_REGISTRY)).toEqual([
      "supermarket",
      "minimal",
      "boutique",
      "marketplace",
    ]);
    expect(getThemeDefinition("minimal").name).toBe("Minimal Commerce");
  });
});
