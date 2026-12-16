"use client";

import { apiDownloadBlob, apiList, apiRequest } from "@/lib/api/client";
import { API } from "@/lib/api/endpoints";
import type { PlatformAccessState } from "@/lib/permissions/rbac";

export interface PlatformDashboardOverview {
  tenants: {
    total: number;
    active: number;
    trial: number;
    suspended: number;
    pending: number;
    new_in_period: number;
  };
  subscriptions: {
    total: number;
    active: number;
    trial: number;
    cancelled: number;
    distribution: Array<{ package_name: string; count: number }>;
  };
  revenue: {
    mrr: number;
    period_revenue: number;
    total_transactions: number;
    currency: string;
  };
  growth: Array<{ date: string; tenants: number; revenue: number }>;
  recent_activity: Array<{
    id: string;
    action: string;
    actor_email?: string;
    target_type?: string;
    target_id?: string;
    created_at: string;
    metadata?: Record<string, unknown>;
  }>;
}

export interface PlatformTenantRecord {
  id: string;
  name: string;
  slug: string;
  code?: string;
  schema_name?: string;
  status: string;
  is_active: boolean;
  is_read_only?: boolean;
  email?: string;
  phone?: string;
  primary_domain?: string;
  domains?: Array<{
    id: string;
    domain: string;
    is_primary: boolean;
    is_custom?: boolean;
    verification_status?: string;
  }>;
  subscription?: {
    id: string;
    status: string;
    package_name?: string;
    billing_cycle?: string;
    current_period_end?: string;
  } | null;
  created_at: string;
}

export interface PlatformFeatureRecord {
  id: string;
  key: string;
  name: string;
  description?: string;
  category?: string;
  scope?: string;
  parent_key?: string | null;
  is_system: boolean;
  is_core_locked?: boolean;
  is_package_gated?: boolean;
  is_enabled: boolean;
  dependencies?: string[];
  default_config?: Record<string, unknown>;
  sort_order?: number;
  updated_at?: string;
  plans?: Array<{ id: string; name: string; slug: string }>;
  plan_slugs?: string[];
  override_count?: number;
}

export type TenantFeatureOverrideValue =
  | boolean
  | null
  | { enabled: boolean; force_enable?: boolean };

export interface TenantFeatureSnapshot {
  features: Record<string, TenantFeatureOverrideValue>;
  overrides: Record<string, TenantFeatureOverrideValue>;
  package_features: string[];
  effective_features: string[];
  globally_disabled_features: string[];
  plan?: string;
  platform_flags?: Record<string, boolean>;
}

export interface PlatformRoleRecord {
  id: string;
  name: string;
  slug: string;
  description?: string;
  is_system: boolean;
  color?: string;
  user_count: number;
  permissions: Array<{ id?: string; module_key: string; permission_level: string }>;
}

export interface PlatformCouponRecord {
  id: string;
  code: string;
  description?: string;
  discount_type: "percentage" | "fixed";
  discount_value: string | number;
  max_uses?: number | null;
  used_count: number;
  valid_from?: string | null;
  valid_to?: string | null;
  is_active: boolean;
}

export interface PlatformSystemHealthSnapshot {
  degraded: boolean;
  degraded_reason?: string;
  grafana_url?: string;
  cache_ttl_seconds?: number;
  metrics?: {
    uptime_percent?: number | null;
    requests_per_second?: number | null;
    error_rate_percent?: number | null;
    p95_latency_ms?: number | null;
    pos_checkout_p95_ms?: number | null;
    celery_queue_depth?: number | null;
    celery_workers_online?: number | null;
    db_connections_percent?: number | null;
    redis_memory_percent?: number | null;
    payment_success_ratio_24h_percent?: number | null;
    slo_error_budget_remaining_percent?: number | null;
  };
  top_tenants_by_errors?: Array<{
    tenant: string;
    error_rate_percent: number;
    requests_per_second: number;
  }>;
}

