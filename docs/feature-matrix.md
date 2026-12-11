# SuperMart — Four-Layer Feature & Authorization Matrix

SuperMart strictly separates **four orthogonal access-control concepts** across both backend enforcement and frontend UI rendering:

1. **Global Feature Availability (`public.tenancy_feature`)**: Canonical code-synced registry (`apps/tenancy/feature_registry.py`, synced via `manage.py sync_features` — 81 canonical tenant features across 15 groups, 29 API-enforced `PACKAGE_GATED_KEYS`). Dynamic feature creation is intentionally disabled (`POST /api/v1/platform-owner/features/` returns `405`) so UI and backend enforcement never drift. Platform Admins can globally enable/disable any non-core-locked feature at `/platform/feature-management` (`dashboard` is core-locked).
2. **Subscription Plan Entitlement (`public.billing_packagefeature`)**: Whether the tenant's active `Package` (`essential`, `advance`, `enterprise`, or custom) includes the feature key and numeric quotas (`max_branches`, `max_users`, `max_custom_roles`, `max_admins`, `max_staff`, `role_limits`). Editing plan entitlements via `PUT /api/v1/billing/packages/<id>/features/` immediately invalidates Redis feature caches for all subscribed tenants.
3. **Tenant-Level Override & Configuration (`public.tenancy_tenant.features`, `landing_page_enabled`, `custom_domain_enabled`, `StorefrontSettings.enabled`)**: Platform-admin per-tenant override (`GET`/`PATCH /api/v1/platform-owner/tenants/<id>/features/` with `true` / `false` / `null` to inherit from package) AND tenant-admin module activation (e.g., a plan includes `storefront`, but the tenant can still toggle `StorefrontSettings.enabled = false`). Unknown feature keys are rejected with `400`.
4. **User Role Permission (`<schema>.access_rolepermission` / `public.tenancy_platformrolepermission`)**: What level (`none < view < edit < full`) the authenticated user's assigned role(s) grant, further constrained by branch/warehouse scoping (`UserRole.branch` / `UserRole.warehouse`).

> **Backend & Frontend Security Invariant**: Both backend (`HasFeaturePermission` / `HasAnyFeaturePermission`) and frontend (`isTenantFeatureEnabled` in `frontend/src/lib/permissions/rbac.ts`) fail **closed** against `enabled_features` from `GET /api/v1/access/me/`. Frontend gates hide disallowed nav items, block direct routes with upgrade/disabled notices, and suppress forbidden API calls, while every backend endpoint independently enforces global feature status, package entitlement, tenant override, user role level, and branch/warehouse scope server-side.

---

## 1. Evaluation Order (`apps/access/services/permissions.py`)

```text
Request -> 1. Tenant Resolved & Active? (allows_user_entry)
        -> 2. Global Feature Enabled? (Feature.is_enabled)
        -> 3. Tenant Entitled? (Active Package Features + Tenant.features Override)
              [Applies EVEN to tenant `admin` for all PACKAGE_GATED_KEYS!]
        -> 4. User Permission Level >= Required Level? (`admin` gets `full`; else max across UserRoles)
        -> 5. Branch / Warehouse Scope Check? (Admin = all; non-admin = assigned branch/warehouse IDs)
```

Exceptions (`ROLE_ONLY_KEYS` — exempt from plan checks so tenant admins are never locked out of administration):
- `permissions` (`IsRoleAdmin`)
- `general_settings` (`CanManageTenantBranding`)

---

## 2. Seeded Subscription Plans & Quotas (`seed_pos_catalog`)

| Plan (`slug`) | Monthly / Yearly | Self-Service | `landing_customizable` | `max_branches` | `max_users` | `max_custom_roles` | Included Features |
|---|---|---|---|---|---|---|---|
| **Essential** (`essential`) | `\$29` / `\$290` | Yes | `false` (fixed section order) | `3` | `25` | `3` | Core POS, Products, Inventory, Warehouses, Barcodes/QR, Stock Adjust/Transfer, Branches, Customers, + all 8 E-commerce keys (25 core keys) |
| **Advance** (`advance`, Popular) | `\$79` / `\$790` | Yes | `true` (full editor & section order) | `10` | `100` | `10` | All 86 tenant feature keys (adds HRM, Promotions/Coupons, Procurement, Reports, Website Settings) |
| **Enterprise** (`enterprise`) | Custom | No (Contact Sales) | `true` | Unlimited (`0`) | Unlimited (`0`) | Unlimited (`0`) | All 86 tenant feature keys + Custom Domains + dedicated limits |

---

## 3. Tenant Feature Registry (`TENANT_REGISTRY` — 86 Keys across 15 Groups)

