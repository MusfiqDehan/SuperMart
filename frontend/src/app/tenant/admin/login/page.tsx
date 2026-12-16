"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { SuperMartLogo } from "@/components/brand/supermart-logo";
import { authApi } from "@/lib/api/modules/auth.api";
import { tenantsApi } from "@/lib/api/modules/tenants.api";
import { apiRequest } from "@/lib/api/client";
import { API } from "@/lib/api/endpoints";
import { ApiError } from "@/lib/api/errors";
import { resolveWorkspaceHomeRoute } from "@/lib/auth/workspace-landing";
import { queryKeys } from "@/lib/api/query-keys";
import { GoogleOAuthButton } from "@/components/integrations/google-oauth-button";
import { MetaOAuthButton } from "@/components/integrations/meta-oauth-button";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ThemeToggle } from "@/components/ui/theme-toggle";

export default function TenantStaffLoginPage() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const { data: resolvedTenant } = useQuery({
    queryKey: ["tenancy", "public", "resolve"],
    queryFn: () => apiRequest<Record<string, unknown>>(API.tenancy.resolve, { realm: "public" }),
    retry: false,
  });

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    try {
      await authApi.tenantLogin({
        email,
        password,
        domain: window.location.hostname,
      });
      await queryClient.invalidateQueries();
      let landing = "/dashboard/overview";
      try {
        const access = await queryClient.fetchQuery({
          queryKey: queryKeys.tenant.accessMe,
          queryFn: () => tenantsApi.getAccessMe(),
        });
        landing = resolveWorkspaceHomeRoute(access);
      } catch {
        // Fall back to /dashboard which resolves RBAC landing on mount
        landing = "/dashboard";
      }
      toast.success("Signed in to store workspace.");
      router.push(landing);
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Invalid store credentials.");
    } finally {
      setSubmitting(false);
    }
  }

  const tenantName =
    typeof resolvedTenant?.name === "string" && resolvedTenant.name.trim()
      ? resolvedTenant.name.trim()
      : "SuperMart";
  const tenantLogoUrl =
    resolvedTenant?.company_logo &&
    typeof resolvedTenant.company_logo === "object" &&
    "url" in resolvedTenant.company_logo &&
    typeof (resolvedTenant.company_logo as { url?: unknown }).url === "string"
      ? String((resolvedTenant.company_logo as { url: string }).url)
      : null;

  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-background px-4 py-12">
      <div className="absolute right-6 top-6">
        <ThemeToggle />
      </div>

      <div className="w-full max-w-md rounded-2xl border border-border bg-card p-8 shadow-sm">
        <div className="flex items-center gap-3">
          <SuperMartLogo
            name={tenantName}
            subtitle="Staff Workspace & POS"
            logoUrl={tenantLogoUrl}
            size="md"
          />
        </div>
        <div className="mt-4">
          <h1 className="font-heading text-xl font-bold text-foreground">Store Staff Sign In</h1>
          <p className="text-xs text-muted-foreground">
            Sign in to access {tenantName}&apos;s dashboard &amp; POS
          </p>
        </div>

        <form onSubmit={onSubmit} className="mt-6 space-y-4">
          <div className="space-y-1.5">
            <Label htmlFor="t-email">Email</Label>
            <Input
              id="t-email"
              type="email"
              required
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="staff@yourstore.com"
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="t-password">Password</Label>
            <Input
              id="t-password"
              type="password"
              required
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
            />
          </div>
          <Button type="submit" disabled={submitting} className="w-full">
            {submitting ? "Signing in..." : "Sign In to Store Dashboard"}
          </Button>
        </form>

        {Boolean(resolvedTenant?.google_staff_oauth_enabled) ||
        Boolean(resolvedTenant?.meta_staff_oauth_enabled) ? (
          <div className="mt-4 space-y-2.5">
            <div className="relative flex items-center justify-center text-[11px] text-muted-foreground">
              <span className="w-full border-t border-border" />
              <span className="bg-card px-2 uppercase">or</span>
              <span className="w-full border-t border-border" />
            </div>
            {Boolean(resolvedTenant?.google_staff_oauth_enabled) ? (
              <GoogleOAuthButton portal="tenant_staff" nextPath="/dashboard/overview" />
            ) : null}
            {Boolean(resolvedTenant?.meta_staff_oauth_enabled) ? (
              <MetaOAuthButton portal="tenant_staff" nextPath="/dashboard/overview" />
            ) : null}
          </div>
        ) : null}

        <div className="mt-6 flex items-center justify-between border-t border-border pt-4 text-xs text-muted-foreground">
          <Link href="/" className="hover:text-foreground hover:underline">
            ← Visit Storefront
          </Link>
          <Link href="/account/login" className="text-primary hover:underline">
            Customer Account →
          </Link>
        </div>
      </div>
    </div>
  );
}
