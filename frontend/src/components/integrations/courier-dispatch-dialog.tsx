"use client";

import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Loader2, ShieldCheck, Truck } from "lucide-react";
import {
  integrationsApi,
  type SteadFastFraudCheckResult,
  type TenantPluginItem,
} from "@/lib/api/modules/integrations.api";
import { SteadFastFraudResultPanel } from "@/components/integrations/steadfast-fraud-check";
import { queryKeys } from "@/lib/api/query-keys";
import { ApiError } from "@/lib/api/errors";
import { Dialog } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { PluginBrandIcon } from "@/components/integrations/plugin-brand-icon";

interface CourierDispatchDialogProps {
  open: boolean;
  onClose: () => void;
  order: Record<string, unknown>;
  availableCouriers: TenantPluginItem[];
}

export function CourierDispatchDialog({
  open,
  onClose,
  order,
  availableCouriers,
}: CourierDispatchDialogProps) {
  const queryClient = useQueryClient();
  const [provider, setProvider] = useState<"steadfast_courier" | "pathao_courier">(
    (availableCouriers[0]?.slug as "steadfast_courier" | "pathao_courier") ??
      "steadfast_courier"
  );

  const shipping = (order.shipping_snapshot as Record<string, unknown> | undefined) ?? {};
  const defaultAddress = [
    shipping.line1,
    shipping.line2,
    shipping.city,
    shipping.region,
  ]
    .filter(Boolean)
    .join(", ");

  const defaultCod =
    String(order.payment_method ?? "") === "cod"
      ? String(order.grand_total ?? "0")
      : "0";

  const [recipientName, setRecipientName] = useState(
    String(shipping.full_name ?? order.customer_name ?? order.email ?? "")
  );
  const [recipientPhone, setRecipientPhone] = useState(
    String(order.phone ?? shipping.phone ?? "")
  );
  const [recipientAddress, setRecipientAddress] = useState(defaultAddress);
  const [codAmount, setCodAmount] = useState(defaultCod);
  const [note, setNote] = useState(String(order.notes ?? ""));

  // Pathao-specific fields
  const [storeId, setStoreId] = useState("");
  const [cityId, setCityId] = useState("");
  const [zoneId, setZoneId] = useState("");
  const [areaId, setAreaId] = useState("");
  const [itemWeight, setItemWeight] = useState("0.5");
  const [priceEstimate, setPriceEstimate] = useState<string | null>(null);
  const [fraudResult, setFraudResult] = useState<SteadFastFraudCheckResult | null>(null);

  const steadfastAvailable = availableCouriers.some(
    (c) => c.slug === "steadfast_courier"
  );

  const fraudCheckMut = useMutation({
    mutationFn: (refresh?: boolean) =>
      integrationsApi.checkSteadFastFraud(recipientPhone, Boolean(refresh)),
    onSuccess: (res) => setFraudResult(res),
    onError: (err) =>
      toast.error(err instanceof ApiError ? err.message : "Fraud check failed."),
  });

  useEffect(() => {
    const firstCourier = availableCouriers[0];
    if (firstCourier && !availableCouriers.some((c) => c.slug === provider)) {
      setProvider(firstCourier.slug as "steadfast_courier" | "pathao_courier");
    }
    const pathaoCfg = availableCouriers.find((c) => c.slug === "pathao_courier");
    if (pathaoCfg?.config.public_config?.store_id && !storeId) {
      setStoreId(String(pathaoCfg.config.public_config.store_id));
    }
  }, [availableCouriers, provider, storeId]);

  const isPathao = provider === "pathao_courier" && open;

  const { data: storesData } = useQuery({
    queryKey: queryKeys.integrations.pathaoLocations("stores"),
    queryFn: () => integrationsApi.getPathaoLocations("stores"),
    enabled: isPathao,
    retry: false,
  });

  const { data: citiesData } = useQuery({
    queryKey: queryKeys.integrations.pathaoLocations("cities"),
    queryFn: () => integrationsApi.getPathaoLocations("cities"),
    enabled: isPathao,
    retry: false,
  });

  const { data: zonesData } = useQuery({
    queryKey: queryKeys.integrations.pathaoLocations("zones", cityId),
    queryFn: () => integrationsApi.getPathaoLocations("zones", { city_id: cityId }),
    enabled: isPathao && Boolean(cityId),
    retry: false,
  });

  const { data: areasData } = useQuery({
    queryKey: queryKeys.integrations.pathaoLocations("areas", zoneId),
    queryFn: () => integrationsApi.getPathaoLocations("areas", { zone_id: zoneId }),
    enabled: isPathao && Boolean(zoneId),
    retry: false,
  });

  const quoteMut = useMutation({
    mutationFn: () =>
      integrationsApi.calculatePathaoPrice({
        store_id: storeId || undefined,
        recipient_city: Number(cityId),
        recipient_zone: Number(zoneId),
        item_weight: Number(itemWeight || 0.5),
      }),
    onSuccess: (res) => {
      const price = res.final_price ?? res.price ?? "";
      setPriceEstimate(price ? `BDT ${String(price)}` : "Calculated");
    },
    onError: (err) =>
      toast.error(err instanceof ApiError ? err.message : "Could not calculate price."),
  });

  const dispatchMut = useMutation({
    mutationFn: () => {
      const payload: Record<string, unknown> = {
        recipient_name: recipientName,
        recipient_phone: recipientPhone,
        recipient_address: recipientAddress,
        cod_amount: codAmount,
        note,
      };
      if (provider === "pathao_courier") {
        payload.store_id = storeId || undefined;
        payload.recipient_city = Number(cityId);
        payload.recipient_zone = Number(zoneId);
        if (areaId) payload.recipient_area = Number(areaId);
        payload.item_weight = Number(itemWeight || 0.5);
      }
      return integrationsApi.dispatchCourier(provider, String(order.id), payload);
    },
    onSuccess: (shipment) => {
      toast.success(
        `Parcel booked! Tracking: ${shipment.tracking_code || shipment.consignment_id}`
      );
      queryClient.invalidateQueries({
        queryKey: queryKeys.ecommerce.adminOrder(String(order.id)),
      });
      onClose();
    },
    onError: (err) =>
      toast.error(err instanceof ApiError ? err.message : "Courier booking failed."),
  });

  return (
    <Dialog
      open={open}
      onClose={onClose}
      title="Dispatch Parcel via Courier"
      description={`Book consignment for Order ${String(order.order_number ?? "")}`}
      maxWidthClass="max-w-xl"
    >
      <form
        onSubmit={(e) => {
          e.preventDefault();
          dispatchMut.mutate();
        }}
        className="space-y-4"
      >
        {/* Courier Selector */}
        <div className="grid gap-2.5 sm:grid-cols-2">
          {availableCouriers.map((c) => {
            const active = provider === c.slug;
            return (
              <button
                key={c.slug}
                type="button"
                onClick={() =>
                  setProvider(c.slug as "steadfast_courier" | "pathao_courier")
                }
                className={`flex items-center gap-2.5 rounded-xl border p-3 text-left text-xs transition-colors ${
                  active
                    ? "border-primary bg-primary-soft/25"
                    : "border-border bg-card hover:bg-surface-subtle/50"
                }`}
              >
                <PluginBrandIcon slug={c.slug} size="sm" />
                <div>
                  <p className="font-semibold text-foreground">{c.name}</p>
                  <p className="text-[11px] text-muted-foreground">
                    {c.config.is_sandbox && c.supports_sandbox ? "Sandbox" : "Live"}
                  </p>
                </div>
              </button>
            );
          })}
        </div>

        {/* Recipient Details */}
        <div className="grid gap-3 sm:grid-cols-2">
          <div className="space-y-1">
            <Label htmlFor="cd-name" className="text-xs">
              Recipient Name *
            </Label>
            <Input
              id="cd-name"
              required
              value={recipientName}
              onChange={(e) => setRecipientName(e.target.value)}
            />
          </div>
          <div className="space-y-1">
            <div className="flex items-center justify-between gap-2">
              <Label htmlFor="cd-phone" className="text-xs">
                Recipient Phone *
              </Label>
              {steadfastAvailable && recipientPhone.trim() ? (
                <button
                  type="button"
                  disabled={fraudCheckMut.isPending}
                  onClick={() => fraudCheckMut.mutate(false)}
                  className="inline-flex items-center gap-1 text-[11px] font-medium text-primary hover:underline disabled:opacity-50"
                >
                  {fraudCheckMut.isPending ? (
                    <Loader2 className="h-3 w-3 animate-spin" />
                  ) : (
                    <ShieldCheck className="h-3 w-3" />
                  )}
                  Check Fraud Risk
                </button>
              ) : null}
            </div>
            <Input
              id="cd-phone"
              required
              value={recipientPhone}
              onChange={(e) => {
                setRecipientPhone(e.target.value);
                setFraudResult(null);
              }}
            />
          </div>
          {fraudResult ? (
            <div className="sm:col-span-2">
              <SteadFastFraudResultPanel
                result={fraudResult}
                compact
                refreshing={fraudCheckMut.isPending}
                onRefresh={() => fraudCheckMut.mutate(true)}
              />
            </div>
          ) : null}
          <div className="space-y-1 sm:col-span-2">
            <Label htmlFor="cd-addr" className="text-xs">
              Delivery Address *
            </Label>
            <Input
              id="cd-addr"
              required
              value={recipientAddress}
              onChange={(e) => setRecipientAddress(e.target.value)}
            />
          </div>
          <div className="space-y-1">
            <Label htmlFor="cd-cod" className="text-xs">
              COD Amount to Collect
            </Label>
            <Input
              id="cd-cod"
              type="number"
              step="0.01"
              min="0"
              value={codAmount}
              onChange={(e) => setCodAmount(e.target.value)}
            />
          </div>
          {provider === "pathao_courier" ? (
            <div className="space-y-1">
              <Label htmlFor="cd-weight" className="text-xs">
                Parcel Weight (kg)
              </Label>
              <Input
                id="cd-weight"
                type="number"
                step="0.1"
                min="0.1"
                value={itemWeight}
                onChange={(e) => setItemWeight(e.target.value)}
              />
            </div>
          ) : null}
        </div>

        {/* Pathao Cascading City / Zone / Area */}
        {provider === "pathao_courier" ? (
          <div className="space-y-3 rounded-xl border border-border bg-surface-subtle/40 p-3.5">
            <p className="text-xs font-semibold text-foreground">
              Pathao Pickup & Destination Routing
            </p>
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="space-y-1 sm:col-span-2">
                <Label htmlFor="cd-store" className="text-xs">
                  Pickup Store *
                </Label>
                <Select
                  id="cd-store"
                  required
                  value={storeId}
                  onChange={(e) => setStoreId(e.target.value)}
                >
                  <option value="">Select pickup store...</option>
                  {(storesData?.items ?? []).map((st) => (
                    <option key={String(st.store_id)} value={String(st.store_id)}>
                      {String(st.store_name ?? st.store_id)}
                    </option>
                  ))}
                </Select>
              </div>
              <div className="space-y-1">
                <Label htmlFor="cd-city" className="text-xs">
                  City *
                </Label>
                <Select
                  id="cd-city"
                  required
                  value={cityId}
                  onChange={(e) => {
                    setCityId(e.target.value);
                    setZoneId("");
                    setAreaId("");
                    setPriceEstimate(null);
                  }}
                >
                  <option value="">Select city...</option>
                  {(citiesData?.items ?? []).map((c) => (
                    <option key={String(c.city_id)} value={String(c.city_id)}>
                      {String(c.city_name)}
                    </option>
                  ))}
                </Select>
              </div>
              <div className="space-y-1">
                <Label htmlFor="cd-zone" className="text-xs">
                  Zone *
                </Label>
                <Select
                  id="cd-zone"
                  required
                  disabled={!cityId}
                  value={zoneId}
                  onChange={(e) => {
                    setZoneId(e.target.value);
                    setAreaId("");
                    setPriceEstimate(null);
                  }}
                >
                  <option value="">Select zone...</option>
                  {(zonesData?.items ?? []).map((z) => (
                    <option key={String(z.zone_id)} value={String(z.zone_id)}>
                      {String(z.zone_name)}
                    </option>
                  ))}
                </Select>
              </div>
              <div className="space-y-1 sm:col-span-2">
                <Label htmlFor="cd-area" className="text-xs">
                  Area (optional)
                </Label>
                <Select
                  id="cd-area"
                  disabled={!zoneId}
                  value={areaId}
                  onChange={(e) => setAreaId(e.target.value)}
                >
                  <option value="">Select area (optional)...</option>
                  {(areasData?.items ?? []).map((a) => (
                    <option key={String(a.area_id)} value={String(a.area_id)}>
                      {String(a.area_name)}
                    </option>
                  ))}
                </Select>
              </div>
            </div>

            <div className="flex items-center justify-between pt-1">
              <Button
                type="button"
                size="sm"
                variant="outline"
                disabled={!cityId || !zoneId || quoteMut.isPending}
                onClick={() => quoteMut.mutate()}
                className="h-7 text-xs"
              >
                {quoteMut.isPending ? "Estimating..." : "Estimate Delivery Fee"}
              </Button>
              {priceEstimate ? (
                <span className="font-mono text-xs font-semibold text-primary">
                  Estimated Fee: {priceEstimate}
                </span>
              ) : null}
            </div>
          </div>
        ) : null}

        <div className="space-y-1">
          <Label htmlFor="cd-note" className="text-xs">
            Delivery Note / Instructions
          </Label>
          <Textarea
            id="cd-note"
            rows={2}
            value={note}
            onChange={(e) => setNote(e.target.value)}
            placeholder="Call customer before arrival..."
          />
        </div>

        <div className="flex justify-end gap-2 border-t border-border pt-3">
          <Button type="button" variant="ghost" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" disabled={dispatchMut.isPending} className="gap-1.5">
            {dispatchMut.isPending ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <Truck className="h-3.5 w-3.5" />
            )}
            Confirm Dispatch
          </Button>
        </div>
      </form>
    </Dialog>
  );
}
