# SuperMart — Centralized Design System Specification

## 1. Visual Philosophy

SuperMart uses a refined commercial SaaS aesthetic built on **cool alabaster / obsidian-indigo** surfaces and a **dynamic Royal Violet / Indigo (`#7C3AED` / `#1E1B4B`)** primary brand engine — dynamically configurable from Platform Admin (`/platform/settings`) with live inheritance for tenants and automatic WCAG AA light/dark token derivation (`frontend/src/lib/theme/brand-palette.ts`).

### Brand Mark (`<SuperMartLogo />` / `<SuperMartMark />`)
- Bespoke geometric isometric ribbon **"S" + retail aisle spark** SVG mark inheriting `var(--primary)` and `var(--primary-foreground)`.
- Automatically recolors live when Platform Admin updates the global primary color or when an entitled tenant customizes their own primary color.
- Seeded as the default emblem for every tenant until they upload a custom logo (gated by `custom_logo`).

### Non-Negotiable Visual Rules
- **No pure `#000000` or `#ffffff` tokens**: Use warm/cool-tinted near-blacks (`#0e1211`, `#141917`) and soft alabaster whites (`#fcfdfc`, `#f6f7f6`) to eliminate harsh eye-strain contrast edges.
- **No decorative clutter**: Avoid excessive glassmorphism, gratuitous neon glows, random rounded pill piles, oversized headings, or repeating identical card grids across landing pages.
- **Data Precision**: Every monetary figure, SKU, quantity, percentage, and timestamp uses `font-variant-numeric: tabular-nums`.
- **Light, Dark & System Modes**: First-class support via `next-themes` (`class` strategy). Marketing pages feature a tactile **Day / Night ("Lights On / Off")** switch driving both UI tokens and matched 4K parallax scene plates.

---

## 2. Color Tokens (`frontend/src/app/globals.css`)

### Light Mode (Day — Default `:root`)

| Token | Hex | Usage |
|---|---|---|
| `--background` | `#f6f7f6` | Main application canvas |
| `--surface` / `--card` | `#fcfdfc` | Elevated panels, tables, cards, modals |
| `--surface-subtle` / `--muted` | `#ecefed` | Secondary fills, table headers, input hover |
| `--border` | `#d9dfdc` | Hairline dividers, card strokes |
| `--border-strong` | `#c1cbc6` | Active borders, form control focus ring base |
| `--foreground` | `#141917` | Primary text, headings |
| `--foreground-secondary` | `#4b5551` | Body copy, secondary labels |
| `--muted-foreground` | `#6b7570` | Captions, placeholders, metadata |
| `--primary` | `#15803d` | Primary Retail Green CTAs, active nav accent |
| `--primary-hover` | `#166534` | Primary interactive hover |
| `--primary-soft` | `#e6f4ea` | Active badge tint, subtle highlights |
| `--primary-foreground` | `#f8faf8` | Text on primary green buttons |
| `--secondary` | `#272e2b` | Graphite high-emphasis secondary actions |
| `--secondary-foreground` | `#f4f6f5` | Text on graphite buttons |
| `--success` | `#15803d` | Positive KPIs, paid/fulfilled/verified badges |
| `--warning` | `#b45309` | Low stock, trial expiring, pending actions |
| `--destructive` | `#b91c1c` | Suspended, failed payments, destructive confirms |
| `--info` | `#0369a1` | Informational banners, in-transit states |

### Dark Mode (Night — `.dark`)

| Token | Hex | Usage |
|---|---|---|
| `--background` | `#0e1211` | Deep graphite night canvas |
| `--surface` / `--card` | `#151b19` | Elevated panels, cards, popovers |
| `--surface-subtle` / `--muted` | `#1d2522` | Table headers, secondary containers |
| `--border` | `#293430` | Crisp low-glare dividers |
| `--border-strong` | `#394842` | Interactive focus & control outlines |
| `--foreground` | `#edf2ef` | High-legibility off-white text |
| `--foreground-secondary` | `#a7b3ad` | Body & secondary text |
| `--muted-foreground` | `#7b8882` | Metadata, axis labels, timestamps |
| `--primary` | `#34d399` | Illuminated emerald retail green for dark surfaces |
| `--primary-hover` | `#22c55e` | Hover emphasis |
| `--primary-soft` | `#122d23` | Tinted active state backgrounds |
| `--primary-foreground` | `#091912` | High-contrast ink on bright emerald buttons |
| `--secondary` | `#242e2a` | Secondary elevated graphite buttons |
| `--secondary-foreground` | `#edf2ef` | Secondary button ink |
| `--success` | `#34d399` | Positive states |
| `--warning` | `#f59e0b` | Alerts / pending |
| `--destructive` | `#f87171` | Destructive / error states |
| `--info` | `#38bdf8` | In-transit / info |

### Chart Series Palette (Recharts)
- Light: `["#15803d", "#0f766e", "#272e2b", "#b45309", "#0369a1"]`
- Dark: `["#34d399", "#2dd4bf", "#94a3b8", "#f59e0b", "#38bdf8"]`

---

## 3. Typography Scale

