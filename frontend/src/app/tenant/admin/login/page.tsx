"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { SuperMartMark } from "@/components/brand/supermart-logo";
import { authApi } from "@/lib/api/modules/auth.api";
import { ApiError } from "@/lib/api/errors";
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
      toast.success("Signed in to store dashboard.");
      router.push("/dashboard/overview");
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Invalid store credentials.");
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
          <SuperMartMark size="lg" title="SuperMart" />
          <div>
            <h1 className="font-heading text-xl font-bold text-foreground">Store Staff Sign In</h1>
            <p className="text-xs text-muted-foreground">Access your tenant dashboard & POS</p>
          </div>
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
