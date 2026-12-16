# SuperMart — Backend API Integration Inventory

> **Source of Truth**: Audited directly from `backend/config/{public_urls,urls,asgi}.py` and all `backend/apps/*`.
> **Legend**: `[EXISTING]` = verified present in backend today | `[FIX]` = existing endpoint patched in Phase 1B | `[NEW]` = added in Phase 1B full-stack expansion.

## Global Contract Conventions

- **Envelope**:
  - Success: `{ "success": true, "message": "<str>", "data": <T> }`
  - List: `{ "success": true, "message": "<str>", "data": { "items": T[], "pagination"?: { "has_next": bool, "has_previous": bool, "page_size": int, "next_cursor"?: str, "previous_cursor"?: str }, "meta"?: object } }`
  - Error: `{ "success": false, "message": "<str>", "error_code": "<ErrorCode>", "errors"?: Record<string, string[]> }`
- **`omit_empty` Rule (`shared/responses/builders.py`)**: All `None`, `{}`, and `[]` values are recursively stripped from JSON responses **except** keys named `"items"`. Frontend Zod decoders always default omitted arrays/dicts/nullables.
- **Auth Actors**:
  - `Platform`: `supermart_platform_access` `httpOnly` cookie (+ `X-Requested-With: XMLHttpRequest`) or `Authorization: Bearer <jwt>`
  - `Tenant`: `supermart_access` `httpOnly` cookie (+ `X-Requested-With: XMLHttpRequest`) or `Authorization: Bearer <jwt>`
  - `Customer`: `supermart_store_session` `httpOnly` cookie (+ `X-Requested-With: XMLHttpRequest`)
  - `Guest Cart`: `supermart_store_cart` cookie or `X-Store-Cart: <uuid>:<secret>` header
- **Standard Error Codes**: `AUTHENTICATION_REQUIRED` (401), `INVALID_CREDENTIALS` (401), `TOKEN_EXPIRED` (401), `PERMISSION_DENIED` (403), `LIMIT_EXCEEDED` (403), `TENANT_SUSPENDED` (403), `TENANT_NOT_FOUND` (404), `NOT_FOUND` (404), `VALIDATION_ERROR` (400), `INVALID_CURSOR` (400), `INSUFFICIENT_STOCK` (400), `PAYMENT_FAILED` (400/503), `DUPLICATE_RESOURCE` (409), `RATE_LIMIT_EXCEEDED` (429 + `Retry-After`), `INTERNAL_SERVER_ERROR` (500).

---

## 1. Health & Tenant Resolution (`lib/api/modules/tenant.api.ts`)

| Status | Method | Endpoint | Schema | Auth / Perm | Params / Body | Response `data` | Frontend Module |
|---|---|---|---|---|---|---|---|
| `[EXISTING]` | `GET` | `/api/v1/health/ready/` | public + tenant | Public | — | `{ ok, checks: { database, redis }, host }` (raw JSON) | Docker healthcheck |
| `[EXISTING]` | `GET` | `/api/v1/health/tenant/` | public + tenant | Public | — | `{ ok, schema_name, tenant_name, host, scope }` (raw JSON) | Diagnostics |
| `[NEW]` | `GET` | `/api/v1/tenancy/public/resolve/` | public + tenant | Public | Resolved via `Host` | `{ scope, status, is_enabled, storefront_enabled, landing_page_enabled, name, slug, active_theme, primary_color, secondary_color, company_logo?, favicon? }` | `proxy.ts`, SSR tenant layouts |
| `[NEW]` | `POST` | `/api/v1/tenancy/public/contact/` | public | Public (throttled) | `{ name, email, company?, phone?, plan_interest?, message }` | `{ id, created_at }` | Marketing `/contact` |

---

## 2. Tenant Auth, Onboarding & Profile (`lib/api/modules/auth.api.ts`, `tenants.api.ts`)

