const { test, expect } = require("playwright/test");

test("operator console renders without browser errors", async ({ page }) => {
  const browserErrors = [];
  page.on("console", (message) => {
    if (["error", "warning"].includes(message.type())) {
      browserErrors.push(`${message.type()}: ${message.text()}`);
    }
  });
  page.on("pageerror", (error) => browserErrors.push(`pageerror: ${error.message}`));

  await page.goto("http://127.0.0.1:8000", { waitUntil: "networkidle" });

  await expect(page).toHaveTitle("Inkbox Operator");
  await expect(page.getByText("Keep the founder loop clean.")).toBeVisible();
  await expect(page.locator("[data-panel]")).toHaveCount(7);
  await expect(page.getByRole("button", { name: "Refresh" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Import PLMBR providers" })).toBeVisible();
  expect(browserErrors).toEqual([]);
});

test("safe operator buttons show visible feedback", async ({ page }) => {
  let syncRequests = 0;
  let demoRequests = 0;
  await page.route("**/internal/import-real-gmail-history", async (route) => {
    syncRequests += 1;
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({ imported: 1, gmail_fetched_messages: 1 }),
    });
  });
  await page.route("**/internal/plmbr/real-demo-call", async (route) => {
    demoRequests += 1;
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        status: "claim_email_sent",
        email_sent: true,
        claim_link: "https://www.plmbr.app/provider/signup?claim=test",
        call: { inkbox_live_placed: true },
      }),
    });
  });

  await page.goto("http://127.0.0.1:8000", { waitUntil: "networkidle" });

  await expect(page.locator("#operator-status")).toContainText("Ready");
  await expect(page.getByRole("button", { name: "Demo Call" })).toBeVisible();
  await page.getByRole("button", { name: "Refresh" }).click();
  await expect.poll(() => syncRequests).toBe(1);
  await expect(page.locator("#operator-status")).toContainText("Refresh: synced 1 email");
  await page.getByRole("button", { name: "Demo Call" }).click();
  await expect.poll(() => demoRequests).toBe(1);
  await expect(page.locator("#operator-status")).toContainText("Demo Call: claim_email_sent");
});
