"use client";

import { apiRequest } from "@/lib/api/client";
import { API } from "@/lib/api/endpoints";

export type PluginCategorySlug = "auth" | "email" | "payment" | "courier" | "social";

export type PluginSlug =
  | "google_oauth"
  | "meta_oauth"
  | "gmail_smtp"
  | "bkash_personal"
  | "bkash_merchant"
  | "sslcommerz"
  | "stripe"
  | "steadfast_courier"
  | "pathao_courier"
  | "meta_suite"
  | "facebook_page"
  | "instagram"
  | "threads"
  | "whatsapp";

export interface PluginCategory {
  slug: PluginCategorySlug;
  name: string;
}

export interface PluginFieldSpec {
  key: string;
  label: string;
  field_type: "text" | "password" | "email" | "boolean" | "number" | "select" | "textarea";
  secret: boolean;
  required: boolean;
  default?: unknown;
  placeholder?: string;
  help_text?: string;
  options?: Array<{ value: string; label: string }>;
}

export interface StoredIntegrationConfig {
  is_enabled: boolean;
  is_sandbox: boolean;
  public_config: Record<string, unknown>;
  configured_secret_fields: string[];
  masked_secrets: Record<string, string>;
  is_configured: boolean;
  qr_image?: { id: string; url: string; original_filename?: string } | null;
  webhook_url?: string;
  callback_url?: string;
  last_tested_at?: string | null;
  last_test_status?: "" | "success" | "error";
  last_test_message?: string;
}

export interface PluginMetadata {
  slug: PluginSlug;
  name: string;
  category: PluginCategorySlug;
  feature_key: string;
  parent_feature_key?: string;
  short_description: string;
  description: string;
  supports_platform_config: boolean;
  supports_tenant_config: boolean;
  supports_sandbox: boolean;
  supports_webhook: boolean;
  supports_qr_upload: boolean;
  sort_order: number;
  platform_fields: PluginFieldSpec[];
  tenant_fields: PluginFieldSpec[];
  setup_steps: string[];
}

export interface PlatformPluginSummary extends PluginMetadata {
  hub_globally_enabled: boolean;
  global_enabled: boolean;
  entitled_packages: string[];
  enabled_tenant_count: number;
  total_tenant_count: number;
  override_count: number;
  callback_url?: string;
  webhook_url?: string;
  platform_config: StoredIntegrationConfig | null;
}

export interface PlatformPluginPackageRow {
  id: string;
  slug: string;
  name: string;
  included: boolean;
  hub_included: boolean;
}

export interface PlatformPluginTenantRow {
  id: string;
  name: string;
  slug: string;
  status: string;
  plan_name: string;
  override: "inherit" | "enable" | "disable";
  effective_enabled: boolean;
}

export interface PlatformPluginDetail extends PluginMetadata {
  hub_globally_enabled: boolean;
  global_enabled: boolean;
  callback_url?: string;
  webhook_url?: string;
  data_deletion_url?: string;
  threads_callback_url?: string;
  meta_login_callback_url?: string;
  packages: PlatformPluginPackageRow[];
  tenants: PlatformPluginTenantRow[];
  platform_config: StoredIntegrationConfig | null;
}

export interface TenantPluginItem extends PluginMetadata {
  can_edit: boolean;
  platform_google_ready?: boolean;
  platform_meta_ready?: boolean;
  config: StoredIntegrationConfig;
}

export interface CourierShipmentRecord {
  id: string;
  order_id?: string;
  provider: "steadfast_courier" | "pathao_courier";
  consignment_id: string;
  tracking_code: string;
  merchant_order_id?: string;
  status: string;
  cod_amount: string;
  delivery_fee?: string | null;
  events: Array<{ status: string; note?: string; at?: string }>;
  last_synced_at?: string | null;
  created_at?: string;
}

export interface ManualPaymentRecord {
  id?: string;
  provider: string;
  receiver_number?: string;
  sender_number: string;
  trx_id: string;
  amount?: string;
  extra_charge_amount?: string;
  status: "pending_verification" | "approved" | "rejected";
  verified_at?: string | null;
  note?: string;
}

export interface IntegrationTestResult {
  ok: boolean;
  message: string;
  checked_at?: string;
  balance?: number | string;
  stores?: Array<{ store_id: string; store_name: string; store_address?: string }>;
}

export interface SteadFastFraudReportItem {
  name?: string;
  details?: string;
  created_at?: string;
}

export interface SteadFastFraudCheckResult {
  phone: string;
  provider: string;
  total_parcels: number;
  total_delivered: number;
  total_cancelled: number;
  success_ratio?: number | null;
  fraud_report_count: number;
  fraud_reports?: SteadFastFraudReportItem[];
  risk_level: "low" | "medium" | "high" | "no_history";
  risk_label: string;
  recommendation: string;
  local_history?: {
    total_orders?: number;
    fulfilled_orders?: number;
    cancelled_orders?: number;
    courier_delivered?: number;
    courier_cancelled?: number;
  };
  cached?: boolean;
  checked_at?: string;
}

export const ALL_PLUGIN_FEATURE_KEYS = [
  "integration_google_oauth",
  "integration_meta_oauth",
  "integration_gmail_smtp",
  "integration_bkash_personal",
  "integration_bkash_merchant",
  "integration_sslcommerz",
  "integration_stripe",
  "integration_steadfast",
  "integration_pathao",
  "integration_meta_suite",
  "integration_facebook_page",
  "integration_instagram",
  "integration_threads",
  "integration_whatsapp",
] as const;

