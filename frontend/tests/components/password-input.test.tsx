import { describe, expect, it } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { Input } from "@/components/ui/input";
import { SecretInput } from "@/components/integrations/secret-input";

describe("Password & Secret Input eye toggle", () => {
  it("renders a single eye toggle button on password inputs and switches visibility", () => {
    render(<Input aria-label="Password" type="password" defaultValue="TopSecret123!" />);
    const input = screen.getByLabelText("Password") as HTMLInputElement;
    expect(input.type).toBe("password");

    const toggle = screen.getByRole("button", { name: "Show password" });
    fireEvent.click(toggle);
    expect(input.type).toBe("text");
    expect(screen.getByRole("button", { name: "Hide password" })).toBeInTheDocument();

    fireEvent.click(toggle);
    expect(input.type).toBe("password");
  });

  it("does not render an eye toggle on regular text inputs", () => {
    render(<Input aria-label="Email" type="email" />);
    expect(screen.queryByRole("button")).toBeNull();
  });

  it("renders exactly one eye toggle button on SecretInput (no duplicates)", () => {
    render(
      <SecretInput
        id="client-secret"
        value="GOCSPX-123"
        onChange={() => {}}
        maskedHint="••••••••9999"
      />
    );
    const buttons = screen.getAllByRole("button", { name: /password/i });
    expect(buttons).toHaveLength(1);
    expect(screen.getByText(/Encrypted secret stored/i)).toBeInTheDocument();
  });
});
