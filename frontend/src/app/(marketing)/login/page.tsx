"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { toast } from "sonner";
import { ArrowRight } from "lucide-react";
import { SuperMartMark } from "@/components/brand/supermart-logo";
import { sanitizeStorefrontHref } from "@/lib/security/sanitize-url";
import { authApi } from "@/lib/api/modules/auth.api";
import { ApiError } from "@/lib/api/errors";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

export default function ApexLoginPage() {
  const router = useRouter();
  const [subdomain, setSubdomain] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    try {
      const res = await authApi.tenantLogin({
        email,
        password,
        subdomain: subdomain.trim().toLowerCase(),
      });
      toast.success("Signed in. Opening your store dashboard...");

      if (res.handoff_code && res.tenant_domain) {
        const proto = window.location.protocol;
        const port = window.location.port ? `:${window.location.port}` : "";
        const hostHasPort = res.tenant_domain.includes(":");
        const targetHost = hostHasPort ? res.tenant_domain : `${res.tenant_domain}${port}`;
        window.location.href = `${proto}//${targetHost}/auth-handoff?code=${encodeURIComponent(
          res.handoff_code
        )}&next=/dashboard`;
        return;
      }
      if (res.redirect_url) {
        window.location.href = sanitizeStorefrontHref(res.redirect_url, "/dashboard");
        return;
      }
      router.push("/dashboard");
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Invalid email or password.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="mx-auto flex max-w-md flex-col justify-center px-4 py-20">
      <div className="rounded-2xl border border-border bg-card p-8 shadow-sm">
        <div className="flex items-center gap-3">
          <SuperMartMark size="lg" title="SuperMart" />
          <div>
            <h1 className="font-heading text-xl font-bold text-foreground">Merchant Sign In</h1>
            <p className="text-xs text-muted-foreground">
              We automatically route you to your store&apos;s subdomain
            </p>
          </div>
        </div>

        <form onSubmit={onSubmit} className="mt-6 space-y-4">
          <div className="space-y-1.5">
            <Label htmlFor="login-subdomain">Store Subdomain</Label>
            <Input
              id="login-subdomain"
              required
              value={subdomain}
              onChange={(e) =>
                setSubdomain(e.target.value.toLowerCase().replace(/[^a-z0-9-]/g, ""))
              }
              placeholder="demo or kamal"
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="login-email">Work Email</Label>
            <Input
              id="login-email"
              type="email"
              required
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="owner@yourstore.com"
            />
          </div>

          <div className="space-y-1.5">
            <div className="flex items-center justify-between">
              <Label htmlFor="login-password">Password</Label>
              <Link
                href="/forgot-password"
                className="text-xs font-medium text-primary hover:underline"
              >
                Forgot password?
              </Link>
            </div>
            <Input
              id="login-password"
              type="password"
              required
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
            />
          </div>

          <Button type="submit" disabled={submitting} className="w-full gap-2">
            {submitting ? "Signing in..." : "Continue to Dashboard"}
            <ArrowRight className="h-4 w-4" />
          </Button>
        </form>

        <div className="mt-6 flex flex-col gap-2 border-t border-border pt-5 text-center text-xs text-muted-foreground">
          <p>
            Need a new store?{" "}
            <Link href="/register" className="font-semibold text-primary hover:underline">
              Launch a free trial
            </Link>
          </p>
          <p>
            Platform administrator?{" "}
            <Link href="/platform/login" className="font-medium text-foreground hover:underline">
              Sign in to Platform Admin
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
}