| Status | Method | Endpoint | Schema | Auth / Perm | Params / Body | Response `data` | Frontend Module |
|---|---|---|---|---|---|---|---|
| `[EXISTING]` | `POST` | `/api/v1/tenancy/register/` | public | Public (10/hr) | `{ subdomain, company_name, admin_email, admin_full_name?, contact_phone?, plan? }` | `{ pending_tenant: { company_name, subdomain, domain }, invitation_id }` | `/register` |
| `[FIX]` | `POST` | `/api/v1/tenancy/auth/login/` | public | Public (30/min) | `{ email, password, subdomain?, domain? }` | `{ access, refresh, handoff_code, tenant: { id, name, schema_name, domain, primary_color, secondary_color, company_logo? } }` + sets cookies | `/login`, `/_auth/handoff` |
| `[NEW]` | `POST` | `/api/v1/tenancy/auth/handoff/exchange/` | public | Public (30/min) | `{ code }` | `{ tenant: {...}, user: {...} }` + sets `supermart_access`/`supermart_refresh` cookies | `/_auth/handoff` |
| `[FIX]` | `POST` | `/api/v1/tenancy/auth/refresh/` | public | Public (30/min) | `{ refresh? }` or cookie | `{ access, refresh }` + rotates cookies (fixes missing `user_id` + checks `allows_user_entry()`) | API Client / BFF |
| `[EXISTING]` | `POST` | `/api/v1/tenancy/auth/logout/` | public | Public | `{ refresh? }` or cookie | `{}` (blacklists token, clears cookies) | All tenant shells |
| `[EXISTING]` | `POST` | `/api/v1/tenancy/tokens/validate/` | public | Public | `{ token }` | `{ token_type, email, full_name, company_name, subdomain, tenant_domain, expires_at, password_setup_url }` | `/setup-password` |
| `[EXISTING]` | `POST` | `/api/v1/tenancy/password/setup/` | public | Public (20/hr) | `{ token, password, confirm_password }` | `{ message, tenant_schema, tenant_domain, login_url }` | `/setup-password` |
| `[EXISTING]` | `POST` | `/api/v1/tenancy/password/reset/request/` | public | Public (10/hr) | `{ email, subdomain?, domain? }` | `{}` | `/forgot-password` |
| `[EXISTING]` | `POST` | `/api/v1/tenancy/password/reset/confirm/` | public | Public (20/hr) | `{ token, password, confirm_password }` | `{ message, tenant_schema, tenant_domain, login_url }` | `/setup-password` |
| `[EXISTING]` | `POST` | `/api/v1/tenancy/invitations/validate/` | public | Public | `{ token }` | `{ token_type, email, full_name, role_slug, role_name, branch_id?, warehouse_id?, company_name, subdomain, expires_at }` | `/invite/tenant` |
| `[FIX]` | `POST` | `/api/v1/tenancy/invitations/accept/` | public | Public (20/hr) | `{ token, password }` | `{ access, refresh, handoff_code, tenant_domain, user }` + sets cookies | `/invite/tenant` |
| `[FIX]` | `GET` / `PATCH` | `/api/v1/tenancy/me/` | tenant | Tenant | `PATCH`: `{ full_name?, phone? }` | User profile + `profile_picture?` | `/dashboard/settings` |
| `[EXISTING]` | `PUT` / `PATCH` / `DELETE` | `/api/v1/tenancy/me/profile-picture/` | tenant | Tenant | Multipart `file` (≤5MB raster) | `{ profile_picture: AssetSummary }` | Profile avatar |
| `[EXISTING]` | `GET` | `/api/v1/tenancy/me/features/` | tenant | Tenant | — | `{ features: string[] }` | Feature provider |
| `[EXISTING]` | `POST` | `/api/v1/tenancy/password/change/` | tenant | Tenant | `{ current_password, new_password }` | `{}` | Account security |
| `[EXISTING]` | `GET` | `/api/v1/tenancy/users/` & `/<uuid:user_id>/` | tenant | `CanViewTenantUsers` | `?cursor=&page_size=&branch=&search=&include_inactive=` | Paginated tenant users + detail `role_assignments` | `/dashboard/staff` |
| `[EXISTING]` | `PATCH` | `/api/v1/tenancy/users/<uuid:user_id>/roles/` | tenant | `IsRoleAdmin` | `{ assignments: [{ role_slug, branch_id?, warehouse_id? }] }` | `{ role_assignments }` | `/dashboard/staff` |
| `[EXISTING]` | `POST` | `/api/v1/tenancy/users/<uuid:user_id>/deactivate/` | tenant | `IsRoleAdmin` | — | `{}` | `/dashboard/staff` |
| `[NEW]` | `POST` | `/api/v1/tenancy/users/<uuid:user_id>/reactivate/` | tenant | `IsRoleAdmin` | — | `{}` | `/dashboard/staff` |
| `[EXISTING]` | `GET` / `POST` / `DELETE` | `/api/v1/tenancy/invitations/` & `/<uuid:id>/` | tenant | `CanManageEmployeeInvitations` | `POST`: `{ email, full_name, role_slug, branch_id?, warehouse_id? }` | Paginated invitations | `/dashboard/staff` |
| `[EXISTING]` | `GET` / `PATCH` | `/api/v1/tenancy/settings/branding/` | tenant | Auth / `CanManageTenantBranding` | `{ primary_color?, secondary_color? }` | `{ id, name, slug, company_logo?, primary_color, secondary_color }` | `/dashboard/storefront/branding` |
| `[EXISTING]` | `PUT` / `PATCH` / `DELETE` | `/api/v1/tenancy/settings/branding/logo/` | tenant | `CanManageTenantBranding` | Multipart `file` | `{ company_logo: AssetSummary }` | Branding |
| `[EXISTING]` | `GET` | `/api/v1/tenancy/public/landing/` | tenant | Public | — | `{ name, slug, company_logo?, hero_image?, landing_page }` | Storefront SSR |
| `[EXISTING]` | `GET` / `PATCH` | `/api/v1/tenancy/settings/landing/` & `/hero/` | tenant | `website_settings:view/edit` | Landing metadata / multipart `file` | `{ landing_page_enabled, landing_customizable, landing_page, hero_image? }` | Storefront branding |
| `[NEW]` | `GET` / `POST` / `DELETE` | `/api/v1/tenancy/domains/` & `/<uuid:id>/` | tenant | Tenant Admin | `POST`: `{ domain }` | Custom domains list w/ `verification_token`, `is_verified`, `is_primary`, DNS instructions | `/dashboard/domains` |
| `[NEW]` | `POST` | `/api/v1/tenancy/domains/<uuid:id>/verify/` & `/set-primary/` | tenant | Tenant Admin | — | DNS TXT/CNAME verification result + triggers `TraefikCustomDomainSyncService` | `/dashboard/domains` |

