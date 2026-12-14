"use client";

import { apiRequest } from "@/lib/api/client";
import { API } from "@/lib/api/endpoints";

export interface TenantLoginResponse {
  user: {
    id: string;
    email: string;
    full_name: string;
    is_tenant_admin?: boolean;
  };
  tenant?: {
    id: string;
    name: string;
    slug: string;
    subdomain?: string;
  };
  redirect_url?: string;
  handoff_code?: string;
  tenant_domain?: string;
}

export interface PlatformLoginResponse {
  user: {
    id: string;
    email: string;
    full_name: string;
    platform_roles?: string[];
  };
}

export const authApi = {
  tenantLogin: (payload: {
    email: string;
    password: string;
    subdomain?: string;
    domain?: string;
  }) =>
    apiRequest<TenantLoginResponse>(API.tenancy.login, {
      method: "POST",
      body: payload,
      realm: "tenant",
    }),

  tenantLogout: () =>
    apiRequest<void>(API.tenancy.logout, {
      method: "POST",
      body: {},
      realm: "tenant",
    }),

  tenantRegister: (payload: Record<string, unknown>) =>
    apiRequest<Record<string, unknown>>(API.tenancy.register, {
      method: "POST",
      body: payload,
      realm: "public",
    }),

  tenantPasswordResetRequest: (email: string) =>
    apiRequest<Record<string, unknown>>(API.tenancy.passwordResetRequest, {
      method: "POST",
      body: { email },
      realm: "public",
    }),

  tenantPasswordResetConfirm: (payload: {
    token: string;
    password: string;
    confirm_password?: string;
  }) =>
    apiRequest<Record<string, unknown>>(API.tenancy.passwordResetConfirm, {
      method: "POST",
      body: payload,
      realm: "public",
    }),

  tenantPasswordSetup: (payload: {
    token: string;
    password: string;
    confirm_password?: string;
  }) =>
    apiRequest<Record<string, unknown>>(API.tenancy.passwordSetup, {
      method: "POST",
      body: payload,
      realm: "public",
    }),

  validateToken: (token: string) =>
    apiRequest<Record<string, unknown>>(API.tenancy.validateToken, {
      method: "POST",
      body: { token },
      realm: "public",
    }),

  validateTenantInvite: (token: string) =>
    apiRequest<Record<string, unknown>>(API.tenancy.inviteValidate, {
      method: "POST",
      body: { token },
      realm: "public",
    }),

  acceptTenantInvite: (payload: {
    token: string;
    full_name?: string;
    password: string;
  }) =>
    apiRequest<Record<string, unknown>>(API.tenancy.inviteAccept, {
      method: "POST",
      body: payload,
      realm: "public",
    }),

  platformLogin: (payload: { email: string; password: string }) =>
    apiRequest<PlatformLoginResponse>(API.platform.login, {
      method: "POST",
      body: payload,
      realm: "platform",
    }),

  platformLogout: () =>
    apiRequest<void>(API.platform.logout, {
      method: "POST",
      body: {},
      realm: "platform",
    }),

  platformPasswordResetRequest: (email: string) =>
    apiRequest<Record<string, unknown>>(API.platform.passwordResetRequest, {
      method: "POST",
      body: { email },
      realm: "public",
    }),

  platformPasswordResetConfirm: (payload: { token: string; password: string }) =>
    apiRequest<Record<string, unknown>>(API.platform.passwordResetConfirm, {
      method: "POST",
      body: payload,
      realm: "public",
    }),

  submitContactInquiry: (payload: {
    name: string;
    email: string;
    company?: string;
    phone?: string;
    plan_interest?: string;
    message: string;
  }) =>
    apiRequest<Record<string, unknown>>(API.tenancy.contact, {
      method: "POST",
      body: payload,
      realm: "public",
    }),
};
