"use client";

import { useState } from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { MapPin, Plus, Trash2 } from "lucide-react";
import { storefrontApi } from "@/lib/api/modules/storefront.api";
import { queryKeys } from "@/lib/api/query-keys";
import { ApiError } from "@/lib/api/errors";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

export default function CustomerAddressesPage() {
  const queryClient = useQueryClient();
  const [label, setLabel] = useState("Home");
  const [line1, setLine1] = useState("");
  const [city, setCity] = useState("");
  const [phone, setPhone] = useState("");

  const { data } = useQuery({
    queryKey: queryKeys.ecommerce.addresses,
    queryFn: () => storefrontApi.listAddresses(),
    retry: false,
  });

  const addMut = useMutation({
    mutationFn: () =>
      storefrontApi.createAddress({
        label,
        address_line1: line1,
        city,
        phone,
      }),
    onSuccess: () => {
      toast.success("Address saved.");
      setLine1("");
      setCity("");
      queryClient.invalidateQueries({ queryKey: queryKeys.ecommerce.addresses });
    },
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "Sign in to manage addresses."),
  });

  const delMut = useMutation({
    mutationFn: (id: string) => storefrontApi.deleteAddress(id),
    onSuccess: () => {
      toast.success("Address removed.");
      queryClient.invalidateQueries({ queryKey: queryKeys.ecommerce.addresses });
    },
  });

  return (
    <div className="mx-auto max-w-4xl space-y-6 px-4 py-10 sm:px-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="font-heading text-3xl font-bold">Saved Addresses</h1>
        <div className="flex gap-2">
          <Link href="/account/orders"><Button size="sm" variant="outline">Orders</Button></Link>
          <Link href="/account/profile"><Button size="sm" variant="outline">Profile</Button></Link>
        </div>
      </div>

      <Card>
        <CardHeader><CardTitle>Add Delivery Address</CardTitle></CardHeader>
        <CardContent>
          <form onSubmit={(e) => { e.preventDefault(); addMut.mutate(); }} className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1.5">
              <Label htmlFor="ad-lbl">Label</Label>
              <Input id="ad-lbl" required value={label} onChange={(e) => setLabel(e.target.value)} />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="ad-ph">Phone</Label>
              <Input id="ad-ph" value={phone} onChange={(e) => setPhone(e.target.value)} />
            </div>
            <div className="space-y-1.5 sm:col-span-2">
              <Label htmlFor="ad-l1">Street Address</Label>
              <Input id="ad-l1" required value={line1} onChange={(e) => setLine1(e.target.value)} />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="ad-city">City</Label>
              <Input id="ad-city" required value={city} onChange={(e) => setCity(e.target.value)} />
            </div>
            <div className="flex items-end">
              <Button type="submit" disabled={addMut.isPending} className="gap-1.5">
                <Plus className="h-4 w-4" /> Save Address
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>

      <div className="grid gap-4 sm:grid-cols-2">
        {(data?.items ?? []).map((addr) => (
          <Card key={String(addr.id)}>
            <CardContent className="flex items-start justify-between gap-3 pt-5 text-sm">
              <div className="flex items-start gap-2.5">
                <MapPin className="mt-0.5 h-4 w-4 text-primary" />
                <div>
                  <p className="font-semibold text-foreground">{String(addr.label ?? "Address")}</p>
                  <p className="text-xs text-muted-foreground">{String(addr.address_line1 ?? "")}</p>
                  <p className="text-xs text-muted-foreground">{String(addr.city ?? "")}</p>
                </div>
              </div>
              <Button size="icon" variant="ghost" onClick={() => delMut.mutate(String(addr.id))}>
                <Trash2 className="h-4 w-4 text-destructive" />
              </Button>
            </CardContent>
          </Card>
        ))}
      </div>
    </div>
  );
}