---

## 3. Access & Tenant RBAC (`lib/api/modules/access.api.ts`)

| Status | Method | Endpoint | Schema | Auth / Perm | Params / Body | Response `data` | Frontend Module |
|---|---|---|---|---|---|---|---|
| `[EXISTING]` | `GET` | `/api/v1/access/me/` | tenant | Tenant | — | `{ user_id, email, full_name, profile_picture?, role_slugs, is_tenant_admin, permissions, enabled_features, package_gated_features }` | Tenant Shell & Guards |
| `[EXISTING]` | `GET` | `/api/v1/access/navigation/` | tenant | Tenant | — | `{ nav: NavNode[], routes: Record<path, { feature_key, level }> }` | Dynamic Sidebar |
| `[EXISTING]` | `GET` | `/api/v1/access/features/` | tenant | `IsRoleAdmin` | — | `{ items: [{ key, name, group, description }] }` | `/dashboard/permissions` |
| `[EXISTING]` | `GET` / `POST` / `PATCH` / `DELETE` | `/api/v1/access/roles/` & `/<uuid:pk>/` | tenant | `IsRoleAdmin` | `{ name, slug, description?, color? }` | Role objects + `user_count`, `permissions` | `/dashboard/roles` |
| `[EXISTING]` | `GET` / `PUT` | `/api/v1/access/roles/<uuid:role_id>/permissions/` | tenant | `IsRoleAdmin` | `{ permissions: [{ feature_key, permission_level }] }` | Role permission list | `/dashboard/permissions` |
| `[EXISTING]` | `GET` / `POST` / `PATCH` / `DELETE` | `/api/v1/access/user-roles/` & `/<uuid:pk>/` | tenant | `IsRoleAdmin` | `{ user_id, role, branch?, warehouse? }` | Branch/warehouse-scoped user-role assignments | `/dashboard/staff`, `/dashboard/permissions` |

---

## 4. Platform Administration (`lib/api/modules/platform.api.ts`)

All endpoints run on `public` schema (`/api/v1/platform-owner/*` forced public by middleware).

