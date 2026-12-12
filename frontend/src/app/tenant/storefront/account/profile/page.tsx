"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMutation, useQuery } from "@tanstack/react-query";
import { toast } from "sonner";
import { storefrontApi } from "@/lib/api/modules/storefront.api";
import { queryKeys } from "@/lib/api/query-keys";
import { ApiError } from "@/lib/api/errors";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

export default function CustomerProfilePage() {
  const router = useRouter();
  const { data: me, isError } = useQuery({
    queryKey: queryKeys.ecommerce.me,
    queryFn: () => storefrontApi.getCustomerMe(),
    retry: false,
  });

  const [fullName, setFullName] = useState("");
  const [phone, setPhone] = useState("");
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");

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
    </div>
  );
}
