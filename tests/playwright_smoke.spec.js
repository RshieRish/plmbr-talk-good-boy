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