| Status | Method | Endpoint | Auth / Perm | Params / Body | Response `data` | Frontend Module |
|---|---|---|---|---|---|---|
| `[FIX]` | `POST` | `/api/v1/platform-owner/auth/login/` | Public (30/min) | `{ email, password }` | `{ access, refresh, user }` + sets `supermart_platform_*` httpOnly cookies | `/platform/login` |
| `[FIX]` | `POST` | `/api/v1/platform-owner/auth/refresh/` | Public (30/min) | `{ refresh? }` or cookie | `{ access, refresh }` + rotates cookies (fixes `user_id`) | Platform API Client |
| `[NEW]` | `POST` | `/api/v1/platform-owner/auth/logout/` | Public | `{ refresh? }` or cookie | `{}` (blacklists refresh + clears cookies) | Platform Shell |
| `[FIX]` | `GET` / `PATCH` | `/api/v1/platform-owner/me/` & `PUT/DELETE /me/profile-picture/` | `IsPlatformUser` | `PATCH`: `{ full_name?, phone? }` | Platform user profile | `/platform/settings` |
| `[EXISTING]` | `GET` | `/api/v1/platform-owner/me/permissions/` | `IsPlatformUser` | — | `{ permissions, user_id, email, full_name, platform_roles, profile_picture? }` | Platform RBAC Guard |
| `[EXISTING]` | `POST` | `/api/v1/platform-owner/password/change/` & `/reset/request\|confirm/` | Auth / Public | Password payloads | `{}` | Platform Auth |
| `[NEW]` | `GET` | `/api/v1/platform-owner/dashboard/overview/` | `platform.dashboard:view` | `?from_date=&to_date=&compare=1` | `{ kpis, comparison, tenant_growth, subscription_distribution, revenue_series, recent_activity }` | `/platform/dashboard`, `/platform/analytics` |
| `[NEW]` | `GET` | `/api/v1/platform-owner/system-health/` | `platform.dashboard:view` | `?refresh=1` | `{ degraded, degraded_reason, grafana_url, metrics, top_tenants_by_errors, cache_ttl_seconds }` (fixed PromQL allowlist, 30s cache) | `/platform/system-health` |
| `[EXISTING]` | `GET` | `/api/v1/platform-owner/tenants/` & `/tenants/counts/` | `platform.tenants:view` | `?cursor=&page_size=&search=&status=&plan=&ordering=` | Paginated tenants + `{ total, active, trial, suspended, cancelled, inactive }` | `/platform/tenants` |
| `[NEW]` | `GET` | `/api/v1/platform-owner/tenants/<uuid:id>/` | `platform.tenants:view` | — | Full tenant detail (domains, subscriptions, usage metrics, admins, recent audit events) | `/platform/tenants/[tenantId]` |
| `[FIX]` | `PATCH` | `/api/v1/platform-owner/tenants/<uuid:id>/` | `platform.tenants:edit` | Full whitelisted config fields (incl. `timezone`, `currency`, `custom_domain_enabled`, `landing_page_enabled`, limits) | Updated tenant | `/platform/tenants/[tenantId]` |
| `[NEW]` | `POST` | `/api/v1/platform-owner/tenants/<uuid:id>/suspend\|activate/` | `platform.tenants:edit` | `{ reason? }` | Updated tenant + audit entry | `/platform/tenants/[tenantId]` |
| `[EXISTING]` | `GET` / `PATCH` | `/api/v1/platform-owner/tenants/<uuid:id>/features/` | `platform.tenants:view/edit` | `{ features, platform_flags? }` | `{ features, platform_flags }` | `/platform/tenants/[tenantId]`, `/platform/feature-management` |
| `[EXISTING]` | `POST` / `DELETE` | `/api/v1/platform-owner/tenants/<uuid:id>/logo/` | `platform.tenants:edit` | Multipart `file` | `{ logo: AssetSummary }` | Tenant detail |
| `[NEW]` | `GET` / `POST` / `DELETE` | `/api/v1/platform-owner/tenants/<uuid:id>/domains/` (+ `/verify/`) | `platform.domain:view/edit` | `{ domain }` | Tenant domains CRUD + Traefik sync | `/platform/tenants/[tenantId]` |
| `[EXISTING]` | `GET` / `POST` / `DELETE` | `/api/v1/platform-owner/tenant-invitations/` (+ `/validate\|accept\|resend/`) | `platform.tenants:view/edit` / Public | `{ company_name, owner_email, subdomain, plan, max_users, max_branches, max_roles, feature_keys? }` | Tenant invitations | `/platform/tenants` |
| `[FIX]` | `GET` / `POST` / `PATCH` | `/api/v1/platform-owner/features/` & `/<slug:key>/` | `platform.features:view/edit` | `{ key, name, description, parent_key, scope, sort_order, is_enabled?, dependencies?, default_config? }` | Feature registry definitions + plan availability & tenant override counts | `/platform/features`, `/platform/feature-management` |
| `[NEW]` | `POST` | `/api/v1/platform-owner/features/bulk/` & `GET /<slug:key>/usage/` | `platform.features:edit/view` | Bulk toggle/plan assignment | Affected counts, tenant usage list, change history | `/platform/feature-management` |
| `[NEW]` | `GET` / `POST` / `PATCH` | `/api/v1/platform-owner/subscriptions/` & `/<uuid:pk>/` | `platform.subscriptions:view/edit` | Filter `?status=&package=&search=`; `PATCH`: `{ status?, package_slug?, current_period_end?, trial_ends_at? }` | Paginated cross-tenant subscriptions | `/platform/subscriptions` |
| `[EXISTING]` | `GET` / `POST` / `PATCH` / `DELETE` | `/api/v1/platform-owner/users/` (+ `/<id>/roles\|deactivate\|reactivate/`) & `/invitations/` | `platform.platform_users:view/edit` | User & invite payloads | Platform team directory | `/platform/users` |
| `[NEW]` | `GET` / `POST` / `PATCH` / `DELETE` | `/api/v1/platform-owner/roles/` (+ `/<id>/permissions/` & `/modules/`) | `platform.platform_users:view/edit` | Role CRUD + module permission matrix | Platform RBAC roles & modules | `/platform/roles`, `/platform/permissions` |
| `[NEW]` | `GET` | `/api/v1/platform-owner/audit-logs/` & `/<uuid:pk>/` | `platform.audit_logs:view` | `?cursor=&page_size=&action=&actor=&tenant=&from_date=&to_date=&search=` | Paginated audit log records w/ structured metadata | `/platform/audit-logs` |
| `[FIX]` | `GET` / `PATCH` | `/api/v1/platform-owner/settings/` | `platform.settings:view/edit` | Timezone, language, currency, conversion rates, `enable_custom_domains`, branding colors | Platform settings singleton | `/platform/settings` |
| `[NEW]` | `GET` / `PATCH` | `/api/v1/platform-owner/inquiries/` & `/<uuid:pk>/` | `platform.tenants:view/edit` | `{ status }` | Contact / Enterprise sales leads | `/platform/integrations` |

