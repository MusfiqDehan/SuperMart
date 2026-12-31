"use client";

import { apiList, apiRequest } from "@/lib/api/client";
import { API } from "@/lib/api/endpoints";
import type { TenantAccessState } from "@/lib/permissions/rbac";
import type { TenantAppReleases } from "@/lib/seo/branding-metadata";

export interface TenantDomainRecord {
  id: string;
  domain: string;
  is_primary: boolean;
  is_custom: boolean;
  verification_token?: string;
  verification_status: "pending" | "verified" | "failed";
  verified_at?: string | null;
  dns_instructions?: {
    txt_record_host: string;
    txt_record_value: string;
    cname_target: string;
  };
}

export interface TenantBrandingRecord {
  id: string;
  name: string;
  slug: string;
  company_logo?: {
    id?: string;
    url?: string;
    original_filename?: string;
  } | null;
  primary_color: string;
  secondary_color: string;
  uses_platform_branding: boolean;
  platform_primary_color: string;
  platform_secondary_color: string;
  app_releases?: TenantAppReleases;
}

export interface SubdomainCheckResult {
  subdomain: string;
  valid: boolean;
  available: boolean;
  full_domain: string;
  reason?: string;
}

export interface PublicPlatformBranding {
  primary_color: string;
  secondary_color: string;
  default_currency?: string;
}

export const tenantsApi = {
  getAccessMe: () => apiRequest<TenantAccessState>(API.access.me, { realm: "tenant" }),
  getNavigation: () =>
    apiRequest<{ items?: Array<Record<string, unknown>> } | Array<Record<string, unknown>>>(
      API.access.navigation,
      { realm: "tenant" }
    ),
  getMe: () => apiRequest<Record<string, unknown>>(API.tenancy.me, { realm: "tenant" }),
  updateMe: (body: Record<string, unknown>) =>
    apiRequest<Record<string, unknown>>(API.tenancy.me, { method: "PATCH", body, realm: "tenant" }),
  changePassword: (body: { current_password: string; new_password: string }) =>
    apiRequest<Record<string, unknown>>(API.tenancy.passwordChange, {
      method: "POST",
      body,
      realm: "tenant",
    }),

  listUsers: (params?: Record<string, string | number | boolean | undefined>) =>
    apiList<Record<string, unknown>>(API.tenancy.users, { query: params, realm: "tenant" }),
  deactivateUser: (id: string) =>
    apiRequest<Record<string, unknown>>(`${API.tenancy.users}/${id}/deactivate`, {
      method: "POST",
      body: {},
      realm: "tenant",
    }),
  reactivateUser: (id: string) =>
    apiRequest<Record<string, unknown>>(`${API.tenancy.users}/${id}/reactivate`, {
      method: "POST",
      body: {},
      realm: "tenant",
    }),

  listInvitations: () =>
    apiList<Record<string, unknown>>(API.tenancy.invitations, { realm: "tenant" }),
  createInvitation: (body: { email: string; role_id?: string; full_name?: string }) =>
    apiRequest<Record<string, unknown>>(API.tenancy.invitations, {
      method: "POST",
      body,
      realm: "tenant",
    }),

  listFeatures: () =>
    apiList<Record<string, unknown>>(API.access.features, { realm: "tenant" }),
  listRoles: () => apiList<Record<string, unknown>>(API.access.roles, { realm: "tenant" }),
  createRole: (body: Record<string, unknown>) =>
    apiRequest<Record<string, unknown>>(API.access.roles, { method: "POST", body, realm: "tenant" }),
  updateRole: (id: string, body: Record<string, unknown>) =>
    apiRequest<Record<string, unknown>>(`${API.access.roles}/${id}`, {
      method: "PATCH",
      body,
      realm: "tenant",
    }),
  deleteRole: (id: string) =>
    apiRequest<void>(`${API.access.roles}/${id}`, { method: "DELETE", realm: "tenant" }),
  updateRolePermissions: (id: string, permissions: Array<Record<string, unknown>>) =>
    apiRequest<Record<string, unknown>>(`${API.access.roles}/${id}/permissions`, {
      method: "PUT",
      body: { permissions },
      realm: "tenant",
    }),
  assignUserRole: (body: { user_id: string; role_id: string }) =>
    apiRequest<Record<string, unknown>>(API.access.userRoles, {
      method: "POST",
      body,
      realm: "tenant",
    }),

  listDomains: () => apiList<TenantDomainRecord>(API.tenancy.domains, { realm: "tenant" }),
  addDomain: (domain: string) =>
    apiRequest<TenantDomainRecord>(API.tenancy.domains, {
      method: "POST",
      body: { domain },
      realm: "tenant",
    }),
  verifyDomain: (id: string) =>
    apiRequest<TenantDomainRecord>(`${API.tenancy.domains}/${id}/verify`, {
      method: "POST",
      body: {},
      realm: "tenant",
    }),
  setPrimaryDomain: (id: string) =>
    apiRequest<TenantDomainRecord>(`${API.tenancy.domains}/${id}/set-primary`, {
      method: "POST",
      body: {},
      realm: "tenant",
    }),
  deleteDomain: (id: string) =>
    apiRequest<void>(`${API.tenancy.domains}/${id}`, { method: "DELETE", realm: "tenant" }),

  getPublicBranding: () =>
    apiRequest<PublicPlatformBranding>(API.tenancy.publicBranding, { realm: "public" }),
  checkSubdomain: (subdomain: string, signal?: AbortSignal) =>
    apiRequest<SubdomainCheckResult>(API.tenancy.checkSubdomain, {
      query: { subdomain },
      realm: "public",
      signal,
    }),

  getBranding: () => apiRequest<TenantBrandingRecord>(API.tenancy.branding, { realm: "tenant" }),
  updateBranding: (body: {
    name?: string;
    primary_color?: string;
    secondary_color?: string;
    reset_colors?: boolean;
    app_releases?: TenantAppReleases;
  }) =>
    apiRequest<TenantBrandingRecord>(API.tenancy.branding, {
      method: "PATCH",
      body,
      realm: "tenant",
    }),
  uploadBrandingLogo: (file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return apiRequest<{ company_logo: TenantBrandingRecord["company_logo"] }>(
      API.tenancy.brandingLogo,
      {
        method: "PUT",
        body: fd,
        isFormData: true,
        realm: "tenant",
      }
    );
  },
  deleteBrandingLogo: () =>
    apiRequest<Record<string, unknown>>(API.tenancy.brandingLogo, {
      method: "DELETE",
      realm: "tenant",
    }),

  listBranches: () => apiList<Record<string, unknown>>(API.branches.root, { realm: "tenant" }),
  createBranch: (body: Record<string, unknown>) =>
    apiRequest<Record<string, unknown>>(API.branches.root, { method: "POST", body, realm: "tenant" }),
  updateBranch: (id: string, body: Record<string, unknown>) =>
    apiRequest<Record<string, unknown>>(`${API.branches.root}/${id}`, {
      method: "PATCH",
      body,
      realm: "tenant",
    }),
  deleteBranch: (id: string) =>
    apiRequest<void>(`${API.branches.root}/${id}`, { method: "DELETE", realm: "tenant" }),
};
