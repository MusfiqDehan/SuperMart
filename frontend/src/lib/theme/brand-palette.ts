export const DEFAULT_BRAND_PRIMARY = "#7C3AED";
export const DEFAULT_BRAND_SECONDARY = "#1E1B4B";

const HEX_RE = /^#([0-9a-fA-F]{6})$/;

export interface BrandColorPreset {
  name: string;
  primary: string;
  secondary: string;
}

export const BRAND_COLOR_PRESETS: BrandColorPreset[] = [
  { name: "Royal Violet", primary: "#7C3AED", secondary: "#1E1B4B" },
  { name: "Electric Indigo", primary: "#4F46E5", secondary: "#1E1B4B" },
  { name: "Imperial Purple", primary: "#9333EA", secondary: "#2E1065" },
  { name: "Orchid Plum", primary: "#A855F7", secondary: "#2E1065" },
  { name: "Sapphire Cobalt", primary: "#2563EB", secondary: "#172554" },
  { name: "Fresh Emerald", primary: "#059669", secondary: "#064E3B" },
  { name: "Ruby Rose", primary: "#E11D48", secondary: "#4C0519" },
  { name: "Amber Copper", primary: "#D97706", secondary: "#451A03" },
];

export function normalizeBrandHex(value: string | null | undefined, fallback = DEFAULT_BRAND_PRIMARY): string {
  const trimmed = (value || "").trim();
  if (HEX_RE.test(trimmed)) return trimmed.toUpperCase();
  return fallback.toUpperCase();
}

function hexToRgb(hex: string): [number, number, number] {
  const clean = hex.replace("#", "");
  return [
    parseInt(clean.slice(0, 2), 16),
    parseInt(clean.slice(2, 4), 16),
    parseInt(clean.slice(4, 6), 16),
  ];
}

function rgbToHex(r: number, g: number, b: number): string {
  const clamp = (n: number) => Math.max(0, Math.min(255, Math.round(n)));
  return (
    "#" +
    [clamp(r), clamp(g), clamp(b)]
      .map((c) => c.toString(16).padStart(2, "0"))
      .join("")
      .toUpperCase()
  );
}

function rgbToHsl(r: number, g: number, b: number): [number, number, number] {
  const rn = r / 255;
  const gn = g / 255;
  const bn = b / 255;
  const max = Math.max(rn, gn, bn);
  const min = Math.min(rn, gn, bn);
  const l = (max + min) / 2;
  if (max === min) return [0, 0, l * 100];
  const d = max - min;
  const s = l > 0.5 ? d / (2 - max - min) : d / (max + min);
  let h = 0;
  switch (max) {
    case rn:
      h = (gn - bn) / d + (gn < bn ? 6 : 0);
      break;
    case gn:
      h = (bn - rn) / d + 2;
      break;
    default:
      h = (rn - gn) / d + 4;
      break;
  }
  return [h * 60, s * 100, l * 100];
}

function hslToRgb(h: number, s: number, l: number): [number, number, number] {
  const hn = ((h % 360) + 360) % 360 / 360;
  const sn = Math.max(0, Math.min(100, s)) / 100;
  const ln = Math.max(0, Math.min(100, l)) / 100;
  if (sn === 0) {
    const v = ln * 255;
    return [v, v, v];
  }
  const q = ln < 0.5 ? ln * (1 + sn) : ln + sn - ln * sn;
  const p = 2 * ln - q;
  const hue2rgb = (t: number) => {
    let tt = t;
    if (tt < 0) tt += 1;
    if (tt > 1) tt -= 1;
    if (tt < 1 / 6) return p + (q - p) * 6 * tt;
    if (tt < 1 / 2) return q;
    if (tt < 2 / 3) return p + (q - p) * (2 / 3 - tt) * 6;
    return p;
  };
  return [hue2rgb(hn + 1 / 3) * 255, hue2rgb(hn) * 255, hue2rgb(hn - 1 / 3) * 255];
}

function relativeLuminance(r: number, g: number, b: number): number {
  const srgb = [r, g, b].map((v) => {
    const c = v / 255;
    return c <= 0.03928 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4);
  });
  return 0.2126 * srgb[0]! + 0.7152 * srgb[1]! + 0.0722 * srgb[2]!;
}

export interface DerivedBrandTokens {
  light: Record<string, string>;
  dark: Record<string, string>;
}

