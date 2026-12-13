import { useState } from "react";
import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { Select } from "@/components/ui/select";
import {
  DatePicker,
  DateRangePicker,
  DateTimePicker,
  TimePicker,
} from "@/components/ui/date-time-picker";
import { Input } from "@/components/ui/input";

describe("Custom Select & Date/Time Pickers", () => {
  it("renders a custom combobox Select compatible with <option> children and fires onChange", () => {
    const onChange = vi.fn();
    function Harness() {
      const [val, setVal] = useState("cod");
      return (
        <Select
          aria-label="Payment method"
          value={val}
          onChange={(e) => {
            setVal(e.target.value);
            onChange(e.target.value);
          }}
        >
          <option value="cod">Cash on Delivery</option>
          <option value="sslcommerz">SSLCommerz</option>
          <option value="bkash_personal">bKash Personal</option>
        </Select>
      );
    }

    render(<Harness />);
    const trigger = screen.getByRole("combobox", { name: "Payment method" });
    expect(trigger).toHaveTextContent("Cash on Delivery");

    fireEvent.click(trigger);
    const option = screen.getByRole("option", { name: "bKash Personal" });
    fireEvent.click(option);

    expect(onChange).toHaveBeenCalledWith("bkash_personal");
    expect(trigger).toHaveTextContent("bKash Personal");
  });

  it("supports searchable filtering inside custom Select", () => {
    render(
      <Select
        aria-label="City"
        searchable
        value=""
        onValueChange={() => {}}
        options={[
          { value: "1", label: "Dhaka" },
          { value: "2", label: "Chattogram" },
          { value: "3", label: "Sylhet" },
        ]}
      />
    );
    fireEvent.click(screen.getByRole("combobox", { name: "City" }));
    const searchBox = screen.getByPlaceholderText("Search options...");
    fireEvent.change(searchBox, { target: { value: "syl" } });
    expect(screen.getByRole("option", { name: "Sylhet" })).toBeInTheDocument();
    expect(screen.queryByRole("option", { name: "Dhaka" })).toBeNull();
  });

  it("opens DatePicker popover and selects Today", () => {
    const onChange = vi.fn();
    render(<DatePicker aria-label="Holiday Date" value="" onChange={onChange} />);
    fireEvent.click(screen.getByRole("button", { name: "Holiday Date" }));
    fireEvent.click(screen.getByRole("button", { name: "Today" }));
    expect(onChange).toHaveBeenCalledTimes(1);
    expect(onChange.mock.calls[0]?.[0]).toMatch(/^\d{4}-\d{2}-\d{2}$/);
  });

  it("opens TimePicker and selects preset time", () => {
    const onChange = vi.fn();
    render(<TimePicker aria-label="Shift Start" value="08:00" onChange={onChange} />);
    expect(screen.getByRole("button", { name: "Shift Start" })).toHaveTextContent("08:00 AM");
    fireEvent.click(screen.getByRole("button", { name: "Shift Start" }));
    fireEvent.click(screen.getByRole("button", { name: "03:00 PM" }));
    expect(onChange).toHaveBeenCalledWith("15:00");
  });

  it("renders DateTimePicker and sets current timestamp via Now button", () => {
    const onChange = vi.fn();
    render(<DateTimePicker aria-label="Launch At" value="" onChange={onChange} />);
    fireEvent.click(screen.getByRole("button", { name: "Launch At" }));
    fireEvent.click(screen.getByRole("button", { name: "Now" }));
    expect(onChange).toHaveBeenCalledTimes(1);
    expect(onChange.mock.calls[0]?.[0]).toMatch(/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/);
  });

  it("renders DateRangePicker and applies Last 7 Days preset", () => {
    const onChange = vi.fn();
    render(
      <DateRangePicker
        value={{ from: "", to: "" }}
        onChange={onChange}
        placeholder="Pick range"
      />
    );
    fireEvent.click(screen.getByRole("button", { name: /Pick range/i }));
    fireEvent.click(screen.getByRole("button", { name: "Last 7 Days" }));
    expect(onChange).toHaveBeenCalledTimes(1);
    const arg = onChange.mock.calls[0]?.[0];
    expect(arg?.from).toMatch(/^\d{4}-\d{2}-\d{2}$/);
    expect(arg?.to).toMatch(/^\d{4}-\d{2}-\d{2}$/);
  });

  it("delegates <Input type='date'> cleanly to custom DatePicker", () => {
    const onChange = vi.fn();
    render(<Input aria-label="Expiry Date" type="date" value="2026-12-25" onChange={onChange} />);
    expect(screen.getByRole("button", { name: "Expiry Date" })).toHaveTextContent(
      "Dec 25, 2026"
    );
  });
});