export const integrationsApi = {
  // Platform Admin
  listPlatform: () =>
    apiRequest<{ categories: PluginCategory[]; items: PlatformPluginSummary[] }>(
      API.platform.integrations,
      { realm: "platform" }
    ),

  getPlatformDetail: (slug: string, search?: string) =>
    apiRequest<PlatformPluginDetail>(`${API.platform.integrations}/${slug}`, {
      query: search ? { search } : undefined,
      realm: "platform",
    }),

  updatePlatformAccess: (
    slug: string,
    body: {
      global_enabled?: boolean;
      package_ids?: string[];
      tenant_overrides?: Record<string, "inherit" | "enable" | "disable">;
      cascade_children?: boolean;
    }
  ) =>
    apiRequest<PlatformPluginDetail>(`${API.platform.integrations}/${slug}/access`, {
      method: "PATCH",
      body,
      realm: "platform",
    }),

  updatePlatformConfig: (
    slug: string,
    body: {
      is_enabled?: boolean;
      is_sandbox?: boolean;
      public_config?: Record<string, unknown>;
      secrets?: Record<string, string>;
      clear_secrets?: string[];
    }
  ) =>
    apiRequest<StoredIntegrationConfig>(`${API.platform.integrations}/${slug}/config`, {
      method: "PATCH",
      body,
      realm: "platform",
    }),

  testPlatformConfig: (slug: string, body?: Record<string, unknown>) =>
    apiRequest<IntegrationTestResult>(`${API.platform.integrations}/${slug}/test`, {
      method: "POST",
      body: body ?? {},
      realm: "platform",
    }),

  uploadPlatformBkashQr: (file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return apiRequest<{ qr_image: { id: string; url: string } }>(API.platform.bkashQr, {
      method: "POST",
      body: fd,
      isFormData: true,
      realm: "platform",
    });
  },

  deletePlatformBkashQr: () =>
    apiRequest<Record<string, unknown>>(API.platform.bkashQr, {
      method: "DELETE",
      realm: "platform",
    }),

  getPlatformAuthProviders: () =>
    apiRequest<{ google_oauth_enabled: boolean; meta_oauth_enabled?: boolean }>(
      API.platform.authProviders,
      { realm: "public" }
    ),

  // Tenant Admin
  listTenant: () =>
    apiRequest<{ categories: PluginCategory[]; items: TenantPluginItem[] }>(
      API.integrations.tenantList,
      { realm: "tenant" }
    ),

  getTenantDetail: (slug: string) =>
    apiRequest<TenantPluginItem>(`${API.integrations.tenantList}/${slug}`, {
      realm: "tenant",
    }),

  updateTenantConfig: (
    slug: string,
    body: {
      is_enabled?: boolean;
      is_sandbox?: boolean;
      public_config?: Record<string, unknown>;
      secrets?: Record<string, string>;
      clear_secrets?: string[];
    }
  ) =>
    apiRequest<StoredIntegrationConfig>(`${API.integrations.tenantList}/${slug}`, {
      method: "PATCH",
      body,
      realm: "tenant",
    }),

  testTenantConfig: (slug: string, body?: Record<string, unknown>) =>
    apiRequest<IntegrationTestResult>(`${API.integrations.tenantList}/${slug}/test`, {
      method: "POST",
      body: body ?? {},
      realm: "tenant",
    }),

  uploadBkashQr: (file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return apiRequest<{ qr_image: { id: string; url: string } }>(API.integrations.bkashQr, {
      method: "POST",
      body: fd,
      realm: "tenant",
    });
  },

  deleteBkashQr: () =>
    apiRequest<Record<string, unknown>>(API.integrations.bkashQr, {
      method: "DELETE",
      realm: "tenant",
    }),

  // Courier Fulfillment
  getPathaoLocations: (
    type: "stores" | "cities" | "zones" | "areas",
    params?: { city_id?: number | string; zone_id?: number | string }
  ) =>
    apiRequest<{ items: Array<Record<string, unknown>> }>(API.integrations.pathaoLocations, {
      query: { type, ...params },
      realm: "tenant",
    }),

  calculatePathaoPrice: (body: {
    store_id?: number | string;
    recipient_city: number;
    recipient_zone: number;
    item_type?: number;
    delivery_type?: number;
    item_weight?: number;
  }) =>
    apiRequest<Record<string, unknown>>(API.integrations.pathaoPrice, {
      method: "POST",
      body,
      realm: "tenant",
    }),

  dispatchCourier: (
    provider: "steadfast_courier" | "pathao_courier",
    orderId: string,
    body: Record<string, unknown>
  ) =>
    apiRequest<CourierShipmentRecord>(
      `${API.integrations.couriers}/${provider}/orders/${orderId}/dispatch`,
      {
        method: "POST",
        body,
        realm: "tenant",
      }
    ),

  syncShipment: (shipmentId: string) =>
    apiRequest<CourierShipmentRecord>(
      `${API.integrations.couriers}/shipments/${shipmentId}/sync`,
      {
        method: "POST",
        body: {},
        realm: "tenant",
      }
    ),

  checkSteadFastFraud: (phone: string, refresh = false) =>
    apiRequest<SteadFastFraudCheckResult>(API.integrations.steadfastFraudCheck, {
      query: { phone: phone.trim(), refresh: refresh ? 1 : undefined },
      realm: "tenant",
    }),
};