---

## 5. Billing, Plans, Gateways & Platform Coupons (`lib/api/modules/subscriptions.api.ts`, `payments.api.ts`)

| Status | Method | Endpoint | Schema | Auth / Perm | Params / Body | Response `data` | Frontend Module |
|---|---|---|---|---|---|---|---|
| `[EXISTING]` | `GET` | `/api/v1/billing/public/packages/` | public | Public (30m cache) | — | `{ items: PublicPackage[] }` | `/pricing`, `/register` |
| `[EXISTING]` | `GET` / `POST` / `PATCH` / `DELETE` | `/api/v1/billing/products/` & `/<uuid:pk>/` | public | `platform.billing:view/edit` | SoftwareProduct CRUD | `{ items: SoftwareProduct[] }` | `/platform/plans` |
| `[FIX]` | `GET` / `POST` / `PATCH` / `DELETE` | `/api/v1/billing/packages/` & `/<uuid:pk>/` & `/<uuid:pk>/features/` | public | `platform.packages:view/edit` | Package CRUD + `PUT { feature_ids }` (fixes 500 `status_code=` & soft-delete 409) | Package + `package_features`, `role_limits` | `/platform/plans`, `/platform/feature-management` |
| `[EXISTING]` | `GET` / `POST` / `PATCH` / `DELETE` | `/api/v1/billing/gateways/` & `/<slug:slug>/` | public | `platform.billing:view/edit` | PaymentGateway CRUD | Gateway configs (credentials write-only) | `/platform/integrations` |
| `[NEW]` | `GET` / `POST` / `PATCH` / `DELETE` | `/api/v1/billing/platform-coupons/` & `/<uuid:pk>/` | public | `platform.billing:view/edit` | `{ code, discount_type, discount_value, max_uses, valid_from?, valid_to?, is_active }` | SaaS subscription coupons | `/platform/coupons` |
| `[EXISTING]` | `GET` / `PATCH` | `/api/v1/billing/subscription/invoices/` (+ `/<id>/` & `/<id>/pdf/`) | public | `platform.billing:view/edit` | `?page=&page_size=&status=&gateway_slug=&search=&from_date=&to_date=&ordering=` | `{ stats, items, pagination }` / binary PDF | `/platform/billing`, `/platform/payments` |
| `[EXISTING]` | `GET` | `/api/v1/billing/subscription/summary/` | tenant | Tenant Admin | — | `{ subscriptions, effective_limits, total_paid, currency, status, is_trial }` | `/dashboard/subscription` |
| `[FIX]` | `POST` | `/api/v1/billing/subscription/initiate-change/` | tenant | Tenant Admin | `{ package_slug, billing_cycle?, coupon_code? }` (blocks non-self-service Enterprise bypass) | `{ gateway_url, tran_id, invoice_id, status }` | `/dashboard/subscription` |
| `[EXISTING]` | `GET` | `/api/v1/billing/subscription/invoices/` & `/<id>/pdf/` | tenant | Tenant Admin | `?download=1` on PDF | Tenant invoices / binary PDF | `/dashboard/subscription` |
| `[FIX]` | `GET` / `POST` | `/api/v1/billing/subscription/{success,fail,cancel,ipn}/` | public | Public (Gateway) | `tran_id`, `val_id`, `status` | `303` redirect to tenant `/dashboard/subscription?payment=...` for browsers; JSON for IPN/API | Payment callback |
| `[EXISTING]` | `GET` / `POST` / `DELETE` | `/api/v1/billing/payments/gateways/` & `/<slug:slug>/` | tenant | `IsRoleAdmin` | `{ credentials, is_sandbox, is_active }` | Tenant gateway configs | `/dashboard/payments` |

