"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Bell, BellOff, Smartphone } from "lucide-react";
import { storefrontApi } from "@/lib/api/modules/storefront.api";
import { queryKeys } from "@/lib/api/query-keys";
import { ApiError } from "@/lib/api/errors";
import { subscribeToWebPush, unsubscribeFromWebPush } from "@/lib/pwa/push";
import { clearPrivateCachesOnLogout } from "@/lib/pwa/register-sw";
import { PwaInstallButton } from "@/components/pwa/install-prompt";
import { useStorefrontContext } from "@/components/storefront/storefront-shell";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

export default function CustomerProfilePage() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const { config, pwaInstallable, appReleases } = useStorefrontContext();
  const { data: me, isError } = useQuery({
    queryKey: queryKeys.ecommerce.me,
    queryFn: () => storefrontApi.getCustomerMe(),
    retry: false,
  });

  const [fullName, setFullName] = useState("");
  const [phone, setPhone] = useState("");
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [pushBusy, setPushBusy] = useState(false);
  const [pushSubscribed, setPushSubscribed] = useState(false);
  const [pushSupported, setPushSupported] = useState(false);

  useEffect(() => {
    if (typeof window === "undefined") return;
    const supported = "serviceWorker" in navigator && "PushManager" in window;
    setPushSupported(supported);
    if (!supported) return;
    navigator.serviceWorker.ready
      .then((reg) => reg.pushManager.getSubscription())
      .then((sub) => setPushSubscribed(Boolean(sub)))
      .catch(() => undefined);
  }, []);

  useEffect(() => {
    if (isError) router.replace("/account/login");
  }, [isError, router]);

  useEffect(() => {
    if (!me) return;
    if (me.full_name) setFullName(String(me.full_name));
    if (me.phone) setPhone(String(me.phone));
  }, [me]);

  const saveMut = useMutation({
    mutationFn: () => storefrontApi.updateCustomerMe({ full_name: fullName, phone }),
    onSuccess: () => toast.success("Profile saved."),
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "Update failed."),
  });

  const pwMut = useMutation({
    mutationFn: () =>
      storefrontApi.changeCustomerPassword({
        current_password: currentPassword,
        new_password: newPassword,
      }),
    onSuccess: () => {
      toast.success("Password updated.");
      setCurrentPassword("");
      setNewPassword("");
    },
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "Password change failed."),
  });

  return (
    <div className="mx-auto max-w-4xl space-y-6 px-4 py-10 sm:px-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="font-heading text-3xl font-bold">My Account</h1>
        <div className="flex flex-wrap gap-2">
          <Link href="/account/orders"><Button size="sm" variant="outline">Orders</Button></Link>
          <Link href="/account/addresses"><Button size="sm" variant="outline">Addresses</Button></Link>
          <Link href="/account/wishlist"><Button size="sm" variant="outline">Wishlist</Button></Link>
          <Button
            size="sm"
            variant="ghost"
            onClick={async () => {
              await storefrontApi.logoutCustomer().catch(() => {});
              await clearPrivateCachesOnLogout();
              queryClient.clear();
              router.push("/");
            }}
          >
            Sign Out
          </Button>
        </div>
      </div>

      <div className="grid gap-6 md:grid-cols-2">
        <Card>
          <CardHeader><CardTitle>Profile Details</CardTitle></CardHeader>
          <CardContent>
            <form onSubmit={(e) => { e.preventDefault(); saveMut.mutate(); }} className="space-y-4">
              <div className="space-y-1.5">
                <Label htmlFor="cp-name">Full Name</Label>
                <Input id="cp-name" value={fullName} onChange={(e) => setFullName(e.target.value)} />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="cp-phone">Phone</Label>
                <Input id="cp-phone" value={phone} onChange={(e) => setPhone(e.target.value)} />
              </div>
              <Button type="submit" disabled={saveMut.isPending}>Save Profile</Button>
            </form>
          </CardContent>
        </Card>

        <Card>
          <CardHeader><CardTitle>Change Password</CardTitle></CardHeader>
          <CardContent>
            <form onSubmit={(e) => { e.preventDefault(); pwMut.mutate(); }} className="space-y-4">
              <div className="space-y-1.5">
                <Label htmlFor="cp-cur">Current Password</Label>
                <Input id="cp-cur" type="password" required value={currentPassword} onChange={(e) => setCurrentPassword(e.target.value)} />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="cp-new">New Password</Label>
                <Input id="cp-new" type="password" required minLength={8} value={newPassword} onChange={(e) => setNewPassword(e.target.value)} />
              </div>
              <Button type="submit" disabled={pwMut.isPending}>Update Password</Button>
            </form>
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Smartphone className="h-5 w-5 text-primary" />
            App &amp; Push Notifications
          </CardTitle>
        </CardHeader>
        <CardContent className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div className="space-y-1 text-sm">
            <p className="font-medium text-foreground">
              Order updates &amp; standalone {config.storeName} app
            </p>
            <p className="text-xs text-muted-foreground">
              Get instant notifications for order confirmations and delivery updates. On iPhone or
              iPad, install {config.storeName} to your Home Screen first to receive push alerts.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2 shrink-0">
            <PwaInstallButton
              surface="storefront"
              appName={config.storeName}
              enabled={pwaInstallable}
              releases={appReleases?.storefront}
              variant="inline"
            />
            {pushSupported ? (
              pushSubscribed ? (
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  disabled={pushBusy}
                  className="gap-1.5"
                  onClick={async () => {
                    setPushBusy(true);
                    try {
                      await unsubscribeFromWebPush();
                      setPushSubscribed(false);
                      toast.success("Push notifications disabled.");
                    } catch {
                      toast.error("Could not disable push notifications.");
                    } finally {
                      setPushBusy(false);
                    }
                  }}
                >
                  <BellOff className="h-3.5 w-3.5" />
                  Disable Push
                </Button>
              ) : (
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  disabled={pushBusy}
                  className="gap-1.5"
                  onClick={async () => {
                    setPushBusy(true);
                    try {
                      const res = await subscribeToWebPush();
                      if (res.subscribed) {
                        setPushSubscribed(true);
                        toast.success("Push notifications enabled!");
                      } else {
                        toast.error(res.reason || "Could not enable push notifications.");
                      }
                    } catch (err) {
                      toast.error(
                        err instanceof ApiError
                          ? err.message
                          : "Could not enable push notifications."
                      );
                    } finally {
                      setPushBusy(false);
                    }
                  }}
                >
                  <Bell className="h-3.5 w-3.5" />
                  Enable Push Alerts
                </Button>
              )
            ) : null}
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
