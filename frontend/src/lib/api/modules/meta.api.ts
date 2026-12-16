"use client";

import { apiRequest } from "@/lib/api/client";
import { API } from "@/lib/api/endpoints";

export type MetaSocialChannelSlug =
  | "facebook_page"
  | "instagram"
  | "threads"
  | "whatsapp";

export type MetaInboxChannel =
  | "facebook_messenger"
  | "instagram_dm"
  | "whatsapp";

export interface MetaStudioOverview {
  entitled_channels: MetaSocialChannelSlug[];
  channels: Record<
    string,
    {
      slug: MetaSocialChannelSlug;
      entitled: boolean;
      connected: boolean;
      can_edit: boolean;
      profile_snapshot: Record<string, unknown> | null;
      show_storefront_widget: boolean;
    }
  >;
  unread_inbox_count: number;
  scheduled_posts_count: number;
  active_auto_reply_rules: number;
  is_read_only: boolean;
}

export interface FacebookLivePreview {
  connected: boolean;
  oauth_available: boolean;
  connection_mode?: string;
  webhook_subscribed?: boolean;
  synced_at?: string;
  profile: {
    id: string;
    name: string;
    username: string;
    category: string;
    about: string;
    description: string;
    website: string;
    phone: string;
    emails: string[];
    fan_count: number;
    followers_count: number;
    link: string;
    verification_status: string;
    location: Record<string, unknown>;
    picture_url: string;
    cover_url: string;
  } | null;
  posts: Array<{
    id: string;
    message: string;
    created_time: string;
    full_picture: string;
    permalink_url: string;
    shares_count: number;
    reactions_count: number;
    comments_count: number;
  }>;
  insights: {
    followers_count?: number;
    fan_count?: number;
    reach_28d?: number;
    engagements_28d?: number;
    page_views_28d?: number;
  };
  scheduled_count: number;
  unread_messages: number;
  storefront_widget: {
    show_storefront_widget: boolean;
    storefront_cta_label: string;
  };
}

export interface InstagramLivePreview {
  connected: boolean;
  oauth_available: boolean;
  connection_mode?: string;
  synced_at?: string;
  profile: {
    id: string;
    username: string;
    name: string;
    biography: string;
    website: string;
    profile_picture_url: string;
    followers_count: number;
    follows_count: number;
    media_count: number;
    link: string;
  } | null;
  media: Array<{
    id: string;
    caption: string;
    media_type: string;
    media_url: string;
    thumbnail_url: string;
    permalink: string;
    timestamp: string;
    like_count: number;
    comments_count: number;
  }>;
  insights: {
    followers_count?: number;
    follows_count?: number;
    media_count?: number;
    reach_28d?: number;
    impressions_28d?: number;
    profile_views_28d?: number;
  };
  scheduled_count: number;
  unread_messages: number;
  storefront_widget: {
    show_storefront_widget: boolean;
    storefront_cta_label: string;
  };
}

export interface ThreadsLivePreview {
  connected: boolean;
  oauth_available: boolean;
  connection_mode?: string;
  synced_at?: string;
  profile: {
    id: string;
    username: string;
    name: string;
    threads_biography: string;
    threads_profile_picture_url: string;
    is_verified: boolean;
    link: string;
  } | null;
  threads: Array<{
    id: string;
    text: string;
    media_type: string;
    media_url: string;
    permalink: string;
    timestamp: string;
    username: string;
  }>;
  insights: {
    followers_count?: number;
    views?: number;
    likes?: number;
    replies?: number;
    reposts?: number;
  };
  scheduled_count: number;
  storefront_widget: {
    show_storefront_widget: boolean;
    storefront_cta_label: string;
  };
}

export interface WhatsAppLivePreview {
  connected: boolean;
  oauth_available: boolean;
  connection_mode?: string;
  synced_at?: string;
  profile: {
    phone_number_id: string;
    waba_id: string;
    verified_name: string;
    display_phone_number: string;
    quality_rating: string;
    messaging_limit_tier: string;
    about: string;
    description: string;
    address: string;
    email: string;
    vertical: string;
    websites: string[];
    profile_picture_url: string;
    wa_me_url: string;
  } | null;
  templates_count: number;
  approved_templates_count: number;
  unread_messages: number;
  notifications: {
    enable_order_notifications: boolean;
    order_confirmed_template: string;
    order_shipped_template: string;
  };
  storefront_widget: {
    show_storefront_widget: boolean;
    storefront_cta_label: string;
    storefront_prefill_message: string;
  };
}

export interface MetaSocialPostRecord {
  id: string;
  batch_id: string | null;
  channel: "facebook_page" | "instagram" | "threads";
  media_type: string;
  status: string;
  message: string;
  link_url: string;
  media_urls: string[];
  product_id: string | null;
  scheduled_for: string | null;
  external_post_id: string;
  permalink_url: string;
  published_at: string | null;
  error_message: string;
  created_at: string;
}

