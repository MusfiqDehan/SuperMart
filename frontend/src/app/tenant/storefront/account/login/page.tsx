"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { toast } from "sonner";
import { storefrontApi } from "@/lib/api/modules/storefront.api";
import { queryKeys } from "@/lib/api/query-keys";
import { ApiError } from "@/lib/api/errors";
import { GoogleOAuthButton } from "@/components/integrations/google-oauth-button";
import { MetaOAuthButton } from "@/components/integrations/meta-oauth-button";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

export default function CustomerLoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const { data: sfConfig } = useQuery({
    queryKey: queryKeys.ecommerce.config,
    queryFn: () => storefrontApi.getConfig(),
    retry: false,
  });

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    try {
      await storefrontApi.loginCustomer({ email, password });
      toast.success("Welcome back!");
      router.push("/account/orders");
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Invalid email or password.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="mx-auto max-w-md px-4 py-16">
      <div className="rounded-2xl border border-border bg-card p-8">
        <h1 className="font-heading text-2xl font-bold">Customer Sign In</h1>
        <p className="mt-1 text-xs text-muted-foreground">
          Access your orders, saved addresses, and wishlist
        </p>
        <form onSubmit={onSubmit} className="mt-6 space-y-4">
          <div className="space-y-1.5">
            <Label htmlFor="cl-email">Email</Label>
            <Input id="cl-email" type="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="cl-pass">Password</Label>
            <Input id="cl-pass" type="password" required value={password} onChange={(e) => setPassword(e.target.value)} />
          </div>
          <Button type="submit" disabled={submitting} className="w-full">
            {submitting ? "Signing in..." : "Sign In"}
          </Button>
        </form>
        {Boolean(sfConfig?.google_oauth_enabled) || Boolean(sfConfig?.meta_oauth_enabled) ? (
          <div className="mt-4 space-y-2.5">
            <div className="relative flex items-center justify-center text-[11px] text-muted-foreground">
              <span className="w-full border-t border-border" />
              <span className="bg-card px-2 uppercase">or</span>
              <span className="w-full border-t border-border" />
            </div>
            {Boolean(sfConfig?.google_oauth_enabled) ? (
              <GoogleOAuthButton portal="storefront" nextPath="/account/orders" />
            ) : null}
            {Boolean(sfConfig?.meta_oauth_enabled) ? (
              <MetaOAuthButton portal="storefront" nextPath="/account/orders" />
            ) : null}
          </div>
        ) : null}
        <div className="mt-5 flex justify-between text-xs text-muted-foreground">
          <Link href="/account/register" className="text-primary hover:underline">Create account</Link>
          <Link href="/account/forgot-password" className="hover:underline">Forgot password?</Link>
        </div>
      </div>
    </div>
  );
}