`*` denotes API-enforced `PACKAGE_GATED_KEYS` / `ROLE_ONLY_KEYS` returned by `GET /api/v1/access/features/`.

| Group | Feature Keys | Default Essential | Default Advance/Enterprise | Frontend Routes & Modules |
|---|---|---|---|---|
| **Core (3)** | `dashboard*`, `pos*`, `orders` | Yes | Yes | `/dashboard/overview`, `/dashboard/pos`, `/dashboard/orders` |
| **Inventory (13)** | `inventory*`, `products*`, `add_product`, `expired_products`, `low_stocks`, `categories`, `sub_categories`, `brands`, `units`, `variant_attributes`, `warranties`, `barcodes*`, `qrcodes*` | Core keys | All | `/dashboard/products*`, `/categories`, `/brands`, `/attributes`, `/labels` |
| **Ecommerce (8)** | `storefront*`, `ecommerce_products*`, `ecommerce_orders*`, `ecommerce_customers*`, `ecommerce_cart*`, `ecommerce_checkout*`, `ecommerce_wishlist*`, `ecommerce_reviews*` | All 8 | All 8 | `/dashboard/storefront*`, `/dashboard/orders` (Online), `/dashboard/customers`, Public Storefront |
| **Stock (3)** | `manage_stocks`, `stock_adjustment*`, `stock_transfer*` | Adjust/Transfer | All | `/dashboard/inventory` |
| **Sales (5)** | `online_orders`, `pos_orders*`, `invoices`, `sales_returns`, `quotations` | `pos_orders` | All | `/dashboard/orders`, `/dashboard/pos` |
| **Promo (3)** | `coupons`, `gift_cards`, `discounts` | No | All | `/dashboard/coupons`, `/dashboard/discounts` |
| **Purchases (3)** | `purchases`, `purchase_orders`, `purchase_returns` | No | All | `/dashboard/procurement` |
| **Finance (8)** | `expenses`, `income`, `bank_accounts`, `money_transfer`, `balance_sheet`, `trial_balance`, `cash_flow`, `account_statement` | No | All | `/dashboard/reports` (financial tabs where backed) |
| **People (6)** | `customers*`, `billers`, `suppliers`, `stores`, `branches*`, `warehouses*` | `customers`, `branches`, `warehouses` | All | `/dashboard/customers`, `/branches`, `/warehouses`, `/procurement` |
| **HRM (8)** | `employees*`, `departments*`, `designations*`, `shifts*`, `attendance*`, `leaves*`, `holidays*`, `payroll*` | No | All 8 | `/dashboard/hrm` |
| **Reports (12)** | `sales_report`, `purchase_report`, `inventory_report`, `invoice_report`, `supplier_report`, `customer_report`, `product_report`, `expense_report`, `income_report`, `tax_report`, `profit_loss`, `annual_report` | No | All 12 | `/dashboard/reports`, `/dashboard/analytics` |
| **User Management (2)** | `users`, `user_management` | Via `permissions` | All | `/dashboard/staff` |
| **Billing (1)** | `billing` | Tenant Admin | Tenant Admin | `/dashboard/subscription`, `/dashboard/payments` |
| **Settings (8)** | `general_settings*`, `custom_store_name*`, `custom_logo*`, `custom_theme_color*`, `website_settings*`, `app_settings`, `system_settings`, `financial_settings` | `general_settings`, `custom_store_name` | All | `/dashboard/settings`, `/dashboard/storefront/branding`, `/dashboard/domains` |
| **Administration (1)** | `permissions*` | Role-only | Role-only | `/dashboard/roles`, `/dashboard/permissions` |

---

## 4. Platform Module Permissions (`PLATFORM_MODULES` — 17 Modules)

| Group | Module Keys | `superadmin` | `platform_manager` | `support_agent` | Platform Routes |
|---|---|---|---|---|---|
| **Overview (7)** | `platform.dashboard`, `platform.tenants`, `platform.subscriptions`, `platform.packages`, `platform.products`, `platform.domain`, `platform.invoices` | `full` all | `full` dashboard/tenants/subscriptions; `view` rest | `view` dashboard/tenants/subscriptions | `/platform/dashboard`, `/tenants`, `/subscriptions`, `/plans`, `/billing`, `/analytics` |
| **Admin (5)** | `platform.platform_users`, `platform.features`, `platform.audit_logs`, `platform.settings`, `platform.billing` | `full` all | `view` all | `view` `audit_logs` only | `/platform/users`, `/roles`, `/permissions`, `/feature-management`, `/audit-logs`, `/settings`, `/integrations`, `/coupons` |
| **Content (5)** | `platform.pages`, `platform.blogs`, `platform.locations`, `platform.testimonials`, `platform.faq` | `full` all | `view` all | `none` | Reserved for future CMS expansion |
