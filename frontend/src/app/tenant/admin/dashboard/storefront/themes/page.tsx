"use client";

import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Check, ExternalLink, Palette } from "lucide-react";
import { storefrontApi } from "@/lib/api/modules/storefront.api";
import { queryKeys } from "@/lib/api/query-keys";
import { THEME_REGISTRY } from "@/themes/registry";
import { normalizeStorefrontConfig, type ThemeKey } from "@/themes/schema";
import { PageHeader } from "@/components/dashboard/page-header";
import { TenantPermissionGate } from "@/components/dashboard/permission-gate";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

export default function StorefrontThemesGalleryPage() {
  const queryClient = useQueryClient();
  const { data } = useQuery({
    queryKey: queryKeys.ecommerce.adminStorefront,
    queryFn: () => storefrontApi.getAdminStorefront(),
  });

  const activeTheme = normalizeStorefrontConfig(data).activeTheme;

  const applyMut = useMutation({
    mutationFn: async (themeKey: ThemeKey) => {
      await storefrontApi.updateAdminStorefront({ active_theme: themeKey });
      return storefrontApi.publishStorefront();
    },
    onSuccess: (_, themeKey) => {
      toast.success(`Applied ${THEME_REGISTRY[themeKey].name} theme.`);
      queryClient.invalidateQueries({ queryKey: queryKeys.ecommerce.adminStorefront });
    },
  });

  return (
    <TenantPermissionGate feature="storefront" level="view">
      <div className="space-y-6">
        <PageHeader
          title="Storefront Themes"
          description="Choose from four distinct storefront layouts powered by your live inventory and cart."
          actions={
            <Link href="/dashboard/storefront">
              <Button variant="outline" size="sm" className="gap-1.5">
                <Palette className="h-3.5 w-3.5" /> Open Visual Builder
              </Button>
            </Link>
          }
        />

        <div className="grid gap-6 md:grid-cols-2">
          {Object.values(THEME_REGISTRY).map((theme) => {
            const isActive = activeTheme === theme.key;
            return (
              <Card key={theme.key} className={isActive ? "border-primary ring-1 ring-primary/30" : ""}>
                <CardHeader className="flex flex-row items-start justify-between">
                  <div>
                    <CardTitle>{theme.name}</CardTitle>
                    <p className="mt-1 text-xs text-muted-foreground">{theme.category}</p>
                  </div>
                  {isActive ? <Badge variant="success">Active</Badge> : null}
                </CardHeader>
                <CardContent className="space-y-4">
                  <p className="text-sm text-muted-foreground">{theme.description}</p>
                  <div className="flex items-center gap-2">
                    <Button
                      size="sm"
                      disabled={isActive || applyMut.isPending}
                      onClick={() => applyMut.mutate(theme.key)}
                      className="gap-1.5"
                    >
                      {isActive ? (
                        <>
                          <Check className="h-3.5 w-3.5" /> Applied
                        </>
                      ) : (
                        "Apply Theme"
                      )}
                    </Button>
                    <Link
                      href={`/?themePreview=${theme.key}`}
                      target="_blank"
                      rel="noopener noreferrer"
                    >
                      <Button size="sm" variant="outline" className="gap-1.5">
                        Preview <ExternalLink className="h-3.5 w-3.5" />
                      </Button>
                    </Link>
                  </div>
                </CardContent>
              </Card>
            );
          })}
        </div>
      </div>
    </TenantPermissionGate>
  );
}
