import { test, expect } from "@playwright/test";

test("consistency defaults to three months and adjusts the visible reviews", async ({
  page,
}) => {
  const activity = Array.from({ length: 366 }, (_, i) => ({
    date: new Date(Date.UTC(2024, 4, 31 - 365 + i)).toISOString().slice(0, 10),
    count: 2,
  }));
  await page.route("**/api/v1/statistics?days=366", async (route) => {
    const response = await route.fetch();
    await route.fulfill({
      response,
      json: { ...(await response.json()), activity, total: 732 },
    });
  });
  await page.goto("/");
  const selector = page.getByRole("combobox", { name: "Consistency range" });
  await expect(selector).toHaveValue("3");
  for (const [label, days] of [
    ["3 months", 92],
    ["6 months", 183],
    ["9 months", 274],
    ["1 year", 366],
  ] as const) {
    await selector.selectOption({ label });
    await expect(page.locator(".calendar > div")).toHaveCount(days);
    await expect(page.locator(".heat p")).toContainText(
      2 * days + " reviews over the last " + days + " days",
    );
  }
});
