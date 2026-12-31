import { expect, test } from "@playwright/test";

test("study one chapter, through a chapter, or the entire deck", async ({
  page,
  request,
}) => {
  const name = "JLPT N2 - Speed Master Vocabulary " + Date.now();
  const created = await request.post("/api/v1/decks", { data: { name } });
  expect(created.ok()).toBeTruthy();
  const entries = ["01", "02", "03", ""].map((unit, index) => ({
    word: "例" + index + name.slice(-8),
    reading: "れい",
    meanings: ["example"],
    tags: unit ? ["speed-master", "part-01", "unit-" + unit] : [],
  }));
  const result = await request.post("/api/v1/imports/add", {
    data: { deck: name, entries },
  });
  expect(result.ok()).toBeTruthy();
  await page.goto("/");
  await page
    .getByRole("button", { name: "Decks", exact: true })
    .first()
    .click();
  const deck = page.locator(".line").filter({ hasText: name });
  const range = deck.getByRole("combobox", { name: "Study range for " + name });
  const study = deck.getByRole("button", { name: /Study/ });
  await expect(deck.getByText("Chapter study")).toBeVisible();
  await expect(range).toBeHidden();
  await study.click();
  await page.getByRole("button", { name: "Cancel" }).click();
  await expect(range).toBeHidden();
  await study.click();
  await expect(range).toHaveValue("through:1:1");
  const second = range.locator('option[value="chapter:1:2"]');
  await expect(second).toBeDisabled();
  await expect(range.locator('option[value="through:1:2"]')).toBeDisabled();
  await page.getByRole("button", { name: "Start study" }).click();
  await page.getByRole("button", { name: "Learned it" }).click();
  await page.getByRole("button", { name: "Show answer" }).click();
  await page.getByRole("button", { name: "Remembered" }).click();
  await expect(page.getByText("All caught up")).toBeVisible();
  await page.getByRole("button", { name: "Exit" }).click();
  await study.click();
  await expect(second).toBeEnabled();
  await expect(range.locator('option[value="chapter:1:3"]')).toBeDisabled();
  await range.selectOption("chapter:1:2");
  await page.getByRole("button", { name: "Start study" }).click();
  await expect(page.locator("article h1")).toHaveText(entries[1].word);
  await expect(page.locator(".sessiontitle")).toContainText(
    "Only Part 1 · Chapter 2",
  );
  await expect(page.locator(".sessiontitle")).toContainText("1 left");
  await page.getByRole("button", { name: "Exit" }).click();
  await study.click();
  await range.selectOption("through:1:2");
  await page.getByRole("button", { name: "Start study" }).click();
  await expect(page.locator(".sessiontitle")).toContainText(
    "Through Part 1 · Chapter 2",
  );
  await expect(page.locator(".sessiontitle")).toContainText("1 left");
  await page.getByRole("button", { name: "Exit" }).click();
  await study.click();
  await range.selectOption("study");
  await page.getByRole("button", { name: "Start study" }).click();
  await expect(page.locator(".sessiontitle")).toContainText("2 left");
});
