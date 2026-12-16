import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import {
  FacebookPageLivePreview,
  InstagramLivePreviewCard,
  ThreadsLivePreviewCard,
  WhatsAppLivePreviewCard,
} from "@/components/meta/meta-live-previews";
import { MetaSocialDock } from "@/components/storefront/meta-social-dock";
import type {
  FacebookLivePreview,
  InstagramLivePreview,
  ThreadsLivePreview,
  WhatsAppLivePreview,
} from "@/lib/api/modules/meta.api";

describe("Meta Live Preview components", () => {
  it("renders FacebookPageLivePreview with cover, profile details, and live posts", () => {
    const onSelectPostComments = vi.fn();
    const preview: FacebookLivePreview = {
      connected: true,
      oauth_available: true,
      profile: {
        id: "page-1",
        name: "FreshMart Official",
        username: "freshmart",
        category: "Supermarket",
        about: "Organic produce delivered in 60 minutes.",
        description: "",
        website: "https://freshmart.example",
        phone: "+8801711000111",
        emails: ["hello@freshmart.example"],
        fan_count: 1450,
        followers_count: 2300,
        link: "https://facebook.com/freshmart",
        verification_status: "blue_verified",
        location: {},
        picture_url: "https://cdn.example/fb-avatar.jpg",
        cover_url: "https://cdn.example/fb-cover.jpg",
      },
      posts: [
        {
          id: "post-1",
          message: "Weekend Mango Festival is live!",
          created_time: "2026-12-14T10:00:00Z",
          full_picture: "",
          permalink_url: "https://facebook.com/freshmart/posts/1",
          shares_count: 12,
          reactions_count: 85,
          comments_count: 9,
        },
      ],
      insights: { followers_count: 2300, reach_28d: 12400 },
      scheduled_count: 1,
      unread_messages: 3,
      storefront_widget: { show_storefront_widget: true, storefront_cta_label: "Message us" },
    };

    render(
      <FacebookPageLivePreview
        preview={preview}
        onOpenComments={onSelectPostComments}
      />
    );

    expect(screen.getByTestId("facebook-page-live-preview")).toBeTruthy();
    expect(screen.getAllByText("FreshMart Official").length).toBeGreaterThan(0);
    expect(screen.getByText("Weekend Mango Festival is live!")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: /moderate comments/i }));
    expect(onSelectPostComments).toHaveBeenCalledWith("post-1");
  });

  it("renders InstagramLivePreviewCard with 3-column grid", () => {
    const preview: InstagramLivePreview = {
      connected: true,
      oauth_available: true,
      profile: {
        id: "ig-1",
        username: "freshmart_ig",
        name: "FreshMart",
        biography: "Farm to table groceries",
        website: "https://freshmart.example",
        profile_picture_url: "",
        followers_count: 5400,
        follows_count: 120,
        media_count: 42,
        link: "https://instagram.com/freshmart_ig",
      },
      media: [
        {
          id: "m-1",
          caption: "Fresh strawberries",
          media_type: "IMAGE",
          media_url: "https://cdn.example/strawberries.jpg",
          thumbnail_url: "",
          permalink: "https://instagram.com/p/1",
          timestamp: "2026-12-14T10:00:00Z",
          like_count: 140,
          comments_count: 15,
        },
      ],
      insights: { reach_28d: 9000 },
      scheduled_count: 0,
      unread_messages: 0,
      storefront_widget: { show_storefront_widget: false, storefront_cta_label: "Follow" },
    };

    render(<InstagramLivePreviewCard preview={preview} />);
    expect(screen.getByTestId("instagram-live-preview")).toBeTruthy();
    expect(screen.getByText("@freshmart_ig")).toBeTruthy();
    expect(screen.getByText("Farm to table groceries")).toBeTruthy();
  });

  it("renders ThreadsLivePreviewCard with profile and thread stream", () => {
    const preview: ThreadsLivePreview = {
      connected: true,
      oauth_available: true,
      profile: {
        id: "th-1",
        username: "freshmart_th",
        name: "FreshMart Threads",
        threads_biography: "Daily recipes & store updates",
        threads_profile_picture_url: "",
        is_verified: true,
        link: "https://www.threads.net/@freshmart_th",
      },
      threads: [
        {
          id: "t-1",
          text: "Just restocked cold-pressed olive oil!",
          media_type: "TEXT",
          media_url: "",
          permalink: "https://www.threads.net/@freshmart_th/post/1",
          timestamp: "2026-12-14T10:00:00Z",
          username: "freshmart_th",
        },
      ],
      insights: { followers_count: 680, views: 3200 },
      scheduled_count: 0,
      storefront_widget: { show_storefront_widget: false, storefront_cta_label: "Follow" },
    };

    render(<ThreadsLivePreviewCard preview={preview} />);
    expect(screen.getByTestId("threads-live-preview")).toBeTruthy();
    expect(screen.getByText("Just restocked cold-pressed olive oil!")).toBeTruthy();
  });

  it("renders WhatsAppLivePreviewCard with verified business profile & greeting bubble", () => {
    const preview: WhatsAppLivePreview = {
      connected: true,
      oauth_available: true,
      profile: {
        phone_number_id: "wa-1",
        waba_id: "waba-1",
        verified_name: "FreshMart Support",
        display_phone_number: "+880 1711-000111",
        quality_rating: "GREEN",
        messaging_limit_tier: "TIER_1K",
        about: "Fast replies 9am-9pm",
        description: "Order help & same-day delivery updates.",
        address: "Dhaka, Bangladesh",
        email: "support@freshmart.example",
        vertical: "RETAIL",
        websites: ["https://freshmart.example"],
        profile_picture_url: "",
        wa_me_url: "https://wa.me/8801711000111",
      },
      templates_count: 4,
      approved_templates_count: 3,
      unread_messages: 2,
      notifications: {
        enable_order_notifications: true,
        order_confirmed_template: "order_confirmation",
        order_shipped_template: "order_shipped",
      },
      storefront_widget: {
        show_storefront_widget: true,
        storefront_cta_label: "Chat on WhatsApp",
        storefront_prefill_message: "Hi FreshMart, need help with my order!",
      },
    };

    render(<WhatsAppLivePreviewCard preview={preview} />);
    expect(screen.getByTestId("whatsapp-live-preview")).toBeTruthy();
    expect(screen.getAllByText("FreshMart Support").length).toBeGreaterThan(0);
    expect(screen.getByText(/Order Confirmation \(order_confirmation\)/i)).toBeTruthy();
    expect(screen.getByText(/Courier Dispatched \(order_shipped\)/i)).toBeTruthy();
  });
});

