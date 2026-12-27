import { expect, test } from "@playwright/test";
test("a failed refresh preserves the dashboard and recovers without reloading", async ({
  page,
}) => {
  let fail = false;
  await page.clock.install();
  await page.route("**/api/v1/statistics?days=365", (route) =>
    fail
      ? route.fulfill({ status: 503, body: "Unavailable" })
      : route.continue(),
  );
  await page.goto("/");
  await expect(page.locator(".heat")).toBeVisible();
  fail = true;
  await page.clock.fastForward(61000);
  await page.clock.fastForward(2000);
  await page.clock.resume();
  await expect(page.getByText(/Showing saved data.*503/)).toBeVisible({
    timeout: 10000,
  });
  await expect(page.locator(".heat")).toBeVisible();
  fail = false;
  await page.getByRole("button", { name: "Retry", exact: true }).click();
  await expect(page.getByRole("alert").filter({ hasText: "503" })).toHaveCount(
    0,
  );
});
test("failed initial load can be retried", async ({ page }) => {
  await page.route("**/api/v1/due", (route) => route.fulfill({ status: 502 }));
  await page.goto("/");
  await expect(page.getByText(/Couldn’t load data.*502/)).toBeVisible({
    timeout: 10000,
  });
  await page.unroute("**/api/v1/due");
  await page.getByRole("button", { name: "Retry", exact: true }).click();
  await expect(page.locator(".heat")).toBeVisible();
});
