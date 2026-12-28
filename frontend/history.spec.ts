import { test, expect } from "@playwright/test";

test("preview and revert one imported meaning during review", async ({
  page,
  request,
}) => {
  const deck = "History-" + Date.now();
  const word = {
    word: "上げる" + Date.now(),
    reading: "あげる",
    meanings: ["Raise"],
    decks: [deck],
  };
  const api = process.env.KOTOBA_TEST_API || "";
  if (api) {
    await page.route("**/api/v1/**", async (route) => {
      const url = new URL(route.request().url());
      const response = await route.fetch({
        url: api + url.pathname + url.search,
        headers: {
          "content-type": "application/json",
          origin: api,
          host: new URL(api).host,
        },
      });
      await route.fulfill({ response });
    });
  }
  const created = await request.post(api + "/api/v1/vocabulary", {
    data: word,
  });
  expect(created.ok()).toBeTruthy();
  const button = (name: string) =>
    page.getByRole("button", { name, exact: true }).first();
  await page.goto("/");
  await button("Vocabulary").click();
  await page.getByText("Import and export").click();
  await page.locator("input[type=file]").setInputFiles({
    name: "source.json",
    mimeType: "application/json",
    buffer: Buffer.from(
      JSON.stringify([
        {
          ...word,
          meanings: ["Increase"],
          examples: [{ japanese: "値段を上げる。" }],
        },
      ]),
    ),
  });
  await button("Confirm import").click();
  await expect(page.getByText(/1 updated/)).toBeVisible();
  await button("Decks").click();
  await page
    .locator(".line")
    .filter({ hasText: deck })
    .getByRole("button", { name: /Study/ })
    .click();
  await expect(button("History")).toHaveCount(0);
  await button("Show answer").click();
  await expect(page.locator("article h3")).toContainText("Raise · Increase");
  await button("History").click();
  const modal = page.getByRole("dialog");
  await expect(modal).toContainText("source.json");
  await page.keyboard.press("4");
  await expect(modal).toBeVisible();
  await modal
    .locator(".row")
    .filter({ hasText: "Increase" })
    .getByRole("button", { name: "Revert item" })
    .click();
  await expect(modal).toContainText("Removed · meanings · Increase");
  await expect(page.locator("article h3")).toContainText("Increase");
  await button("Confirm revert").click();
  await expect(modal).toHaveCount(0);
  await expect(page.locator("article h3")).toHaveText("Raise");
  await expect(page.locator(".example")).toContainText("値段を上げる。");
  await button("History").click();
  await button("Undo revert").click();
  await button("Confirm revert").click();
  await expect(page.locator("article h3")).toContainText("Increase");
});