---

## 6. Inventory, Catalog, Warehouses, Branches, Procurement, Labels & POS (`products.api.ts`, `inventory.api.ts`, `pos.api.ts`, `analytics.api.ts`)

| Status | Method | Endpoint | Auth / Perm | Highlights | Frontend Module |
|---|---|---|---|---|---|
| `[EXISTING]` | `CRUD` | `/api/v1/branches/` (+ `/summary/`, `/<id>/assign-manager/`, `/public/`, `/public/minimal/`) | `branches:view/edit` / Public | Branch management, plan `max_branches` check, manager assignment | `/dashboard/branches`, Storefront |
| `[EXISTING]` | `CRUD` | `/api/v1/inventory/categories/`, `/sub-categories/`, `/brands/`, `/units/`, `/warranties/`, `/variant-attributes/` | `products:view/edit` | Complete catalog taxonomy CRUD | `/dashboard/categories`, `/brands`, `/attributes` |
| `[FIX]` | `CRUD` | `/api/v1/inventory/products/` (+ `/<id>/`, `/images/upload/`, `/expired/`, `/low-stock/`) | `products:view/edit` / `inventory:view` | Cursor-paginated, search, filters, sorting, variants, image upload; adds `is_published`, `storefront_featured` | `/dashboard/products` |
| `[EXISTING]` | `CRUD` + Actions | `/api/v1/inventory/warehouses/` (+ `/<id>/assign-manager/`), `/suppliers/`, `/stock-levels/`, `/stock-adjustments/`, `/stock-transfers/` (`?action=approve\|partial_approve\|reject\|ship\|receive`), `/stock-requests/` (`?action=approve\|reject\|fulfil`), `/stock-movements/`, `/replenishment-options/` | `inventory` / `warehouses` / `stock_adjustment` / `stock_transfer` | Full multi-location stock ledger, transfers, requests, replenishment | `/dashboard/inventory`, `/warehouses` |
| `[EXISTING]` | `CRUD` + Actions | `/api/v1/inventory/purchase-orders/` (`?action=send\|cancel`), `POST /api/v1/inventory/goods-receipts/` | `inventory:view/edit` | Procurement lifecycle + atomic warehouse stock increment | `/dashboard/procurement` |
| `[EXISTING]` | `CRUD` + Actions | `/api/v1/inventory/packages/`, `/label-presets/`, `/scan-profiles/`, `/labels/preview\|batch/`, `/barcodes/assign\|generate\|render\|resolve/`, `GET /api/v1/inventory/public/scan/<code>/` | `barcodes`/`qrcodes` / `products` / Public | Barcode & QR label studio + public QR scanner page | `/dashboard/labels`, `/scan/[code]` |
| `[EXISTING]` | `CRUD` + Actions | `/api/v1/inventory/customers/` (+ `/<id>/loyalty/`), `/promotions/`, `/coupons/` (+ `/validate/`), `/gift-vouchers/` (+ `/validate/`) | `customers` / `pos` | CRM, loyalty accounts, promotional campaigns, coupons & gift vouchers | `/dashboard/customers`, `/coupons`, `/discounts` |
| `[EXISTING]` | `GET` | `/api/v1/inventory/dashboard/{summary,low-stock,pending-actions,sales}/` | `dashboard:view` | KPIs, low-stock table, pending actions, 12-month sales trend & top products | `/dashboard/overview` |
| `[NEW]` | `GET` | `/api/v1/inventory/reports/{sales,products,inventory,customers,orders}/` | `dashboard:view` / report keys | Unified POS + E-commerce analytics w/ `?from=&to=&branch=&channel=&format=csv` | `/dashboard/reports`, `/dashboard/analytics` |
| `[EXISTING]` | `GET` / `POST` / `PATCH` | `/api/v1/pos/{products,products/category-counts,products/scan,payment-methods,config,customers,cart/validate,checkout,cash-register,cash-register/open,cash-register/movements,today-summary,orders,orders/<id>}/` | `pos:view/edit`, `pos_orders:view/edit` | Full Web POS terminal, split payments, idempotent checkout, register drawer, POS order cancel | `/dashboard/pos`, `/dashboard/orders` |
| `[FIX]` | `GET` / `PATCH` / `CRUD` | `/api/v1/configuration/pos/checkout/receipt/` (+ `/devices/`, `/<sale_id>/`, `/pdf\|html\|escpos/`) | `pos:view/edit` | Receipt field/output customization, branch printer devices (fixes branch scoping), PDF/HTML/ESC-POS outputs | `/dashboard/settings`, `/dashboard/pos` |

