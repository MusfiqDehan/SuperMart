"use client";

import { useEffect, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import {
  ArrowDown,
  ArrowUp,
  Monitor,
  RotateCcw,
  Save,
  Smartphone,
  Tablet,
  UploadCloud,
} from "lucide-react";
import { storefrontApi } from "@/lib/api/modules/storefront.api";
import { queryKeys } from "@/lib/api/query-keys";
import { ApiError } from "@/lib/api/errors";
import {
  normalizeStorefrontConfig,
  type StorefrontConfig,
  type ThemeKey,
} from "@/themes/schema";
import { THEME_REGISTRY } from "@/themes/registry";
import { PageHeader } from "@/components/dashboard/page-header";
import { TenantPermissionGate } from "@/components/dashboard/permission-gate";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import { Textarea } from "@/components/ui/textarea";

type ViewportMode = "desktop" | "tablet" | "mobile";

export default function VisualStorefrontBuilderPage() {
  const queryClient = useQueryClient();
  const iframeRef = useRef<HTMLIFrameElement | null>(null);
  const [viewport, setViewport] = useState<ViewportMode>("desktop");
  const [draft, setDraft] = useState<StorefrontConfig>(() => normalizeStorefrontConfig(null));

  const { data } = useQuery({
    queryKey: queryKeys.ecommerce.adminStorefront,
    queryFn: () => storefrontApi.getAdminStorefront(),
  });

  useEffect(() => {
    if (!data) return;
    const rawDraft =
      (data.draft_config as Record<string, unknown> | undefined) ??
      (data.published_config as Record<string, unknown> | undefined) ??
      data;
    setDraft(
      normalizeStorefrontConfig({
        ...data,
        published_config: rawDraft,
      })
    );
  }, [data]);

  // Stream live draft updates to preview iframe via postMessage
  useEffect(() => {
    const win = iframeRef.current?.contentWindow;
    if (!win) return;
    win.postMessage(
      { type: "SUPERMART_STOREFRONT_PREVIEW", config: draft },
      window.location.origin
    );
  }, [draft]);

  const saveDraftMut = useMutation({
    mutationFn: () =>
      storefrontApi.updateAdminStorefront({
        active_theme: draft.activeTheme,
        store_name: draft.storeName,
        tagline: draft.tagline,
        primary_color: draft.primaryColor,
        secondary_color: draft.secondaryColor,
        draft_config: draft,
      }),
    onSuccess: () => {
      toast.success("Storefront draft saved.");
      queryClient.invalidateQueries({ queryKey: queryKeys.ecommerce.adminStorefront });
    },
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "Could not save draft."),
  });

  const publishMut = useMutation({
    mutationFn: async () => {
      await storefrontApi.updateAdminStorefront({
        active_theme: draft.activeTheme,
        store_name: draft.storeName,
        tagline: draft.tagline,
        primary_color: draft.primaryColor,
        secondary_color: draft.secondaryColor,
        draft_config: draft,
      });
      return storefrontApi.publishStorefront();
    },
    onSuccess: () => {
      toast.success("Storefront published live to shoppers!");
      queryClient.invalidateQueries({ queryKey: queryKeys.ecommerce.adminStorefront });
    },
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "Publish failed."),
  });

  const resetMut = useMutation({
    mutationFn: () => storefrontApi.resetStorefrontDraft(),
    onSuccess: () => {
      toast.success("Draft reset to published configuration.");
      queryClient.invalidateQueries({ queryKey: queryKeys.ecommerce.adminStorefront });
    },
  });

  const moveSection = (index: number, delta: -1 | 1) => {
    setDraft((prev) => {
      const next = [...prev.sections];
      const target = index + delta;
      if (target < 0 || target >= next.length) return prev;
      [next[index], next[target]] = [next[target]!, next[index]!];
      return { ...prev, sections: next };
    });
  };

  const heroSection = draft.sections.find((s) => s.type === "hero");

  return (
    <TenantPermissionGate feature="storefront" level="edit">
      <div className="space-y-4">
        <PageHeader
          title="Visual Storefront Builder"
          description="Edit your theme, sections, and brand tokens with live Desktop, Tablet, and Mobile previews."
          actions={
            <div className="flex flex-wrap items-center gap-2">
              <div className="inline-flex rounded-lg border border-border bg-card p-0.5">
                {(
                  [
                    ["desktop", Monitor],
                    ["tablet", Tablet],
                    ["mobile", Smartphone],
                  ] as const
                ).map(([mode, Icon]) => (
                  <button
                    key={mode}
                    type="button"
                    onClick={() => setViewport(mode)}
                    aria-label={`${mode} preview`}
                    className={`rounded-md p-1.5 ${
                      viewport === mode
                        ? "bg-primary text-primary-foreground"
                        : "text-muted-foreground hover:text-foreground"
                    }`}
                  >
                    <Icon className="h-4 w-4" />
                  </button>
                ))}
              </div>
              <Button
                size="sm"
                variant="outline"
                onClick={() => resetMut.mutate()}
                disabled={resetMut.isPending}
                className="gap-1.5"
              >
                <RotateCcw className="h-3.5 w-3.5" /> Reset Draft
              </Button>
              <Button
                size="sm"
                variant="outline"
                onClick={() => saveDraftMut.mutate()}
                disabled={saveDraftMut.isPending}
                className="gap-1.5"
              >
                <Save className="h-3.5 w-3.5" /> Save Draft
              </Button>
              <Button
                size="sm"
                onClick={() => publishMut.mutate()}
                disabled={publishMut.isPending}
                className="gap-1.5"
              >
                <UploadCloud className="h-3.5 w-3.5" /> Publish Live
              </Button>
            </div>
          }
        />

        <div className="grid gap-4 lg:grid-cols-12">
          {/* Inspector Sidebar */}
          <div className="space-y-4 rounded-xl border border-border bg-card p-4 lg:col-span-4 max-h-[78vh] overflow-y-auto">
            <div className="space-y-2 border-b border-border pb-4">
              <Label htmlFor="vb-theme">Storefront Theme</Label>
              <Select
                id="vb-theme"
                value={draft.activeTheme}
                onChange={(e) =>
                  setDraft((prev) => ({
                    ...prev,
                    activeTheme: e.target.value as ThemeKey,
                  }))
                }
              >
                {Object.values(THEME_REGISTRY).map((t) => (
                  <option key={t.key} value={t.key}>
                    {t.name} ({t.category})
                  </option>
                ))}
              </Select>
            </div>

            <div className="space-y-3 border-b border-border pb-4">
              <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                Brand & Colors
              </p>
              <div className="space-y-1.5">
                <Label htmlFor="vb-name">Store Name</Label>
                <Input
                  id="vb-name"
                  value={draft.storeName}
                  onChange={(e) => setDraft((p) => ({ ...p, storeName: e.target.value }))}
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="vb-tag">Tagline</Label>
                <Input
                  id="vb-tag"
                  value={draft.tagline}
                  onChange={(e) => setDraft((p) => ({ ...p, tagline: e.target.value }))}
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div className="space-y-1">
                  <Label htmlFor="vb-primary">Primary Color</Label>
                  <div className="flex items-center gap-2">
                    <input
                      id="vb-primary"
                      type="color"
                      value={draft.primaryColor}
                      onChange={(e) => setDraft((p) => ({ ...p, primaryColor: e.target.value }))}
                      className="h-9 w-10 cursor-pointer rounded border border-border"
                    />
                    <span className="font-mono text-xs">{draft.primaryColor}</span>
                  </div>
                </div>
                <div className="space-y-1">
                  <Label htmlFor="vb-secondary">Secondary Color</Label>
                  <div className="flex items-center gap-2">
                    <input
                      id="vb-secondary"
                      type="color"
                      value={draft.secondaryColor}
                      onChange={(e) => setDraft((p) => ({ ...p, secondaryColor: e.target.value }))}
                      className="h-9 w-10 cursor-pointer rounded border border-border"
                    />
                    <span className="font-mono text-xs">{draft.secondaryColor}</span>
                  </div>
                </div>
              </div>
            </div>

            {heroSection ? (
              <div className="space-y-3 border-b border-border pb-4">
                <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                  Hero Content
                </p>
                <div className="space-y-1.5">
                  <Label htmlFor="vb-hero-t">Headline</Label>
                  <Input
                    id="vb-hero-t"
                    value={heroSection.title ?? ""}
                    onChange={(e) =>
                      setDraft((p) => ({
                        ...p,
                        sections: p.sections.map((s) =>
                          s.id === heroSection.id ? { ...s, title: e.target.value } : s
                        ),
                      }))
                    }
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="vb-hero-s">Subheadline</Label>
                  <Textarea
                    id="vb-hero-s"
                    rows={2}
                    value={heroSection.subtitle ?? ""}
                    onChange={(e) =>
                      setDraft((p) => ({
                        ...p,
                        sections: p.sections.map((s) =>
                          s.id === heroSection.id ? { ...s, subtitle: e.target.value } : s
                        ),
                      }))
                    }
                  />
                </div>
              </div>
            ) : null}

            <div className="space-y-2">
              <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                Homepage Sections (Order & Visibility)
              </p>
              {draft.sections.map((sec, idx) => (
                <div
                  key={sec.id}
                  className="flex items-center justify-between gap-2 rounded-lg border border-border bg-background px-3 py-2 text-xs"
                >
                  <div className="flex items-center gap-2">
                    <Switch
                      checked={sec.enabled}
                      onCheckedChange={(checked) =>
                        setDraft((p) => ({
                          ...p,
                          sections: p.sections.map((s) =>
                            s.id === sec.id ? { ...s, enabled: checked } : s
                          ),
                        }))
                      }
                    />
                    <span className="font-medium capitalize">
                      {sec.type.replace(/_/g, " ")}
                    </span>
                  </div>
                  <div className="flex items-center gap-1">
                    <button
                      type="button"
                      disabled={idx === 0}
                      onClick={() => moveSection(idx, -1)}
                      className="rounded p-1 text-muted-foreground hover:bg-surface-subtle disabled:opacity-30"
                      aria-label="Move section up"
                    >
                      <ArrowUp className="h-3.5 w-3.5" />
                    </button>
                    <button
                      type="button"
                      disabled={idx === draft.sections.length - 1}
                      onClick={() => moveSection(idx, 1)}
                      className="rounded p-1 text-muted-foreground hover:bg-surface-subtle disabled:opacity-30"
                      aria-label="Move section down"
                    >
                      <ArrowDown className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Live Preview Canvas */}
          <div className="flex items-start justify-center rounded-xl border border-border bg-surface-subtle p-4 lg:col-span-8">
            <iframe
              ref={iframeRef}
              src="/?preview=1"
              title="Live Storefront Preview"
              onLoad={() => {
                iframeRef.current?.contentWindow?.postMessage(
                  { type: "SUPERMART_STOREFRONT_PREVIEW", config: draft },
                  window.location.origin
                );
              }}
              className="h-[74vh] rounded-lg border border-border bg-background shadow-md transition-all duration-300"
              style={{
                width:
                  viewport === "mobile"
                    ? "390px"
                    : viewport === "tablet"
                    ? "820px"
                    : "100%",
              }}
            />
          </div>
        </div>
      </div>
    </TenantPermissionGate>
  );
}
