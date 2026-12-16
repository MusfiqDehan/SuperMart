"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { SuperMartMark } from "@/components/brand/supermart-logo";
import { authApi } from "@/lib/api/modules/auth.api";
import { integrationsApi } from "@/lib/api/modules/integrations.api";
import { queryKeys } from "@/lib/api/query-keys";
import { ApiError } from "@/lib/api/errors";
import { GoogleOAuthButton } from "@/components/integrations/google-oauth-button";
import { MetaOAuthButton } from "@/components/integrations/meta-oauth-button";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ThemeToggle } from "@/components/ui/theme-toggle";

export default function PlatformLoginPage() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const { data: providers } = useQuery({
    queryKey: queryKeys.platform.authProviders,
    queryFn: () => integrationsApi.getPlatformAuthProviders(),
    retry: false,
  });

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    try {
      await authApi.platformLogin({ email, password });
      await queryClient.invalidateQueries();
      toast.success("Welcome back to SuperMart Platform Admin.");
      router.push("/platform/dashboard");
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Invalid platform credentials.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-background px-4 py-12">
      <div className="absolute right-6 top-6">
        <ThemeToggle />
      </div>

      <div className="w-full max-w-md rounded-2xl border border-border bg-card p-8 shadow-sm">
        <div className="flex items-center gap-3">
          <SuperMartMark size="lg" title="SuperMart Platform" />
          <div>
            <h1 className="font-heading text-xl font-bold text-foreground">
              Platform Administration
            </h1>
            <p className="text-xs text-muted-foreground">
              Global SuperMart SaaS Control Plane
            </p>
          </div>
        </div>

        <form onSubmit={onSubmit} className="mt-6 space-y-4">
          <div className="space-y-1.5">
            <Label htmlFor="platform-email">Administrator Email</Label>
            <Input
              id="platform-email"
              type="email"
              required
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="admin@supermart.musfiqdehan.com"
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="platform-password">Password</Label>
            <Input
              id="platform-password"
              type="password"
              required
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
            />
          </div>
          <Button type="submit" disabled={submitting} className="w-full">
            {submitting ? "Authenticating..." : "Sign In to Control Plane"}
          </Button>
        </form>

        {providers?.google_oauth_enabled || providers?.meta_oauth_enabled ? (
          <div className="mt-4 space-y-2.5">
            <div className="relative flex items-center justify-center text-[11px] text-muted-foreground">
              <span className="w-full border-t border-border" />
              <span className="bg-card px-2 uppercase">or</span>
              <span className="w-full border-t border-border" />
            </div>
            {providers?.google_oauth_enabled ? (
              <GoogleOAuthButton portal="platform" nextPath="/platform/dashboard" />
            ) : null}
            {providers?.meta_oauth_enabled ? (
              <MetaOAuthButton portal="platform" nextPath="/platform/dashboard" />
            ) : null}
          </div>
        ) : null}

        <div className="mt-6 border-t border-border pt-4 text-center text-xs text-muted-foreground">
          <Link href="/" className="hover:text-foreground hover:underline">
            ← Return to SuperMart website
          </Link>
        </div>
      </div>
    </div>
  );
}
