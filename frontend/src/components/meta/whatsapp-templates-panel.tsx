"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Megaphone, Plus, RefreshCw, Send } from "lucide-react";
import { metaApi } from "@/lib/api/modules/meta.api";
import { queryKeys } from "@/lib/api/query-keys";
import { ApiError } from "@/lib/api/errors";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { StatusBadge } from "@/components/dashboard/status-badge";

export function WhatsAppTemplatesPanel({ canEdit }: { canEdit: boolean }) {
  const queryClient = useQueryClient();
  const [tplOpen, setTplOpen] = useState(false);
  const [campOpen, setCampOpen] = useState(false);

  const [tplName, setTplName] = useState("");
  const [tplCategory, setTplCategory] = useState("UTILITY");
  const [tplLang, setTplLang] = useState("en_US");
  const [tplHeader, setTplHeader] = useState("");
  const [tplBody, setTplBody] = useState(
    "Hi {{1}}, your order {{2}} is confirmed! Total: {{3}}."
  );
  const [tplFooter, setTplFooter] = useState("");

  const [campName, setCampName] = useState("");
  const [campTemplateId, setCampTemplateId] = useState("");
  const [campPhones, setCampPhones] = useState("");
  const [campVars, setCampVars] = useState("");

  const { data: tplData } = useQuery({
    queryKey: queryKeys.meta.waTemplates,
    queryFn: () => metaApi.listWhatsAppTemplates(),
  });

  const { data: campData } = useQuery({
    queryKey: queryKeys.meta.waCampaigns,
    queryFn: () => metaApi.listWhatsAppCampaigns(),
  });

  const syncMut = useMutation({
    mutationFn: () => metaApi.syncWhatsAppTemplates(),
    onSuccess: (res) => {
      toast.success(`Synced ${res.items.length} WhatsApp template(s).`);
      queryClient.invalidateQueries({ queryKey: queryKeys.meta.waTemplates });
    },
    onError: (err) =>
      toast.error(err instanceof ApiError ? err.message : "Could not sync templates."),
  });

  const createTplMut = useMutation({
    mutationFn: () =>
      metaApi.createWhatsAppTemplate({
        name: tplName,
        category: tplCategory,
        language: tplLang,
        header_text: tplHeader,
        body_text: tplBody,
        footer_text: tplFooter,
      }),
    onSuccess: () => {
      toast.success("Template submitted to Meta for approval!");
      setTplOpen(false);
      setTplName("");
      queryClient.invalidateQueries({ queryKey: queryKeys.meta.waTemplates });
    },
    onError: (err) =>
      toast.error(err instanceof ApiError ? err.message : "Template creation failed."),
  });

  const createCampMut = useMutation({
    mutationFn: () =>
      metaApi.createWhatsAppCampaign({
        name: campName,
        template_id: campTemplateId,
        phones: campPhones.trim() || undefined,
        body_variables: campVars
          ? campVars.split(",").map((v) => v.trim()).filter(Boolean)
          : [],
      }),
    onSuccess: () => {
      toast.success("Broadcast campaign created!");
      setCampOpen(false);
      setCampName("");
      setCampPhones("");
      setCampVars("");
      queryClient.invalidateQueries({ queryKey: queryKeys.meta.waCampaigns });
    },
    onError: (err) =>
      toast.error(err instanceof ApiError ? err.message : "Campaign creation failed."),
  });

  const sendCampMut = useMutation({
    mutationFn: (id: string) => metaApi.sendWhatsAppCampaign(id),
    onSuccess: (res) => {
      toast.success(`Broadcast sent: ${res.sent_count} delivered, ${res.failed_count} failed.`);
      queryClient.invalidateQueries({ queryKey: queryKeys.meta.waCampaigns });
    },
    onError: (err) =>
      toast.error(err instanceof ApiError ? err.message : "Broadcast failed."),
  });

  const approvedTemplates = (tplData?.items ?? []).filter((t) => t.status === "APPROVED");

  return (
    <div className="space-y-6">
      {/* Templates */}
      <Card>
        <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2">
          <div>
            <CardTitle className="text-sm font-semibold">Meta WhatsApp Message Templates</CardTitle>
            <p className="text-xs text-muted-foreground">
              Sync approved Meta templates or submit new Utility & Marketing templates.
            </p>
          </div>
          {canEdit ? (
            <div className="flex items-center gap-2">
              <Button
                size="sm"
                variant="outline"
                disabled={syncMut.isPending}
                onClick={() => syncMut.mutate()}
                className="gap-1.5 text-xs"
              >
                <RefreshCw className={`h-3.5 w-3.5 ${syncMut.isPending ? "animate-spin" : ""}`} />
                Sync from Meta
              </Button>
              <Button size="sm" onClick={() => setTplOpen(true)} className="gap-1.5 text-xs">
                <Plus className="h-3.5 w-3.5" /> New Template
              </Button>
            </div>
          ) : null}
        </CardHeader>
        <CardContent>
          {(tplData?.items ?? []).length === 0 ? (
            <p className="py-6 text-center text-xs text-muted-foreground">
              No templates synced yet. Click &quot;Sync from Meta&quot; to pull your WABA templates.
            </p>
          ) : (
            <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-3">
              {(tplData?.items ?? []).map((t) => {
                const bodyComp = t.components.find((c) => c.type === "BODY");
                return (
                  <div key={t.id} className="rounded-xl border border-border p-3.5 space-y-2 text-xs">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono font-semibold text-foreground">{t.name}</span>
                      <StatusBadge status={t.status.toLowerCase()} />
                    </div>
                    <p className="text-[11px] text-muted-foreground">
                      {t.category} · {t.language}
                    </p>
                    {bodyComp?.text ? (
                      <p className="rounded-lg bg-surface-subtle/60 p-2 text-foreground-secondary line-clamp-3">
                        {String(bodyComp.text)}
                      </p>
                    ) : null}
                  </div>
                );
              })}
            </div>
          )}
        </CardContent>
      </Card>

      {/* Broadcast Campaigns */}
      <Card>
        <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2">
          <div>
            <CardTitle className="flex items-center gap-2 text-sm font-semibold">
              <Megaphone className="h-4 w-4 text-[#25D366]" /> Broadcast Campaigns
            </CardTitle>
            <p className="text-xs text-muted-foreground">
              Send approved WhatsApp template campaigns to opted-in customers or custom phone lists.
            </p>
          </div>
          {canEdit ? (
            <Button size="sm" onClick={() => setCampOpen(true)} className="gap-1.5 text-xs">
              <Plus className="h-3.5 w-3.5" /> New Broadcast
            </Button>
          ) : null}
        </CardHeader>
        <CardContent>
          {(campData?.items ?? []).length === 0 ? (
            <p className="py-6 text-center text-xs text-muted-foreground">
              No broadcast campaigns yet.
            </p>
          ) : (
            <div className="divide-y divide-border">
              {(campData?.items ?? []).map((c) => (
                <div key={c.id} className="flex flex-wrap items-center justify-between gap-3 py-3 text-xs">
                  <div>
                    <p className="font-semibold text-foreground">{c.name}</p>
                    <p className="text-[11px] text-muted-foreground">
                      Template: <span className="font-mono">{c.template_name}</span> · Sent:{" "}
                      {c.sent_count}/{c.total_recipients} (Failed: {c.failed_count})
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <StatusBadge status={c.status} />
                    {canEdit && c.status === "draft" ? (
                      <Button
                        size="sm"
                        disabled={sendCampMut.isPending}
                        onClick={() => sendCampMut.mutate(c.id)}
                        className="h-7 gap-1 text-xs"
                      >
                        <Send className="h-3 w-3" /> Send Now
                      </Button>
                    ) : null}
                  </div>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      {/* New Template Dialog */}
      <Dialog open={tplOpen} onClose={() => setTplOpen(false)} title="Submit WhatsApp Template">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            createTplMut.mutate();
          }}
          className="space-y-3.5"
        >
          <div className="grid gap-3 sm:grid-cols-3">
            <div className="space-y-1 sm:col-span-1">
              <Label htmlFor="wt-name" className="text-xs">Name *</Label>
              <Input
                id="wt-name"
                required
                value={tplName}
                onChange={(e) => setTplName(e.target.value)}
                placeholder="order_confirmation"
              />
            </div>
            <div className="space-y-1">
              <Label htmlFor="wt-cat" className="text-xs">Category</Label>
              <Select id="wt-cat" value={tplCategory} onChange={(e) => setTplCategory(e.target.value)}>
                <option value="UTILITY">Utility</option>
                <option value="MARKETING">Marketing</option>
                <option value="AUTHENTICATION">Authentication</option>
              </Select>
            </div>
            <div className="space-y-1">
              <Label htmlFor="wt-lang" className="text-xs">Language</Label>
              <Input id="wt-lang" value={tplLang} onChange={(e) => setTplLang(e.target.value)} />
            </div>
          </div>
          <div className="space-y-1">
            <Label htmlFor="wt-hdr" className="text-xs">Header Text (optional)</Label>
            <Input id="wt-hdr" value={tplHeader} onChange={(e) => setTplHeader(e.target.value)} />
          </div>
          <div className="space-y-1">
            <Label htmlFor="wt-body" className="text-xs">Body Text *</Label>
            <Textarea id="wt-body" required rows={3} value={tplBody} onChange={(e) => setTplBody(e.target.value)} />
          </div>
          <div className="space-y-1">
            <Label htmlFor="wt-ftr" className="text-xs">Footer Text (optional)</Label>
            <Input id="wt-ftr" value={tplFooter} onChange={(e) => setTplFooter(e.target.value)} />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setTplOpen(false)}>Cancel</Button>
            <Button type="submit" disabled={createTplMut.isPending}>Submit to Meta</Button>
          </div>
        </form>
      </Dialog>

      {/* New Broadcast Campaign Dialog */}
      <Dialog open={campOpen} onClose={() => setCampOpen(false)} title="Create Broadcast Campaign">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            createCampMut.mutate();
          }}
          className="space-y-3.5"
        >
          <div className="space-y-1">
            <Label htmlFor="wc-name" className="text-xs">Campaign Name *</Label>
            <Input id="wc-name" required value={campName} onChange={(e) => setCampName(e.target.value)} placeholder="Weekend Flash Sale" />
          </div>
          <div className="space-y-1">
            <Label htmlFor="wc-tpl" className="text-xs">Approved Template *</Label>
            <Select id="wc-tpl" value={campTemplateId} onChange={(e) => setCampTemplateId(e.target.value)}>
              <option value="">Select approved template...</option>
              {approvedTemplates.map((t) => (
                <option key={t.id} value={t.id}>
                  {t.name} ({t.language})
                </option>
              ))}
            </Select>
          </div>
          <div className="space-y-1">
            <Label htmlFor="wc-vars" className="text-xs">Body Variables (comma-separated, optional)</Label>
            <Input id="wc-vars" value={campVars} onChange={(e) => setCampVars(e.target.value)} placeholder="20% OFF, WEEKEND20" />
          </div>
          <div className="space-y-1">
            <Label htmlFor="wc-phones" className="text-xs">Recipient Phone Numbers (leave blank to send to all customers with phones)</Label>
            <Textarea id="wc-phones" rows={3} value={campPhones} onChange={(e) => setCampPhones(e.target.value)} placeholder="+8801712345678, +8801812345678" />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setCampOpen(false)}>Cancel</Button>
            <Button type="submit" disabled={!campTemplateId || createCampMut.isPending}>Create Campaign</Button>
          </div>
        </form>
      </Dialog>
    </div>
  );
}
