"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Upload } from "lucide-react";
import { productsApi, type ProductRecord } from "@/lib/api/modules/products.api";
import { queryKeys } from "@/lib/api/query-keys";
import { ApiError } from "@/lib/api/errors";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import { Textarea } from "@/components/ui/textarea";

export function ProductForm({ initial }: { initial?: ProductRecord }) {
  const router = useRouter();
  const queryClient = useQueryClient();

  const [name, setName] = useState(initial?.name ?? "");
  const [sku, setSku] = useState(initial?.sku ?? "");
  const [barcode, setBarcode] = useState(initial?.barcode ?? "");
  const [description, setDescription] = useState(initial?.description ?? "");
  const [category, setCategory] = useState(initial?.category ?? "");
  const [brand, setBrand] = useState(initial?.brand ?? "");
  const [unit, setUnit] = useState(initial?.unit ?? "");
  const [sellingPrice, setSellingPrice] = useState(
    String(initial?.price ?? initial?.selling_price ?? "0")
  );
  const [costPrice, setCostPrice] = useState(
    String(initial?.cost ?? initial?.cost_price ?? "0")
  );
  const [discountPrice, setDiscountPrice] = useState(
    initial?.discount_price !== null && initial?.discount_price !== undefined
      ? String(initial.discount_price)
      : ""
  );
  const [reorderLevel, setReorderLevel] = useState(
    String(initial?.min_qty_alert ?? initial?.reorder_level ?? "10")
  );
  const [isActive, setIsActive] = useState(initial?.is_active !== false);
  const [isPublished, setIsPublished] = useState(initial?.is_published !== false);
  const [featured, setFeatured] = useState(Boolean(initial?.storefront_featured));
  const [uploadedImages, setUploadedImages] = useState<Array<{ id?: string; url: string }>>(
    (initial?.images ?? []).map((img) => (typeof img === "string" ? { url: img } : img))
  );

  const { data: categories } = useQuery({
    queryKey: queryKeys.inventory.categories,
    queryFn: () => productsApi.listCategories(),
  });
  const { data: brands } = useQuery({
    queryKey: queryKeys.inventory.brands,
    queryFn: () => productsApi.listBrands(),
  });
  const { data: units } = useQuery({
    queryKey: queryKeys.inventory.units,
    queryFn: () => productsApi.listUnits(),
  });

  const saveMut = useMutation({
    mutationFn: () => {
      const payload: Record<string, unknown> = {
        name,
        sku,
        barcode: barcode || undefined,
        description,
        category: category || null,
        brand: brand || null,
        unit: unit || null,
        selling_price: Number(sellingPrice),
        cost_price: Number(costPrice),
        discount_price: discountPrice ? Number(discountPrice) : null,
        reorder_level: Number(reorderLevel),
        is_active: isActive,
        is_published: isPublished,
        storefront_featured: featured,
      };
      return initial ? productsApi.update(initial.id, payload) : productsApi.create(payload);
    },
    onSuccess: () => {
      toast.success(initial ? "Product updated." : "Product created.");
      queryClient.invalidateQueries({ queryKey: ["inventory", "products"] });
      router.push("/dashboard/products");
    },
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "Could not save product."),
  });

  async function handleImageUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      const res = await productsApi.uploadImage(file);
      setUploadedImages((prev) => [...prev, { id: res.id, url: res.url }]);
      toast.success("Image uploaded.");
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Image upload failed.");
    }
  }

  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        saveMut.mutate();
      }}
      className="grid gap-6 lg:grid-cols-12"
    >
      <div className="space-y-6 lg:col-span-8">
        <Card>
          <CardHeader>
            <CardTitle>Product Information</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="space-y-1.5">
              <Label htmlFor="p-name">Product Name</Label>
              <Input id="p-name" required value={name} onChange={(e) => setName(e.target.value)} />
            </div>
            <div className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-1.5">
                <Label htmlFor="p-sku">SKU</Label>
                <Input id="p-sku" required value={sku} onChange={(e) => setSku(e.target.value)} />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="p-barcode">Barcode (optional)</Label>
                <Input id="p-barcode" value={barcode} onChange={(e) => setBarcode(e.target.value)} />
              </div>
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="p-desc">Description</Label>
              <Textarea id="p-desc" rows={4} value={description} onChange={(e) => setDescription(e.target.value)} />
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Pricing & Stock Threshold</CardTitle>
          </CardHeader>
          <CardContent className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1.5">
              <Label htmlFor="p-sell">Selling Price</Label>
              <Input id="p-sell" type="number" step="0.01" required value={sellingPrice} onChange={(e) => setSellingPrice(e.target.value)} />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="p-cost">Cost Price</Label>
              <Input id="p-cost" type="number" step="0.01" value={costPrice} onChange={(e) => setCostPrice(e.target.value)} />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="p-disc">Discount Price (optional)</Label>
              <Input id="p-disc" type="number" step="0.01" value={discountPrice} onChange={(e) => setDiscountPrice(e.target.value)} />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="p-reorder">Low-Stock Reorder Level</Label>
              <Input id="p-reorder" type="number" value={reorderLevel} onChange={(e) => setReorderLevel(e.target.value)} />
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Product Media Gallery</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            <label className="flex cursor-pointer items-center justify-center gap-2 rounded-lg border border-dashed border-border bg-surface-subtle px-4 py-6 text-xs font-medium text-muted-foreground hover:border-primary/40 hover:text-foreground">
              <Upload className="h-4 w-4" />
              Upload product image
              <input type="file" accept="image/*" className="hidden" onChange={handleImageUpload} />
            </label>
            {uploadedImages.length > 0 ? (
              <div className="grid grid-cols-4 gap-3">
                {uploadedImages.map((img, i) => (
                  <div key={`${img.url}-${i}`} className="overflow-hidden rounded-lg border border-border">
                    {/* eslint-disable-next-line @next/next/no-img-element */}
                    <img src={img.url} alt="" className="h-20 w-full object-cover" />
                  </div>
                ))}
              </div>
            ) : null}
          </CardContent>
        </Card>
      </div>

      <div className="space-y-6 lg:col-span-4">
        <Card>
          <CardHeader>
            <CardTitle>Classification</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="space-y-1.5">
              <Label htmlFor="p-cat">Category</Label>
              <Select id="p-cat" value={category} onChange={(e) => setCategory(e.target.value)}>
                <option value="">None</option>
                {(categories?.items ?? []).map((c) => (
                  <option key={String(c.id)} value={String(c.id)}>{String(c.name)}</option>
                ))}
              </Select>
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="p-brand">Brand</Label>
              <Select id="p-brand" value={brand} onChange={(e) => setBrand(e.target.value)}>
                <option value="">None</option>
                {(brands?.items ?? []).map((b) => (
                  <option key={String(b.id)} value={String(b.id)}>{String(b.name)}</option>
                ))}
              </Select>
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="p-unit">Unit</Label>
              <Select id="p-unit" value={unit} onChange={(e) => setUnit(e.target.value)}>
                <option value="">None</option>
                {(units?.items ?? []).map((u) => (
                  <option key={String(u.id)} value={String(u.id)}>{String(u.name)}</option>
                ))}
              </Select>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Storefront Visibility</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex items-center justify-between">
              <Label>Active SKU</Label>
              <Switch checked={isActive} onCheckedChange={setIsActive} />
            </div>
            <div className="flex items-center justify-between">
              <Label>Published on Storefront</Label>
              <Switch checked={isPublished} onCheckedChange={setIsPublished} />
            </div>
            <div className="flex items-center justify-between">
              <Label>Featured Product</Label>
              <Switch checked={featured} onCheckedChange={setFeatured} />
            </div>
          </CardContent>
        </Card>

        <div className="flex gap-2">
          <Button type="button" variant="outline" className="flex-1" onClick={() => router.back()}>
            Cancel
          </Button>
          <Button type="submit" disabled={saveMut.isPending} className="flex-1">
            {saveMut.isPending ? "Saving..." : initial ? "Update Product" : "Create Product"}
          </Button>
        </div>
      </div>
    </form>
  );
}
