"use client";

import { apiList, apiRequest, type AuthRealm } from "@/lib/api/client";
import { API } from "@/lib/api/endpoints";

export interface NotificationRecord {
  id: string;
  event_type: string;
  title: string;
  body: string;
  severity: "info" | "success" | "warning" | "error";
  deep_link?: string;
  is_read: boolean;
  read_at?: string | null;
  created_at: string;
}

export const notificationsApi = {
  list: (realm: AuthRealm = "tenant") =>
    apiList<NotificationRecord>(API.notifications.list, { realm }),
  markRead: (id: string, realm: AuthRealm = "tenant") =>
    apiRequest<NotificationRecord>(`${API.notifications.list}/${id}/read`, {
      method: "POST",
      body: {},
      realm,
    }),
  markAllRead: (realm: AuthRealm = "tenant") =>
    apiRequest<{ updated: number }>(API.notifications.readAll, {
      method: "POST",
      body: {},
      realm,
    }),
};