---

## 7. HRM (`lib/api/modules/hrm.api.ts`)

| Status | Method | Endpoint | Auth / Perm | Highlights | Frontend Module |
|---|---|---|---|---|---|
| `[FIX]` | `CRUD` + Actions | `/api/v1/hrm/{departments,designations,shifts,employees,leave-types,leaves,leave-balances,attendance,holidays,salary,payslips}/` | `departments`, `designations`, `shifts`, `employees`, `leaves`, `attendance`, `holidays`, `payroll` | Mounted on both `urls.py` & `public_urls.py`; fixes leave approval `approved_by` + `used_days` increment and partial salary `PATCH` | `/dashboard/hrm` |

---

## 8. E-Commerce Storefront & Admin (`lib/api/modules/storefront.api.ts`, `orders.api.ts`, `customers.api.ts`)

| Status | Method | Endpoint | Auth / Perm | Highlights | Frontend Module |
|---|---|---|---|---|---|
| `[FIX]` | `GET` | `/api/v1/ecommerce/storefront/config/` & `/home/` & `/themes/` | Public + storefront gate | Active theme, `published_config` (or `draft_config` when authorized preview), logo, favicon, navigation menus, shipping summary, home sections | Storefront Layout & Home |
| `[FIX]` | `GET` | `/api/v1/ecommerce/storefront/catalog/` & `/product/` & `/categories/` | Public + storefront gate | Adds cursor pagination, `brand`, `min_price`, `max_price`, `attribute`, `ordering`, product-by-`slug` or `id`, `related_products` | `/products`, `/products/[slug]` |
| `[NEW]` | `GET` | `/api/v1/ecommerce/storefront/pages/<slug:slug>/` & `/shipping-methods/` | Public + storefront gate | Custom storefront CMS pages & delivery/pickup methods | `/pages/[slug]`, `/checkout` |
| `[FIX]` | `GET` / `POST` / `PATCH` / `DELETE` | `/api/v1/ecommerce/storefront/cart/` (+ `POST /cart/coupon/`, `PUT /cart/sync/`) | Guest or Customer | Adds line quantity update (`PATCH`), line/cart removal (`DELETE`), coupon application, and offline PWA batch sync reconciliation | `CartDrawer`, `/cart`, PWA sync |
| `[FIX]` | `POST` | `/api/v1/ecommerce/storefront/checkout/` | Guest (if enabled) or Customer | Idempotent order creation with `shipping_method_id`, `coupon_code`, COD or SSLCommerz redirect URL | `/checkout` |
| `[FIX]` | `POST` / `GET` / `PATCH` | `/api/v1/ecommerce/storefront/auth/{register,login,logout}/`, `/me/`, `/password/{change,reset/request,reset/confirm}/` | Public / Customer | Merges guest cart on login/register; profile edit & password recovery | `/account/*` |
| `[NEW]` | `CRUD` | `/api/v1/ecommerce/storefront/addresses/` & `/<uuid:pk>/` | Customer | Wires existing `CustomerAddress` model for saved addresses | `/account/addresses`, `/checkout` |
| `[FIX]` | `GET` | `/api/v1/ecommerce/storefront/orders/`, `/order/` (`?id=&token=`), `/order/<uuid:id>/invoice/pdf/` | Customer or Tracking Token | Order history, real-time tracking timeline, ReportLab PDF invoice | `/account/orders`, `/store/order` |
| `[FIX]` | `GET` / `POST` / `DELETE` | `/api/v1/ecommerce/storefront/wishlist/` & `POST /reviews/` | Customer | Adds wishlist item removal (`DELETE`), enforces `reviews_enabled` | `/account/wishlist`, PDP |
| `[FIX]` | `GET` / `POST` | `/api/v1/ecommerce/payments/{success,fail,cancel,ipn}/` | Public (public schema) | Validates SSLCommerz `val_id` server-side & issues `303` browser redirect to `/store/order?id=...&token=...&payment=...` | Storefront checkout return |
| `[FIX]` | `GET` / `PATCH` / `POST` / `PUT` / `DELETE` | `/api/v1/ecommerce/admin/storefront/` (+ `/favicon/`, `/media/`, `/publish/`, `/reset-draft/`) | `storefront:view/edit` | Theme selection, draft/published config JSON, media/favicon uploads | `/dashboard/storefront*` |
| `[NEW]` | `CRUD` | `/api/v1/ecommerce/admin/pages/`, `/navigation/`, `/shipping-methods/` | `storefront:view/edit` | CMS pages, header/footer menus, shipping/pickup methods | `/dashboard/storefront/pages`, `/navigation`, `/shipping` |
| `[FIX]` | `GET` / `PATCH` | `/api/v1/ecommerce/admin/products/`, `/orders/` (+ `GET/PATCH /orders/<id>/`, `/orders/<id>/invoice/pdf/`), `/customers/`, `/carts/`, `/wishlists/`, `/reviews/` | `ecommerce_*:view/edit` | Adds admin order detail `GET` (lines + events + payment), PDF invoice, fixes branch-scoping bug on storefront accounts | `/dashboard/orders`, `/dashboard/customers`, `/dashboard/products` |