export interface MetaCommentRecord {
  id: string;
  author_name: string;
  message: string;
  created_time: string;
  like_count?: number;
  is_hidden?: boolean;
  replies: Array<{
    id: string;
    author_name: string;
    message: string;
    created_time: string;
    like_count?: number;
  }>;
}

export interface MetaInboxThreadRecord {
  id: string;
  channel: MetaInboxChannel;
  external_user_id: string;
  sender_name: string;
  sender_handle: string;
  sender_avatar: string;
  last_message_preview: string;
  last_message_at: string | null;
  unread_count: number;
  status: "open" | "resolved";
  customer_id: string | null;
  created_at: string;
}

export interface MetaInboxMessageRecord {
  id: string;
  thread_id: string;
  external_mid: string;
  direction: "inbound" | "outbound" | "auto_reply" | "template";
  message_type: string;
  text: string;
  attachments: Array<Record<string, unknown>>;
  delivery_status: string;
  sent_at: string;
}

export interface MetaAutoReplyRuleRecord {
  id: string;
  channels: MetaInboxChannel[];
  rule_type: "welcome" | "keyword" | "away";
  name: string;
  is_active: boolean;
  keywords: string[];
  match_mode: "contains" | "exact";
  reply_text: string;
  linked_product_id: string | null;
  schedule_start_time: string | null;
  schedule_end_time: string | null;
  priority: number;
  trigger_count: number;
}

export interface WhatsAppTemplateRecord {
  id: string;
  external_template_id: string;
  name: string;
  language: string;
  category: string;
  status: string;
  components: Array<Record<string, unknown>>;
  last_synced_at: string | null;
}

export interface WhatsAppCampaignRecord {
  id: string;
  name: string;
  template_id: string;
  template_name: string;
  status: string;
  target_filter: Record<string, unknown>;
  body_variables: string[];
  total_recipients: number;
  sent_count: number;
  failed_count: number;
  completed_at: string | null;
  created_at: string;
}

const BASE = API.integrations.metaStudio;

