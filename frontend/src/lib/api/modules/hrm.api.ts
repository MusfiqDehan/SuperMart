"use client";

import { apiList, apiRequest } from "@/lib/api/client";
import { API } from "@/lib/api/endpoints";

export type HrmResourceKey = keyof typeof API.hrm;

export const hrmApi = {
  list: (resource: HrmResourceKey, params?: Record<string, string | number | undefined>) =>
    apiList<Record<string, unknown>>(API.hrm[resource], { query: params, realm: "tenant" }),
  create: (resource: HrmResourceKey, body: Record<string, unknown>) =>
    apiRequest<Record<string, unknown>>(API.hrm[resource], { method: "POST", body, realm: "tenant" }),
  update: (resource: HrmResourceKey, id: string, body: Record<string, unknown>) =>
    apiRequest<Record<string, unknown>>(`${API.hrm[resource]}/${id}`, {
      method: "PATCH",
      body,
      realm: "tenant",
    }),
  delete: (resource: HrmResourceKey, id: string) =>
    apiRequest<void>(`${API.hrm[resource]}/${id}`, { method: "DELETE", realm: "tenant" }),
  leaveAction: (id: string, action: "approve" | "reject" | "cancel", body?: Record<string, unknown>) =>
    apiRequest<Record<string, unknown>>(`${API.hrm.leaves}/${id}/${action}`, {
      method: "POST",
      body: body ?? {},
      realm: "tenant",
    }),
};
