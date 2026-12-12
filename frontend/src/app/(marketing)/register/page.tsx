"use client";

import { useState, Suspense } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { toast } from "sonner";
import { CheckCircle2 } from "lucide-react";
import { SuperMartMark } from "@/components/brand/supermart-logo";
import { authApi } from "@/lib/api/modules/auth.api";
import { subscriptionsApi } from "@/lib/api/modules/subscriptions.api";
import { queryKeys } from "@/lib/api/query-keys";
import { ApiError } from "@/lib/api/errors";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";

function RegisterFormInner() {
  const searchParams = useSearchParams();
  const preselectedPlan = searchParams.get("plan") || "";
  const preselectedCompany = searchParams.get("company") || "";
  const preselectedSubdomain = searchParams.get("subdomain") || "";

  const { data: pkgData } = useQuery({
    queryKey: queryKeys.public.packages,
    queryFn: () => subscriptionsApi.listPublicPackages(),
  });
  const selfServicePlans = (pkgData?.items ?? []).filter(
    (p) => p.is_self_service !== false && p.pricing_model !== "custom"
  );

  const [companyName, setCompanyName] = useState(preselectedCompany);
  const [subdomain, setSubdomain] = useState(
    preselectedSubdomain.toLowerCase().replace(/[^a-z0-9-]/g, "")
  );
  const [adminFullName, setAdminFullName] = useState("");
  const [adminEmail, setAdminEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [plan, setPlan] = useState(preselectedPlan);
  const [submitting, setSubmitting] = useState(false);
  const [created, setCreated] = useState<Record<string, unknown> | null>(null);

  const rootDomain =
    process.env.NEXT_PUBLIC_ROOT_DOMAIN ||
    process.env.NEXT_PUBLIC_PLATFORM_DOMAIN ||
    "supermart.musfiqdehan.com";

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    try {
      const payload: Record<string, unknown> = {
        company_name: companyName,
        subdomain: subdomain.toLowerCase().replace(/[^a-z0-9-]/g, ""),
        admin_full_name: adminFullName,
        admin_email: adminEmail,
        phone: phone || undefined,
      };
      if (plan) payload.plan = plan;
      const res = await authApi.tenantRegister(payload);
      setCreated(res);
      toast.success("Store registration submitted! Check your email to finish setup.");
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Could not register store.");
    } finally {
      setSubmitting(false);
    }
  }

  if (created) {
    return (
      <div className="rounded-2xl border border-border bg-card p-8 text-center shadow-sm">
        <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-xl bg-success/10 text-success">
          <CheckCircle2 className="h-6 w-6" />
        </div>
        <h1 className="mt-4 font-heading text-2xl font-bold text-foreground">
          Check your email to activate {companyName}
        </h1>
        <p className="mt-2 text-sm text-muted-foreground">
          We sent a secure password setup link to{" "}
          <span className="font-medium text-foreground">{adminEmail}</span>. Once confirmed, your
          isolated store will be live at{" "}
          <span className="font-mono text-foreground">
            {subdomain}.{rootDomain}
          </span>
          .
        </p>
        <div className="mt-6 flex justify-center gap-3">
          <Link href="/login">
            <Button variant="outline">Go to Sign In</Button>
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="rounded-2xl border border-border bg-card p-8 shadow-sm">
      <div className="flex items-center gap-3">
        <SuperMartMark size="lg" title="SuperMart" />
        <div>
          <h1 className="font-heading text-xl font-bold text-foreground">
            Launch your SuperMart store
          </h1>
          <p className="text-xs text-muted-foreground">
            Isolated tenant schema, storefront, POS, and inventory ready in minutes
          </p>
        </div>
      </div>

      <form onSubmit={onSubmit} className="mt-6 space-y-4">
        <div className="grid gap-4 sm:grid-cols-2">
          <div className="space-y-1.5">
            <Label htmlFor="reg-company">Store / Company Name</Label>
            <Input
              id="reg-company"
              required
              value={companyName}
              onChange={(e) => {
                setCompanyName(e.target.value);
                if (!subdomain) {
                  setSubdomain(
                    e.target.value
                      .toLowerCase()
                      .replace(/[^a-z0-9]+/g, "-")
                      .replace(/^-|-$/g, "")
                  );
                }
              }}
              placeholder="Kamal Fresh Market"
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="reg-subdomain">Store Subdomain</Label>
            <div className="flex items-center">
              <Input
                id="reg-subdomain"
                required
                value={subdomain}
                onChange={(e) =>
                  setSubdomain(e.target.value.toLowerCase().replace(/[^a-z0-9-]/g, ""))
                }
                placeholder="kamal"
                className="rounded-r-none"
              />
              <span className="inline-flex h-10 items-center rounded-r-lg border border-l-0 border-border bg-surface-subtle px-2.5 font-mono text-xs text-muted-foreground">
                .{rootDomain.split(".")[0]}
              </span>
            </div>
          </div>
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <div className="space-y-1.5">
            <Label htmlFor="reg-name">Owner Full Name</Label>
            <Input
              id="reg-name"
              required
              value={adminFullName}
              onChange={(e) => setAdminFullName(e.target.value)}
              placeholder="Kamal Hossain"
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="reg-email">Owner Email</Label>
            <Input
              id="reg-email"
              type="email"
              required
              value={adminEmail}
              onChange={(e) => setAdminEmail(e.target.value)}
              placeholder="kamal@freshmarket.com"
            />
          </div>
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <div className="space-y-1.5">
            <Label htmlFor="reg-phone">Phone (optional)</Label>
            <Input
              id="reg-phone"
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
              placeholder="+880 1700-000000"
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="reg-plan">Starting Plan</Label>
            <Select id="reg-plan" value={plan} onChange={(e) => setPlan(e.target.value)}>
              <option value="">Default starter / trial</option>
              {selfServicePlans.map((p) => (
                <option key={String(p.id)} value={String(p.slug ?? p.id)}>
                  {String(p.name)}
                </option>
              ))}
            </Select>
          </div>
        </div>

        <Button type="submit" disabled={submitting} className="w-full">
          {submitting ? "Provisioning workspace..." : "Create My Store"}
        </Button>
      </form>

      <p className="mt-6 text-center text-xs text-muted-foreground">
        Already have a store?{" "}
        <Link href="/login" className="font-semibold text-primary hover:underline">
          Sign in
        </Link>
      </p>
    </div>
  );
}

export default function RegisterPage() {
  return (
    <div className="mx-auto max-w-xl px-4 py-16">
      <Suspense fallback={<div className="h-96 rounded-2xl border border-border bg-card" />}>
        <RegisterFormInner />
      </Suspense>
    </div>
  );
}
