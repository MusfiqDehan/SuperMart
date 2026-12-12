import { redirect } from "next/navigation";

export default function TenantDashboardRootPage() {
  redirect("/dashboard/overview");
}
