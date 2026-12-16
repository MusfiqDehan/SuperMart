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

export default function CustomerRegisterPage() {
  const router = useRouter();
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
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
      await storefrontApi.registerCustomer({ full_name: fullName, email, phone, password });
      toast.success("Account created! Welcome to the store.");
      router.push("/account/orders");
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Could not create account.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="mx-auto max-w-md px-4 py-16">
      <div className="rounded-2xl border border-border bg-card p-8">
        <h1 className="font-heading text-2xl font-bold">Create Customer Account</h1>
        <form onSubmit={onSubmit} className="mt-6 space-y-4">
          <div className="space-y-1.5">
            <Label htmlFor="cr-name">Full Name</Label>
            <Input id="cr-name" required value={fullName} onChange={(e) => setFullName(e.target.value)} />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="cr-email">Email</Label>
            <Input id="cr-email" type="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="cr-phone">Phone</Label>
            <Input id="cr-phone" value={phone} onChange={(e) => setPhone(e.target.value)} />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="cr-pass">Password</Label>
            <Input id="cr-pass" type="password" required minLength={8} value={password} onChange={(e) => setPassword(e.target.value)} />
          </div>
          <Button type="submit" disabled={submitting} className="w-full">
            {submitting ? "Creating account..." : "Create Account"}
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
              <GoogleOAuthButton
                portal="storefront"
                nextPath="/account/orders"
                label="Sign up with Google"
              />
            ) : null}
            {Boolean(sfConfig?.meta_oauth_enabled) ? (
              <MetaOAuthButton
                portal="storefront"
                nextPath="/account/orders"
                label="Sign up with Facebook"
              />
            ) : null}
          </div>
        ) : null}
        <p className="mt-5 text-center text-xs text-muted-foreground">
          Already registered?{" "}
          <Link href="/account/login" className="text-primary hover:underline">Sign in</Link>
        </p>
      </div>
    </div>
  );
}
