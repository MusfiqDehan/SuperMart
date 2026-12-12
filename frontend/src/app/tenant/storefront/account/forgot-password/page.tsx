"use client";

import { useState } from "react";
import Link from "next/link";
import { toast } from "sonner";
import { storefrontApi } from "@/lib/api/modules/storefront.api";
import { ApiError } from "@/lib/api/errors";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

export default function CustomerForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [sent, setSent] = useState(false);

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    try {
      await storefrontApi.requestCustomerPasswordReset(email);
      setSent(true);
      toast.success("Password reset instructions sent.");
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Could not send reset email.");
    }
  }

  return (
    <div className="mx-auto max-w-md px-4 py-16">
      <div className="rounded-2xl border border-border bg-card p-8">
        <h1 className="font-heading text-2xl font-bold">Reset Customer Password</h1>
        {sent ? (
          <div className="mt-4 space-y-4 text-sm text-muted-foreground">
            <p>Check {email} for your password reset link.</p>
            <Link href="/account/login"><Button variant="outline" className="w-full">Back to Sign In</Button></Link>
          </div>
        ) : (
          <form onSubmit={onSubmit} className="mt-6 space-y-4">
            <div className="space-y-1.5">
              <Label htmlFor="cfp-email">Email</Label>
              <Input id="cfp-email" type="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
            </div>
            <Button type="submit" className="w-full">Send Reset Link</Button>
          </form>
        )}
      </div>
    </div>
  );
}