export const metaApi = {
  getOverview: () =>
    apiRequest<MetaStudioOverview>(`${BASE}/overview`, { realm: "tenant" }),

  startOAuth: (channel: MetaSocialChannelSlug) =>
    apiRequest<{ auth_url: string }>(`${BASE}/${channel}/oauth/start`, {
      realm: "tenant",
    }),

  listOAuthAccounts: (channel: MetaSocialChannelSlug, handoff: string) =>
    apiRequest<{ items: Array<Record<string, unknown>> }>(
      `${BASE}/${channel}/oauth/accounts`,
      { query: { handoff }, realm: "tenant" }
    ),

  connectChannel: (channel: MetaSocialChannelSlug, body: Record<string, unknown>) =>
    apiRequest<{ profile: Record<string, unknown> }>(`${BASE}/${channel}/connect`, {
      method: "POST",
      body,
      realm: "tenant",
    }),

  disconnectChannel: (channel: MetaSocialChannelSlug) =>
    apiRequest<{ disconnected: boolean }>(`${BASE}/${channel}/disconnect`, {
      method: "POST",
      body: {},
      realm: "tenant",
    }),

  getPreview: <T = Record<string, unknown>>(
    channel: MetaSocialChannelSlug,
    refresh = false
  ) =>
    apiRequest<T>(`${BASE}/${channel}/preview`, {
      query: refresh ? { refresh: 1 } : undefined,
      realm: "tenant",
    }),

  updateProfile: <T = Record<string, unknown>>(
    channel: MetaSocialChannelSlug,
    body: Record<string, unknown>
  ) =>
    apiRequest<T>(`${BASE}/${channel}/profile`, {
      method: "PATCH",
      body,
      realm: "tenant",
    }),

  getProductShareDefaults: (productId: string) =>
    apiRequest<{
      product_id: string;
      name: string;
      price: string;
      currency: string;
      caption: string;
      link_url: string;
      image_url: string;
    }>(`${BASE}/product-share/${productId}`, { realm: "tenant" }),

  listPosts: (params?: { channel?: string; status?: string }) =>
    apiRequest<{ items: MetaSocialPostRecord[] }>(`${BASE}/posts`, {
      query: params,
      realm: "tenant",
    }),

  createPost: (body: {
    channels: Array<"facebook_page" | "instagram" | "threads">;
    message?: string;
    link_url?: string;
    image_url?: string;
    media_urls?: string[];
    media_type?: string;
    product_id?: string | null;
    scheduled_for?: string | null;
  }) =>
    apiRequest<{ items: MetaSocialPostRecord[] }>(`${BASE}/posts`, {
      method: "POST",
      body,
      realm: "tenant",
    }),

  editPost: (postId: string, body: { message?: string; scheduled_for?: string }) =>
    apiRequest<Record<string, unknown>>(
      `${BASE}/posts/${encodeURIComponent(postId)}`,
      { method: "PATCH", body, realm: "tenant" }
    ),

  deletePost: (postId: string) =>
    apiRequest<Record<string, unknown>>(
      `${BASE}/posts/${encodeURIComponent(postId)}`,
      { method: "DELETE", realm: "tenant" }
    ),

  publishScheduledNow: (id: string) =>
    apiRequest<MetaSocialPostRecord>(`${BASE}/scheduled/${id}/publish-now`, {
      method: "POST",
      body: {},
      realm: "tenant",
    }),

  listComments: (channel: "facebook_page" | "instagram" | "threads", postId: string) =>
    apiRequest<{ items: MetaCommentRecord[] }>(
      `${BASE}/${channel}/posts/${encodeURIComponent(postId)}/comments`,
      { realm: "tenant" }
    ),

  replyComment: (
    channel: "facebook_page" | "instagram" | "threads",
    commentId: string,
    message: string
  ) =>
    apiRequest<Record<string, unknown>>(
      `${BASE}/${channel}/comments/${encodeURIComponent(commentId)}/reply`,
      { method: "POST", body: { message }, realm: "tenant" }
    ),

  toggleCommentHidden: (
    channel: "facebook_page" | "instagram" | "threads",
    commentId: string,
    isHidden: boolean
  ) =>
    apiRequest<Record<string, unknown>>(
      `${BASE}/${channel}/comments/${encodeURIComponent(commentId)}`,
      { method: "PATCH", body: { is_hidden: isHidden }, realm: "tenant" }
    ),

  deleteComment: (
    channel: "facebook_page" | "instagram" | "threads",
    commentId: string
  ) =>
    apiRequest<Record<string, unknown>>(
      `${BASE}/${channel}/comments/${encodeURIComponent(commentId)}`,
      { method: "DELETE", realm: "tenant" }
    ),

  listInboxThreads: (params?: { channel?: string; status?: string; search?: string }) =>
    apiRequest<{ items: MetaInboxThreadRecord[] }>(`${BASE}/inbox/threads`, {
      query: params,
      realm: "tenant",
    }),

  updateInboxThread: (id: string, body: { status: "open" | "resolved" }) =>
    apiRequest<MetaInboxThreadRecord>(`${BASE}/inbox/threads/${id}`, {
      method: "PATCH",
      body,
      realm: "tenant",
    }),

  listInboxMessages: (threadId: string) =>
    apiRequest<{ thread: MetaInboxThreadRecord; items: MetaInboxMessageRecord[] }>(
      `${BASE}/inbox/threads/${threadId}/messages`,
      { realm: "tenant" }
    ),

  sendInboxReply: (threadId: string, text: string) =>
    apiRequest<MetaInboxMessageRecord>(`${BASE}/inbox/threads/${threadId}/messages`, {
      method: "POST",
      body: { text },
      realm: "tenant",
    }),

  listAutoReplies: () =>
    apiRequest<{ items: MetaAutoReplyRuleRecord[] }>(`${BASE}/auto-replies`, {
      realm: "tenant",
    }),

  createAutoReply: (body: Record<string, unknown>) =>
    apiRequest<MetaAutoReplyRuleRecord>(`${BASE}/auto-replies`, {
      method: "POST",
      body,
      realm: "tenant",
    }),

  updateAutoReply: (id: string, body: Record<string, unknown>) =>
    apiRequest<MetaAutoReplyRuleRecord>(`${BASE}/auto-replies/${id}`, {
      method: "PATCH",
      body,
      realm: "tenant",
    }),

  deleteAutoReply: (id: string) =>
    apiRequest<Record<string, unknown>>(`${BASE}/auto-replies/${id}`, {
      method: "DELETE",
      realm: "tenant",
    }),

  listWhatsAppTemplates: () =>
    apiRequest<{ items: WhatsAppTemplateRecord[] }>(`${BASE}/whatsapp/templates`, {
      realm: "tenant",
    }),

  syncWhatsAppTemplates: () =>
    apiRequest<{ items: WhatsAppTemplateRecord[] }>(`${BASE}/whatsapp/templates/sync`, {
      method: "POST",
      body: {},
      realm: "tenant",
    }),

  createWhatsAppTemplate: (body: {
    name: string;
    category: string;
    language: string;
    body_text: string;
    header_text?: string;
    footer_text?: string;
  }) =>
    apiRequest<WhatsAppTemplateRecord>(`${BASE}/whatsapp/templates`, {
      method: "POST",
      body,
      realm: "tenant",
    }),

  listWhatsAppCampaigns: () =>
    apiRequest<{ items: WhatsAppCampaignRecord[] }>(`${BASE}/whatsapp/campaigns`, {
      realm: "tenant",
    }),

  createWhatsAppCampaign: (body: {
    name: string;
    template_id: string;
    phones?: string | string[];
    body_variables?: string[];
  }) =>
    apiRequest<WhatsAppCampaignRecord>(`${BASE}/whatsapp/campaigns`, {
      method: "POST",
      body,
      realm: "tenant",
    }),

  sendWhatsAppCampaign: (id: string) =>
    apiRequest<WhatsAppCampaignRecord>(`${BASE}/whatsapp/campaigns/${id}/send`, {
      method: "POST",
      body: {},
      realm: "tenant",
    }),
};