export const platformApi = {
  getMe: () => apiRequest<Record<string, unknown>>(API.platform.me, { realm: "platform" }),
  updateMe: (body: Record<string, unknown>) =>
    apiRequest<Record<string, unknown>>(API.platform.me, { method: "PATCH", body, realm: "platform" }),
  getPermissions: () =>
    apiRequest<PlatformAccessState>(API.platform.permissions, { realm: "platform" }),

  getDashboardOverview: (params?: { days?: number; from_date?: string; to_date?: string }) =>
    apiRequest<PlatformDashboardOverview>(API.platform.dashboard, {
      query: params,
      realm: "platform",
    }),
  getSystemHealth: (refresh?: boolean) =>
    apiRequest<PlatformSystemHealthSnapshot>(API.platform.systemHealth, {
      query: refresh ? { refresh: "1" } : undefined,
      realm: "platform",
    }),

  listTenants: (params?: Record<string, string | number | boolean | undefined>) =>
    apiList<PlatformTenantRecord>(API.platform.tenants, { query: params, realm: "platform" }),
  getTenant: (id: string) =>
    apiRequest<PlatformTenantRecord>(`${API.platform.tenants}/${id}`, { realm: "platform" }),
  createTenant: (body: Record<string, unknown>) =>
    apiRequest<PlatformTenantRecord>(API.platform.tenants, { method: "POST", body, realm: "platform" }),
  updateTenant: (id: string, body: Record<string, unknown>) =>
    apiRequest<PlatformTenantRecord>(`${API.platform.tenants}/${id}`, {
      method: "PATCH",
      body,
      realm: "platform",
    }),
  suspendTenant: (id: string, reason?: string) =>
    apiRequest<Record<string, unknown>>(`${API.platform.tenants}/${id}/suspend`, {
      method: "POST",
      body: { reason: reason ?? "" },
      realm: "platform",
    }),
  activateTenant: (id: string) =>
    apiRequest<Record<string, unknown>>(`${API.platform.tenants}/${id}/activate`, {
      method: "POST",
      body: {},
      realm: "platform",
    }),
  setTenantReadOnly: (id: string, isReadOnly: boolean) =>
    apiRequest<PlatformTenantRecord>(`${API.platform.tenants}/${id}/read-only`, {
      method: "POST",
      body: { is_read_only: isReadOnly },
      realm: "platform",
    }),
  getTenantCounts: () =>
    apiRequest<Record<string, number>>(API.platform.tenantCounts, { realm: "platform" }),

  listTenantDomains: (tenantId: string) =>
    apiList<Record<string, unknown>>(`${API.platform.tenants}/${tenantId}/domains`, {
      realm: "platform",
    }),
  addTenantDomain: (tenantId: string, body: { domain: string; is_custom?: boolean }) =>
    apiRequest<Record<string, unknown>>(`${API.platform.tenants}/${tenantId}/domains`, {
      method: "POST",
      body,
      realm: "platform",
    }),
  verifyTenantDomain: (tenantId: string, domainId: string) =>
    apiRequest<Record<string, unknown>>(
      `${API.platform.tenants}/${tenantId}/domains/${domainId}/verify`,
      { method: "POST", body: {}, realm: "platform" }
    ),
  deleteTenantDomain: (tenantId: string, domainId: string) =>
    apiRequest<void>(`${API.platform.tenants}/${tenantId}/domains/${domainId}`, {
      method: "DELETE",
      realm: "platform",
    }),

  getTenantFeatureSnapshot: (tenantId: string) =>
    apiRequest<TenantFeatureSnapshot>(`${API.platform.tenants}/${tenantId}/features`, {
      realm: "platform",
    }),
  patchTenantFeatureOverrides: (
    tenantId: string,
    features: Record<string, TenantFeatureOverrideValue>
  ) =>
    apiRequest<TenantFeatureSnapshot>(`${API.platform.tenants}/${tenantId}/features`, {
      method: "PATCH",
      body: { features },
      realm: "platform",
    }),

  listSubscriptions: (params?: Record<string, string | number | undefined>) =>
    apiList<Record<string, unknown>>(API.platform.subscriptions, {
      query: params,
      realm: "platform",
    }),
  updateSubscription: (subId: string, body: Record<string, unknown>) =>
    apiRequest<Record<string, unknown>>(`${API.platform.subscriptions}/${subId}`, {
      method: "PATCH",
      body,
      realm: "platform",
    }),

  listSubscriptionInvoices: (params?: Record<string, string | number | undefined>) =>
    apiRequest<{
      stats: {
        total_revenue: string | number;
        successful_payments: number;
        failed_payments: number;
        pending_payments: number;
        unique_paying_tenants: number;
      };
      items: Array<Record<string, unknown>>;
      pagination: {
        count: number;
        page: number;
        page_size: number;
        total_pages: number;
      };
    }>(API.billing.subscriptionInvoices, {
      query: params,
      realm: "platform",
    }),
  updateSubscriptionInvoice: (id: string, body: Record<string, unknown>) =>
    apiRequest<Record<string, unknown>>(`${API.billing.subscriptionInvoices}/${id}`, {
      method: "PATCH",
      body,
      realm: "platform",
    }),
  downloadSubscriptionInvoicePdf: (id: string, invoiceRef?: string) =>
    apiDownloadBlob(
      `${API.billing.subscriptionInvoices}/${id}/pdf`,
      undefined,
      `subscription-invoice-${invoiceRef || id}.pdf`
    ),

  listPackages: () => apiList<Record<string, unknown>>(API.billing.packages, { realm: "platform" }),
  createPackage: (body: Record<string, unknown>) =>
    apiRequest<Record<string, unknown>>(API.billing.packages, {
      method: "POST",
      body,
      realm: "platform",
    }),
  updatePackage: (id: string, body: Record<string, unknown>) =>
    apiRequest<Record<string, unknown>>(`${API.billing.packages}/${id}`, {
      method: "PATCH",
      body,
      realm: "platform",
    }),
  getPackageFeatures: (id: string) =>
    apiRequest<{ package_id: string; feature_ids: string[]; feature_keys: string[] }>(
      `${API.billing.packages}/${id}/features`,
      { realm: "platform" }
    ),
  updatePackageFeatures: (id: string, featureKeys: string[]) =>
    apiRequest<Record<string, unknown>>(`${API.billing.packages}/${id}/features`, {
      method: "PUT",
      body: { feature_keys: featureKeys },
      realm: "platform",
    }),

  listGateways: () => apiList<Record<string, unknown>>(API.billing.gateways, { realm: "platform" }),
  createGateway: (body: Record<string, unknown>) =>
    apiRequest<Record<string, unknown>>(API.billing.gateways, {
      method: "POST",
      body,
      realm: "platform",
    }),
  updateGateway: (id: string, body: Record<string, unknown>) =>
    apiRequest<Record<string, unknown>>(`${API.billing.gateways}/${id}`, {
      method: "PATCH",
      body,
      realm: "platform",
    }),

  listCoupons: () => apiList<PlatformCouponRecord>(API.billing.platformCoupons, { realm: "platform" }),
  createCoupon: (body: Record<string, unknown>) =>
    apiRequest<PlatformCouponRecord>(API.billing.platformCoupons, {
      method: "POST",
      body,
      realm: "platform",
    }),
  updateCoupon: (id: string, body: Record<string, unknown>) =>
    apiRequest<PlatformCouponRecord>(`${API.billing.platformCoupons}/${id}`, {
      method: "PATCH",
      body,
      realm: "platform",
    }),
  deleteCoupon: (id: string) =>
    apiRequest<void>(`${API.billing.platformCoupons}/${id}`, {
      method: "DELETE",
      realm: "platform",
    }),

  listFeatures: (params?: Record<string, string | undefined>) =>
    apiList<PlatformFeatureRecord>(API.platform.features, { query: params, realm: "platform" }),
  updateFeature: (featureKey: string, body: Record<string, unknown>) =>
    apiRequest<PlatformFeatureRecord>(`${API.platform.features}/${encodeURIComponent(featureKey)}`, {
      method: "PATCH",
      body,
      realm: "platform",
    }),
  bulkUpdateFeatures: (body: { keys: string[]; is_enabled: boolean }) =>
    apiRequest<{ updated_count: number }>(API.platform.featuresBulk, {
      method: "POST",
      body,
      realm: "platform",
    }),
  getFeatureUsage: (featureKey: string) =>
    apiRequest<{
      feature: PlatformFeatureRecord;
      plans: Array<{ id: string; slug: string; name: string }>;
      tenant_overrides: Array<{
        tenant_id: string;
        tenant_name: string;
        tenant_slug: string;
        plan: string;
        override: TenantFeatureOverrideValue;
      }>;
      history: Array<{
        id: string;
        action: string;
        actor_email?: string;
        created_at: string;
        metadata?: Record<string, unknown>;
      }>;
    }>(`${API.platform.features}/${encodeURIComponent(featureKey)}/usage`, {
      realm: "platform",
    }),

  listUsers: (params?: Record<string, string | number | boolean | undefined>) =>
    apiList<Record<string, unknown>>(API.platform.users, { query: params, realm: "platform" }),
  inviteUser: (body: { email: string; role_ids?: string[] }) =>
    apiRequest<Record<string, unknown>>(API.platform.invitations, {
      method: "POST",
      body,
      realm: "platform",
    }),
  listInvitations: () =>
    apiList<Record<string, unknown>>(API.platform.invitations, { realm: "platform" }),
  deactivateUser: (id: string) =>
    apiRequest<Record<string, unknown>>(`${API.platform.users}/${id}/deactivate`, {
      method: "POST",
      body: {},
      realm: "platform",
    }),
  reactivateUser: (id: string) =>
    apiRequest<Record<string, unknown>>(`${API.platform.users}/${id}/reactivate`, {
      method: "POST",
      body: {},
      realm: "platform",
    }),

  listModules: () =>
    apiList<{ key: string; name: string; group: string; description: string }>(
      API.platform.modules,
      { realm: "platform" }
    ),
  listRoles: () => apiList<PlatformRoleRecord>(API.platform.roles, { realm: "platform" }),
  createRole: (body: Record<string, unknown>) =>
    apiRequest<PlatformRoleRecord>(API.platform.roles, {
      method: "POST",
      body,
      realm: "platform",
    }),
  updateRole: (id: string, body: Record<string, unknown>) =>
    apiRequest<PlatformRoleRecord>(`${API.platform.roles}/${id}`, {
      method: "PATCH",
      body,
      realm: "platform",
    }),
  deleteRole: (id: string) =>
    apiRequest<void>(`${API.platform.roles}/${id}`, { method: "DELETE", realm: "platform" }),
  updateRolePermissions: (
    id: string,
    permissions: Array<{ module_key: string; permission_level: string }>
  ) =>
    apiRequest<Record<string, unknown>>(`${API.platform.roles}/${id}/permissions`, {
      method: "PUT",
      body: { permissions },
      realm: "platform",
    }),

  listAuditLogs: (params?: Record<string, string | number | undefined>) =>
    apiList<Record<string, unknown>>(API.platform.auditLogs, { query: params, realm: "platform" }),
  getSettings: () => apiRequest<Record<string, unknown>>(API.platform.settings, { realm: "platform" }),
  updateSettings: (body: Record<string, unknown>) =>
    apiRequest<Record<string, unknown>>(API.platform.settings, {
      method: "PATCH",
      body,
      realm: "platform",
    }),
  uploadSettingsFavicon: (file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return apiRequest<{ favicon: { id: string; url: string } | null }>(
      API.platform.settingsFavicon,
      { method: "PUT", body: fd, isFormData: true, realm: "platform" }
    );
  },
  deleteSettingsFavicon: () =>
    apiRequest<{ favicon: null }>(API.platform.settingsFavicon, {
      method: "DELETE",
      realm: "platform",
    }),
  uploadSettingsSocialCover: (file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return apiRequest<{ social_cover: { id: string; url: string } | null }>(
      API.platform.settingsSocialCover,
      { method: "PUT", body: fd, isFormData: true, realm: "platform" }
    );
  },
  deleteSettingsSocialCover: () =>
    apiRequest<{ social_cover: null }>(API.platform.settingsSocialCover, {
      method: "DELETE",
      realm: "platform",
    }),
  listInquiries: () =>
    apiList<Record<string, unknown>>(API.platform.inquiries, { realm: "platform" }),
};
