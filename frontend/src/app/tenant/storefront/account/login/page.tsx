"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { toast } from "sonner";
import { storefrontApi } from "@/lib/api/modules/storefront.api";
import { ApiError } from "@/lib/api/errors";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

export default function CustomerLoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);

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
        <div className="mt-5 flex justify-between text-xs text-muted-foreground">
          <Link href="/account/register" className="text-primary hover:underline">Create account</Link>
          <Link href="/account/forgot-password" className="hover:underline">Forgot password?</Link>
        </div>
      </div>
    </div>
  );
}
