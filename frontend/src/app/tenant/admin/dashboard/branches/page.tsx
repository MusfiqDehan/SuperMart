"use client";

import { API } from "@/lib/api/endpoints";
import { queryKeys } from "@/lib/api/query-keys";
import { SimpleResourcePage } from "@/components/tenant/simple-resource-page";

export default function BranchesPage() {
  return (
    <SimpleResourcePage
      title="Branches"
      description="Configure physical retail stores and branch-scoped operational boundaries."
      endpoint={API.branches.root}
      queryKey={queryKeys.tenant.branches}
      feature="branches"
      createLabel="Add Branch"
      fields={[
        { name: "name", label: "Branch Name", required: true, placeholder: "Gulshan Flagship" },
        { name: "code", label: "Branch Code", required: true, placeholder: "BR-01" },
        { name: "phone", label: "Phone" },
        { name: "address", label: "Address" },
      ]}
    />
  );
}
