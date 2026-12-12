"use client";

import { API } from "@/lib/api/endpoints";
import { queryKeys } from "@/lib/api/query-keys";
import { SimpleResourcePage } from "@/components/tenant/simple-resource-page";

export default function StorefrontPagesCmsPage() {
  return (
    <SimpleResourcePage
      title="Storefront CMS Pages"
      description="Create custom informational pages such as About Us, Delivery Policy, or FAQs accessible at /pages/[slug]."
      endpoint={API.ecommerce.adminPages}
      queryKey={queryKeys.ecommerce.adminPages}
      feature="storefront"
      createLabel="Create Page"
      fields={[
        { name: "title", label: "Page Title", required: true, placeholder: "Delivery & Freshness Guarantee" },
        { name: "slug", label: "URL Slug", required: true, placeholder: "delivery-policy" },
        { name: "content", label: "Body Content", required: true, placeholder: "Write page copy here..." },
      ]}
    />
  );
}