export function deriveBrandTokens(
  primaryHex?: string | null,
  secondaryHex?: string | null
): DerivedBrandTokens {
  const primary = normalizeBrandHex(primaryHex, DEFAULT_BRAND_PRIMARY);
  const secondary = normalizeBrandHex(secondaryHex, DEFAULT_BRAND_SECONDARY);
  const [r, g, b] = hexToRgb(primary);
  const [h, s, l] = rgbToHsl(r, g, b);

  // Light mode palette
  const lightHoverRgb = hslToRgb(h, Math.min(100, s + 4), Math.max(18, l - 9));
  const lightSoftRgb = hslToRgb(h, Math.min(82, Math.max(24, s * 0.85)), 95);
  const lightAccentFgRgb = hslToRgb(h, Math.min(90, s), Math.min(34, Math.max(20, l - 18)));
  const lightPrimaryFg = relativeLuminance(r, g, b) > 0.42 ? "#110B22" : "#FFFFFF";

  // Dark mode palette (automatically balanced for WCAG AA legibility on dark surfaces AND button ink)
  const darkPrimaryL = Math.max(58, Math.min(68, l + 8));
  const darkPrimaryS = Math.min(92, Math.max(58, s));
  const darkPrimaryRgb = hslToRgb(h, darkPrimaryS, darkPrimaryL);
  const darkHoverRgb = hslToRgb(h, Math.min(95, darkPrimaryS + 4), Math.max(50, darkPrimaryL - 7));
  const darkSoftRgb = hslToRgb(h, Math.min(52, Math.max(26, s * 0.65)), 19);
  const darkAccentFgRgb = hslToRgb(h, Math.min(90, darkPrimaryS), 88);
  const darkPrimaryFg =
    relativeLuminance(darkPrimaryRgb[0], darkPrimaryRgb[1], darkPrimaryRgb[2]) > 0.40
      ? "#0F0A1F"
      : "#FFFFFF";

  return {
    light: {
      "--primary": primary,
      "--primary-hover": rgbToHex(...lightHoverRgb),
      "--primary-soft": rgbToHex(...lightSoftRgb),
      "--primary-foreground": lightPrimaryFg,
      "--accent": rgbToHex(...lightSoftRgb),
      "--accent-foreground": rgbToHex(...lightAccentFgRgb),
      "--ring": primary,
      "--brand-secondary": secondary,
      "--primary-glow": `rgba(${r}, ${g}, ${b}, 0.30)`,
    },
    dark: {
      "--primary": rgbToHex(...darkPrimaryRgb),
      "--primary-hover": rgbToHex(...darkHoverRgb),
      "--primary-soft": rgbToHex(...darkSoftRgb),
      "--primary-foreground": darkPrimaryFg,
      "--accent": rgbToHex(...darkSoftRgb),
      "--accent-foreground": rgbToHex(...darkAccentFgRgb),
      "--ring": rgbToHex(...darkPrimaryRgb),
      "--brand-secondary": secondary,
      "--primary-glow": `rgba(${Math.round(darkPrimaryRgb[0])}, ${Math.round(darkPrimaryRgb[1])}, ${Math.round(darkPrimaryRgb[2])}, 0.36)`,
    },
  };
}

export function buildBrandCssText(
  primaryHex?: string | null,
  secondaryHex?: string | null,
  scopeSelector = ":root"
): string {
  const tokens = deriveBrandTokens(primaryHex, secondaryHex);
  const formatDecls = (map: Record<string, string>) =>
    Object.entries(map)
      .map(([k, v]) => `${k}:${v};`)
      .join("");
  const darkSelector =
    scopeSelector === ":root" ? ".dark" : `.dark ${scopeSelector}`;
  return `${scopeSelector}{${formatDecls(tokens.light)}}${darkSelector}{${formatDecls(tokens.dark)}}`;
}

const STYLE_TAG_ID = "supermart-dynamic-brand-theme";

export function applyBrandPaletteToDocument(
  primaryHex?: string | null,
  secondaryHex?: string | null
): void {
  if (typeof document === "undefined") return;
  const css = buildBrandCssText(primaryHex, secondaryHex, ":root");
  let styleEl = document.getElementById(STYLE_TAG_ID) as HTMLStyleElement | null;
  if (!styleEl) {
    styleEl = document.createElement("style");
    styleEl.id = STYLE_TAG_ID;
    document.head.appendChild(styleEl);
  }
  if (styleEl.textContent !== css) {
    styleEl.textContent = css;
  }
}
