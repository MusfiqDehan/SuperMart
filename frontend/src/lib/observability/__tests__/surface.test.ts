import { describe, expect, it } from "vitest";
import { getSurface } from "../surface";

describe("getSurface", () => {
  it("classifies platform, pos, admin, storefront, and marketing routes", () => {
    expect(getSurface("/platform/dashboard")).toBe("platform");
    expect(getSurface("/platform/system-health")).toBe("platform");
    expect(getSurface("/pos")).toBe("pos");
    expect(getSurface("/tenant/admin/pos/checkout")).toBe("pos");
    expect(getSurface("/dashboard/orders")).toBe("admin");
    expect(getSurface("/tenant/admin/dashboard/inventory")).toBe("admin");
    expect(getSurface("/tenant/storefront/products/apple")).toBe("storefront");
    expect(getSurface("/products/apple", true)).toBe("storefront");
    expect(getSurface("/", false)).toBe("marketing");
  });
});
