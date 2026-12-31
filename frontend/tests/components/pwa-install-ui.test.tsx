import { describe, expect, it, vi, beforeEach } from "vitest";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { PwaInstallProvider } from "@/lib/pwa/use-pwa-install";
import { PwaInstallBanner, PwaInstallButton } from "@/components/pwa/install-prompt";

function mockMatchMedia(standalone = false) {
  Object.defineProperty(window, "matchMedia", {
    writable: true,
    value: vi.fn().mockImplementation((query: string) => ({
      matches: standalone && query.includes("standalone"),
      media: query,
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
      addListener: vi.fn(),
      removeListener: vi.fn(),
      dispatchEvent: vi.fn(),
    })),
  });
}

describe("PWA Install UI", () => {
  beforeEach(() => {
    window.localStorage.clear();
    mockMatchMedia(false);
    Object.defineProperty(window.navigator, "userAgent", {
      configurable: true,
      value:
        "Mozilla/5.0 (X11; Ubuntu; Linux x86_64) AppleWebKit/537.36 Chrome/125.0.0.0 Safari/537.36",
    });
  });

  it("hides both button and banner when feature-gated off (enabled=false)", () => {
    render(
      <PwaInstallProvider>
        <PwaInstallButton surface="storefront" appName="Demo Mart" enabled={false} />
        <PwaInstallBanner surface="storefront" appName="Demo Mart" enabled={false} />
      </PwaInstallProvider>
    );

    expect(screen.queryByTestId("pwa-install-btn-storefront")).not.toBeInTheDocument();
    expect(screen.queryByTestId("pwa-install-banner-storefront")).not.toBeInTheDocument();
  });

  it("triggers native beforeinstallprompt and persists banner dismissal in localStorage", async () => {
    const promptFn = vi.fn().mockResolvedValue(undefined);

    render(
      <PwaInstallProvider>
        <PwaInstallButton surface="workspace" appName="Demo Mart Workspace" enabled />
        <PwaInstallBanner surface="workspace" appName="Demo Mart Workspace" enabled />
      </PwaInstallProvider>
    );

    const event = new Event("beforeinstallprompt") as Event & {
      prompt: () => Promise<void>;
      userChoice: Promise<{ outcome: "accepted" | "dismissed" }>;
    };
    event.prompt = promptFn;
    event.userChoice = Promise.resolve({ outcome: "dismissed" });

    act(() => {
      window.dispatchEvent(event);
    });

    await waitFor(() => {
      expect(screen.getByTestId("pwa-install-banner-workspace")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByTestId("pwa-install-btn-workspace"));
    await waitFor(() => {
      expect(promptFn).toHaveBeenCalledTimes(1);
    });

    fireEvent.click(screen.getByLabelText("Dismiss install prompt"));
    expect(screen.queryByTestId("pwa-install-banner-workspace")).not.toBeInTheDocument();
    expect(window.localStorage.getItem("supermart:pwa-banner-dismissed:workspace")).toBeTruthy();
  });

  it("auto-detects Linux and highlights matching native .deb/.AppImage downloads when published", async () => {
    render(
      <PwaInstallProvider>
        <PwaInstallButton
          surface="workspace"
          appName="Demo Mart Workspace"
          enabled
          releases={{
            version: "1.0.0",
            linux_deb: "https://releases.example.com/demo-workspace.deb",
            linux_appimage: "https://releases.example.com/demo-workspace.AppImage",
            windows: "https://releases.example.com/demo-workspace.msi",
          }}
        />
      </PwaInstallProvider>
    );

    fireEvent.click(screen.getByTestId("pwa-install-btn-workspace"));

    await waitFor(() => {
      expect(screen.getByTestId("pwa-native-download-section")).toBeInTheDocument();
    });
    expect(screen.getByText(/Download for Ubuntu \/ Debian \(\.deb\)/i)).toBeInTheDocument();
    expect(screen.getByTestId("pwa-linux-tip")).toBeInTheDocument();
  });

  it("hides controls when already running in standalone mode", () => {
    mockMatchMedia(true);

    render(
      <PwaInstallProvider>
        <PwaInstallButton surface="platform" appName="SuperMart Platform" enabled />
      </PwaInstallProvider>
    );

    expect(screen.queryByTestId("pwa-install-btn-platform")).not.toBeInTheDocument();
  });
});
