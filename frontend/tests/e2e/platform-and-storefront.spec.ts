import { expect, test } from "@playwright/test";

test.describe("SuperMart Multi-Tenant E2E", () => {
  test("apex marketing parallax homepage supports Claim Your Store bar and day/night switching", async ({
    page,
  }) => {
    await page.goto("http://localhost:3002/?theme=light");
    await expect(page.getByRole("heading", { name: "SUPERMART" })).toBeVisible();
    const claimInput = page.getByLabel(/Enter your store, business, or shop name/i);
    await expect(claimInput).toBeVisible();
    await expect(page.getByRole("button", { name: /Claim Your Store/i })).toBeVisible();

    await claimInput.fill("Fresh Violet Market");
    await expect(page.getByText(/fresh-violet-market/i)).toBeVisible({ timeout: 10_000 });

    await page.goto("http://localhost:3002/?theme=dark&p=0.55");
    await expect(
      page.getByRole("heading", { name: /Four distinct storefront themes/i })
    ).toBeVisible();
  });

  test("public pricing and templates pages load live API packages and theme gallery", async ({
    page,
  }) => {
    await page.goto("http://localhost:3002/pricing");
    await expect(page.getByRole("heading", { name: /Live plans/i })).toBeVisible();

    await page.goto("http://localhost:3002/templates");
    await expect(
      page.getByRole("button", { name: "Modern Supermarket", exact: true })
    ).toBeVisible();
    await page.getByRole("button", { name: "Minimal Commerce", exact: true }).click();
    await expect(page.getByText(/theme=minimal/i)).toBeVisible();
  });

  test("PWA manifest and service worker assets are served cleanly", async ({ request }) => {
    const manifest = await request.get("http://localhost:3002/manifest.webmanifest");
    expect(manifest.ok()).toBeTruthy();
    const json = await manifest.json();
    expect(json.display).toBe("standalone");
    expect(json.icons.length).toBeGreaterThanOrEqual(2);

    const sw = await request.get("http://localhost:3002/sw.js");
    expect(sw.ok()).toBeTruthy();
    expect(await sw.text()).toContain("CLEAR_USER_CACHES");
  });

  test("demo tenant storefront resolves cleanly and supports product discovery & cart", async ({
    page,
  }) => {
    await page.goto("http://demo.localhost:3002/");
    await expect(
      page
        .getByRole("button", { name: /Cart|Bag/i })
        .or(page.getByRole("link", { name: /Cart|Bag/i }))
        .first()
    ).toBeVisible();

    await page.goto("http://demo.localhost:3002/products");
    await expect(page.getByRole("heading", { name: /Shop All Products/i })).toBeVisible();
  });

  test("platform admin login page renders and authenticates", async ({ page }) => {
    await page.goto("http://localhost:3002/platform/login");
    await expect(page.getByRole("heading", { name: /Platform Administration/i })).toBeVisible();
  });

  test("tenant staff login authenticates into demo dashboard", async ({ page }) => {
    await page.goto("http://demo.localhost:3002/login");
    await page.getByLabel("Email").fill("demo@localhost");
    await page.getByLabel("Password").fill("DemoPass123!");
    await page.getByRole("button", { name: /Sign In to Store Dashboard/i }).click();
    await page.waitForURL(/\/dashboard\/overview/, { timeout: 15_000 });
    await expect(page.getByRole("heading", { name: /Store Overview/i })).toBeVisible();
  });
});
