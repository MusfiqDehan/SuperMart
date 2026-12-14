import { Badge } from "@/components/ui/badge";

const MAP: Record<
  string,
  { label: string; variant: "success" | "warning" | "destructive" | "info" | "secondary" | "default" }
> = {
  active: { label: "Active", variant: "success" },
  completed: { label: "Completed", variant: "success" },
  confirmed: { label: "Confirmed", variant: "success" },
  fulfilled: { label: "Fulfilled", variant: "success" },
  received: { label: "Received", variant: "success" },
  approved: { label: "Approved", variant: "success" },
  success: { label: "Paid", variant: "success" },
  paid: { label: "Paid", variant: "success" },
  verified: { label: "Verified", variant: "success" },
  trial: { label: "Trial", variant: "info" },
  fulfilling: { label: "Fulfilling", variant: "info" },
  in_transit: { label: "In Transit", variant: "info" },
  sent: { label: "Sent", variant: "info" },
  pending: { label: "Pending", variant: "warning" },
  pending_payment: { label: "Pending Payment", variant: "warning" },
  applied: { label: "Applied", variant: "warning" },
  past_due: { label: "Past Due", variant: "warning" },
  draft: { label: "Draft", variant: "secondary" },
  inactive: { label: "Inactive", variant: "secondary" },
  suspended: { label: "Suspended", variant: "destructive" },
  cancelled: { label: "Cancelled", variant: "destructive" },
  failed: { label: "Failed", variant: "destructive" },
  rejected: { label: "Rejected", variant: "destructive" },
  expired: { label: "Expired", variant: "destructive" },
  paid_unfulfillable: { label: "Paid (Unfulfillable)", variant: "destructive" },
};

export function StatusBadge({ status }: { status: string | null | undefined }) {
  const key = (status || "").toLowerCase();
  const cfg = MAP[key] ?? {
    label: status ? status.replace(/_/g, " ") : "Unknown",
    variant: "secondary" as const,
  };
  return <Badge variant={cfg.variant}>{cfg.label}</Badge>;
}
