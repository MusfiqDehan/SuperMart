"use client";

import { useState, Suspense } from "react";
import { useSearchParams } from "next/navigation";
import { toast } from "sonner";
import { CheckCircle2, Mail, MessageSquare, Building2 } from "lucide-react";
import { authApi } from "@/lib/api/modules/auth.api";
import { ApiError } from "@/lib/api/errors";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";

function ContactFormInner() {
  const searchParams = useSearchParams();
  const initialPlan = searchParams.get("plan") || "";

  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [company, setCompany] = useState("");
  const [phone, setPhone] = useState("");
  const [planInterest, setPlanInterest] = useState(initialPlan);
  const [message, setMessage] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [submitted, setSubmitted] = useState(false);

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    try {
      await authApi.submitContactInquiry({
        name,
        email,
        company,
        phone,
        plan_interest: planInterest,
        message,
      });
      setSubmitted(true);
      toast.success("Inquiry received! Our team will respond shortly.");
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Could not submit your inquiry.");
    } finally {
      setSubmitting(false);
    }
  }

  if (submitted) {
    return (
      <div className="rounded-2xl border border-border bg-card p-8 text-center">
        <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-xl bg-success/10 text-success">
          <CheckCircle2 className="h-6 w-6" />
        </div>
        <h2 className="mt-4 font-heading text-2xl font-bold text-foreground">
          Thank you, {name}
        </h2>
        <p className="mt-2 text-sm text-muted-foreground">
          Your inquiry has been logged in our platform sales queue. We will follow up at{" "}
          <span className="font-medium text-foreground">{email}</span>.
        </p>
        <Button className="mt-6" variant="outline" onClick={() => setSubmitted(false)}>
          Send another message
        </Button>
      </div>
    );
  }

  return (
    <form onSubmit={onSubmit} className="space-y-5 rounded-2xl border border-border bg-card p-8">
      <div className="grid gap-4 sm:grid-cols-2">
        <div className="space-y-1.5">
          <Label htmlFor="contact-name">Full Name</Label>
          <Input
            id="contact-name"
            required
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Amina Rahman"
          />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="contact-email">Work Email</Label>
          <Input
            id="contact-email"
            type="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="amina@freshmarket.com"
          />
        </div>
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        <div className="space-y-1.5">
          <Label htmlFor="contact-company">Company / Store Name</Label>
          <Input
            id="contact-company"
            value={company}
            onChange={(e) => setCompany(e.target.value)}
            placeholder="FreshMarket Retail Ltd."
          />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="contact-phone">Phone (optional)</Label>
          <Input
            id="contact-phone"
            value={phone}
            onChange={(e) => setPhone(e.target.value)}
            placeholder="+880 1700-000000"
          />
        </div>
      </div>

      <div className="space-y-1.5">
        <Label htmlFor="contact-plan">Plan or Topic of Interest</Label>
        <Input
          id="contact-plan"
          value={planInterest}
          onChange={(e) => setPlanInterest(e.target.value)}
          placeholder="Enterprise multi-branch, Custom domain onboarding..."
        />
      </div>

      <div className="space-y-1.5">
        <Label htmlFor="contact-message">How can we help?</Label>
        <Textarea
          id="contact-message"
          required
          rows={4}
          value={message}
          onChange={(e) => setMessage(e.target.value)}
          placeholder="Tell us about your number of branches, SKUs, and launch timeline..."
        />
      </div>

      <Button type="submit" disabled={submitting} className="w-full sm:w-auto">
        {submitting ? "Sending inquiry..." : "Submit Inquiry"}
      </Button>
    </form>
  );
}

export default function ContactPage() {
  return (
    <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6 lg:px-8">
      <div className="grid gap-12 lg:grid-cols-12">
        <div className="lg:col-span-5">
          <p className="text-xs font-semibold uppercase tracking-[0.2em] text-primary">
            Contact & Enterprise Sales
          </p>
          <h1 className="mt-3 font-heading text-4xl font-bold tracking-tight text-foreground">
            Talk directly with the SuperMart team.
          </h1>
          <p className="mt-4 text-sm leading-relaxed text-muted-foreground">
            Every submission routes directly into the Platform Owner inquiry inbox for rapid
            enterprise onboarding, custom plan quotes, and domain setup assistance.
          </p>

          <div className="mt-8 space-y-4">
            {[
              { icon: Building2, title: "Enterprise Onboarding", desc: "Dedicated migration support for multi-warehouse chains." },
              { icon: Mail, title: "Direct Engineering Answers", desc: "Questions about custom domains, POS hardware, or API access." },
              { icon: MessageSquare, title: "Live Platform Demo", desc: "Walk through tenant administration, storefront themes, and billing." },
            ].map((item) => {
              const Icon = item.icon;
              return (
                <div key={item.title} className="flex items-start gap-3">
                  <span className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-primary-soft text-primary">
                    <Icon className="h-4 w-4" />
                  </span>
                  <div>
                    <p className="text-sm font-semibold text-foreground">{item.title}</p>
                    <p className="text-xs text-muted-foreground">{item.desc}</p>
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        <div className="lg:col-span-7">
          <Suspense fallback={<div className="h-96 rounded-2xl border border-border bg-card" />}>
            <ContactFormInner />
          </Suspense>
        </div>
      </div>
    </div>
  );
}