Loaded via `next/font/google` with `display: "swap"` and zero layout shift:
- `--font-display`: **Plus Jakarta Sans** (`500`, `600`, `700`, `800`) — Marketing display headlines, cinema cover title, storefront hero headlines.
- `--font-sans`: **Geist** / **Inter** (`400`, `500`, `600`, `700`) — Application UI, dashboards, tables, forms, body text.
- `--font-mono`: **Geist Mono** (`400`, `500`) — SKUs, barcodes, transaction IDs, DNS TXT tokens, audit payload diffs.

| Role | Size | Line Height | Weight | Tracking |
|---|---|---|---|---|
| Cinema Cover Title (`p = 0`) | `clamp(3.5rem, min(11vw, 18dvh), 11rem)` | `0.95` | `800` | `-0.04em` |
| Page Display (`h1` Marketing) | `clamp(2.25rem, 4vw, 3.5rem)` | `1.08` | `700` | `-0.03em` |
| Dashboard Page Title (`h1`) | `1.5rem` (24px) | `1.25` | `600` | `-0.02em` |
| Section Heading (`h2`) | `1.125rem` (18px) | `1.35` | `600` | `-0.015em` |
| Card / Table Title (`h3`) | `0.9375rem` (15px) | `1.4` | `600` | `-0.01em` |
| Body Standard | `0.875rem` (14px) | `1.5` | `400` | `0` |
| Dense Table / Label | `0.8125rem` (13px) | `1.4` | `500` | `0` |
| Caption / Badge / Axis | `0.75rem` (12px) | `1.35` | `500` | `0.01em` |

---

## 4. Spacing, Radius & Elevation

- **Spacing Scale**: Strict 4px base (`4, 8, 12, 16, 20, 24, 32, 40, 48, 64, 80, 96`). Dashboard shell padding: `16px` mobile / `24px` desktop; section vertical rhythm: `24px`.
- **Border Radius**:
  - `--radius-xs`: `0.25rem` (4px — badges, kbd hints)
  - `--radius-sm`: `0.375rem` (6px — inputs, buttons, table cells)
  - `--radius-md`: `0.5rem` (8px — cards, dropdowns, alerts)
  - `--radius-lg`: `0.75rem` (12px — dialogs, sheets, preview frames)
- **Subtle Elevation** (prefer crisp 1px `--border` over heavy drop shadows):
  - `--shadow-xs`: `0 1px 2px rgba(14, 18, 17, 0.04)`
  - `--shadow-sm`: `0 2px 8px -2px rgba(14, 18, 17, 0.06), 0 1px 2px rgba(14, 18, 17, 0.04)`
  - `--shadow-md`: `0 10px 24px -6px rgba(14, 18, 17, 0.10), 0 2px 6px rgba(14, 18, 17, 0.05)`

---

## 5. Multi-Theme Storefront Token Isolation

Customer Storefronts inject tenant CSS custom properties on the storefront shell wrapper (`--store-primary`, `--store-secondary`, `--store-font-display`, `--store-font-body`, `--store-radius`) derived from `StorefrontSettings.published_config` (or `draft_config` in preview mode) and `Tenant.primary_color` / `secondary_color`. The 4 built-in themes override layout geometry and typographic voice without leaking styles into Tenant Admin `/dashboard/*`:
1. **`supermarket` (Modern Supermarket)**: High-density department rail, fresh-produce promotional strip, quick-add counter right on product cards, sticky utility header with prominent aisle search.
2. **`minimal` (Minimal Commerce)**: Generous editorial whitespace, centered wordmark header, full-bleed lookbook hero, understated 3-column catalog grid with hover quick-view.
3. **`boutique` (Premium Boutique)**: Asymmetric split hero, refined serif display pairings, curated collection story blocks, sticky split-screen product detail layout.
4. **`marketplace` (Grocery Marketplace)**: Omnibox mega-search header, category icon ribbon, multi-banner deals mosaic, dense faceted left-rail catalog filters.

---

## 6. 6-Chapter Day/Night `nano-banana-parallax` Specification (`/`)

- **Style Anchor (Day — Lights On)**: Crisp architectural photography of a sunlit contemporary flagship supermarket with pale limestone floors, oak produce displays, brushed aluminum shelving, abundant glass skylights, and calm pale overhead copy pockets (`#141917` ink).
- **Style Anchor (Night — Lights Off)**: Atmospheric after-hours architectural photography of the same flagship supermarket illuminated by warm pendant tungsten accents and restrained emerald signage over deep slate-graphite shadows (`#edf2ef` ink).
- **Stage Engineering**: `position: fixed; inset: 0` over a `600vh` scroll spacer; shared `16:9` overscan container (`scale(1.08–1.14)`); raw `<img>` tags without `decoding="async"` + idle `img.decode()` warm-up; pure reversible `requestAnimationFrame` scroll progress `p ∈ [0, 1]`; `<= 6` active 4K textures; automatic `prefers-reduced-motion` and coarse-pointer disabling; full `qa_capture.mjs` pixel-contrast compliance (`>= 4.5:1` body, `>= 3.0:1` display, `bg_std <= 0.20`) in both Day and Night modes.