describe("MetaSocialDock storefront widget", () => {
  it("renders nothing when disabled or empty", () => {
    const { container } = render(<MetaSocialDock dock={{ enabled: false, items: [] }} />);
    expect(container.firstChild).toBeNull();
  });

  it("renders a single direct link CTA when exactly 1 channel is active", () => {
    render(
      <MetaSocialDock
        dock={{
          enabled: true,
          items: [
            {
              channel: "whatsapp",
              label: "Chat on WhatsApp",
              url: "https://wa.me/8801711000111",
            },
          ],
        }}
      />
    );
    const link = screen.getByRole("link", { name: "Chat on WhatsApp" });
    expect(link.getAttribute("href")).toBe("https://wa.me/8801711000111");
  });

  it("renders an expandable dock when 2+ channels are active", () => {
    render(
      <MetaSocialDock
        dock={{
          enabled: true,
          items: [
            {
              channel: "whatsapp",
              label: "Chat on WhatsApp",
              url: "https://wa.me/8801711000111",
              handle: "+8801711000111",
            },
            {
              channel: "instagram",
              label: "Follow on Instagram",
              url: "https://instagram.com/freshmart",
              handle: "@freshmart",
            },
          ],
        }}
      />
    );
    const toggle = screen.getByRole("button", { name: /open social channels/i });
    expect(screen.queryByRole("dialog")).toBeNull();
    fireEvent.click(toggle);
    expect(screen.getByRole("dialog", { name: /connect with us/i })).toBeTruthy();
    expect(screen.getByText("Chat on WhatsApp")).toBeTruthy();
    expect(screen.getByText("Follow on Instagram")).toBeTruthy();
  });
});
