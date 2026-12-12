"use client";

import { API } from "@/lib/api/endpoints";
import { queryKeys } from "@/lib/api/query-keys";
import { SimpleResourcePage } from "@/components/tenant/simple-resource-page";

export default function StorefrontNavigationPage() {
  return (
    <SimpleResourcePage
      title="Storefront Navigation Menus"
      description="Configure header and footer menu destinations displayed across every storefront theme."
      endpoint={API.ecommerce.adminNavigation}
      queryKey={queryKeys.ecommerce.adminNavigation}
      feature="storefront"
      createLabel="Add Menu"
      fields={[
        {
          name: "location",
          label: "Menu Location",
          type: "select",
          defaultValue: "header",
          options: [
            { value: "header", label: "Header Navigation" },
            { value: "footer", label: "Footer Links" },
          ],
        },
        { name: "name", label: "Menu Name", required: true, placeholder: "Primary Header" },
      ]}
    />
  );
}
