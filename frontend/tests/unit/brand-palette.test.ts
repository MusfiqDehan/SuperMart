import { describe, expect, it } from "vitest";
import {
  buildBrandCssText,
  DEFAULT_BRAND_PRIMARY,
  deriveBrandTokens,
  normalizeBrandHex,
} from "@/lib/theme/brand-palette";

describe("brand-palette", () => {
  it("normalizes valid hex and falls back to violet default on invalid input", () => {
    expect(normalizeBrandHex("#4f46e5")).toBe("#4F46E5");
    expect(normalizeBrandHex("not-a-hex")).toBe(DEFAULT_BRAND_PRIMARY);
    expect(normalizeBrandHex(null)).toBe(DEFAULT_BRAND_PRIMARY);
  });

  it("computes light and dark tokens with contrasting foregrounds", () => {
    const violet = deriveBrandTokens("#7C3AED", "#1E1B4B");
    expect(violet.light["--primary"]).toBe("#7C3AED");
    expect(violet.light["--primary-foreground"]).toBe("#FFFFFF");
    expect(violet.dark["--primary"]).not.toBe("#7C3AED"); // lifted for dark mode contrast

    const brightYellow = deriveBrandTokens("#FACC15", "#1E1B4B");
    expect(brightYellow.light["--primary-foreground"]).toBe("#110B22");
  });

  it("emits scoped CSS rules for both light and dark modes", () => {
    const css = buildBrandCssText("#9333EA", "#2E1065", ":root");
    expect(css).toContain(":root{--primary:#9333EA;");
    expect(css).toContain(".dark{--primary:");
  });
});