---

## 9. Real-Time WebSockets, Notifications & Web Push (`lib/api/modules/notifications.api.ts`, `lib/realtime/ws-client.ts`)

| Status | Protocol / Method | Endpoint | Auth / Scope | Payload / Events | Frontend Module |
|---|---|---|---|---|---|
| `[NEW]` | `WSS` | `/ws/tenant/` | Tenant `httpOnly` cookie | `order.created`, `order.updated`, `inventory.low_stock`, `payment.updated`, `dashboard.metric`, `announcement` | Tenant Dashboard Shell |
| `[NEW]` | `WSS` | `/ws/platform/` | Platform `httpOnly` cookie | `tenant.registered`, `subscription.updated`, `payment.received`, `system.alert` | Platform Admin Shell |
| `[NEW]` | `GET` / `POST` | `/api/v1/notifications/` (+ `/<uuid:pk>/read/`, `/read-all/`) | Tenant or Platform Auth | Cursor-paginated persistent notifications + `unread_count` | Notification Center & Bell |
| `[NEW]` | `GET` / `POST` / `DELETE` | `/api/v1/notifications/push/{vapid-key,subscribe,unsubscribe}/` | Tenant, Platform, or Customer | `{ endpoint, keys: { p256dh, auth }, user_agent? }` | PWA Web Push Manager |
