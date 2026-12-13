import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { CheckoutSummary, PriceDisplay, ProductCard } from "@/themes/shared/commerce-primitives";
import { KpiCard } from "@/components/dashboard/kpi-card";
import { StatusBadge } from "@/components/dashboard/status-badge";

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn(), replace: vi.fn(), back: vi.fn() }),
  usePathname: () => "/",
}));

describe("Core Commerce & Dashboard Components", () => {
  it("renders discounted and regular prices cleanly", () => {
    render(<PriceDisplay price={20} discountPrice={15} currency="USD" />);
    expect(screen.getByText("$15.00")).toBeInTheDocument();
    expect(screen.getByText("$20.00")).toBeInTheDocument();
  });

  it("renders ProductCard with stock status and add button", () => {
    render(
      <ProductCard
        product={{
          id: "prod-1",
          name: "Fresh Gala Apples",
          selling_price: 5.5,
          stock_quantity: 12,
          category_name: "Produce",
        }}
        currency="USD"
        variant="supermarket"
      />
    );
    expect(screen.getByText("Fresh Gala Apples")).toBeInTheDocument();
    expect(screen.getByText("$5.50")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /add/i })).toBeEnabled();
  });

  it("renders CheckoutSummary total correctly", () => {
    render(<CheckoutSummary subtotal={100} discount={15} shipping={5} currency="USD" />);
    expect(screen.getByText("$90.00")).toBeInTheDocument();
  });

  it("renders KpiCard and StatusBadge", () => {
    render(
      <div>
        <KpiCard title="Active Tenants" value={42} subtitle="+4 this week" />
        <StatusBadge status="active" />
      </div>
    );
    expect(screen.getByText("Active Tenants")).toBeInTheDocument();
    expect(screen.getByText("42")).toBeInTheDocument();
    expect(screen.getByText("Active")).toBeInTheDocument();
  });
});
