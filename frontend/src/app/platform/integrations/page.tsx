"use client";

import { useQuery } from "@tanstack/react-query";
import { Mail, Plug, ShieldCheck } from "lucide-react";
import { platformApi } from "@/lib/api/modules/platform.api";
import { queryKeys } from "@/lib/api/query-keys";
import { PageHeader } from "@/components/dashboard/page-header";
import { StatusBadge } from "@/components/dashboard/status-badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { formatDateTime } from "@/lib/utils/format";

export default function PlatformIntegrationsPage() {
  const { data: gateways } = useQuery({
    queryKey: queryKeys.platform.gateways,
    queryFn: () => platformApi.listGateways(),
  });

  const { data: inquiries } = useQuery({
    queryKey: queryKeys.platform.inquiries,
    queryFn: () => platformApi.listInquiries(),
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="Integrations & Enterprise Leads"
        description="Connected infrastructure services, payment gateways, and incoming contact inquiries."
      />

      <div className="grid gap-4 md:grid-cols-3">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Plug className="h-4 w-4 text-primary" /> Traefik Custom Domain Sync
            </CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-muted-foreground">
            Automatically emits dynamic TLS router rules whenever a tenant verifies a custom
            hostname via DNS TXT record.
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <ShieldCheck className="h-4 w-4 text-primary" /> Payment Gateways
            </CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-muted-foreground">
            {(gateways?.items ?? []).length} configured platform payment gateway(s).
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Mail className="h-4 w-4 text-primary" /> Enterprise Sales Inquiries
            </CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-muted-foreground">
            {(inquiries?.items ?? []).length} inquiry submissions captured from /contact.
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Recent Contact & Enterprise Inquiries</CardTitle>
        </CardHeader>
        <CardContent>
          {(inquiries?.items ?? []).length === 0 ? (
            <p className="py-8 text-center text-sm text-muted-foreground">
              No public contact inquiries submitted yet.
            </p>
          ) : (
            <div className="divide-y divide-border">
              {(inquiries?.items ?? []).map((inq) => (
                <div key={String(inq.id)} className="flex flex-col gap-1 py-3 text-sm">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <p className="font-semibold text-foreground">
                      {String(inq.name)} ·{" "}
                      <span className="font-normal text-muted-foreground">{String(inq.email)}</span>
                    </p>
                    <div className="flex items-center gap-2">
                      <StatusBadge status={String(inq.status ?? "new")} />
                      <span className="text-xs text-muted-foreground">
                        {formatDateTime(inq.created_at as string | undefined)}
                      </span>
                    </div>
                  </div>
                  <p className="text-xs text-muted-foreground">{String(inq.message ?? "")}</p>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
