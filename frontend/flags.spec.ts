import { test, expect } from "@playwright/test";

test("flag and remove a word without grading the card", async ({
  page,
  request,
}) => {
  const name = "Flag-" + Date.now();
  const created = await request.post("/api/v1/vocabulary", {
    data: {
      word: name,
      reading: "ほん",
      meanings: ["book"],
      decks: [name],
      examples: [{ japanese: "本を探した。", english: "I looked for a book." }],
    },
  });
  expect(created.ok()).toBeTruthy();
  await page.goto("/");
  await page
    .locator(".line")
    .filter({ hasText: name })
    .getByRole("button", { name: /Study/ })
    .click();
  const click = (name: string) =>
    page.getByRole("button", { name, exact: true }).click();
  await expect(page.getByText("Learn", { exact: true })).toBeVisible();
  await click("Flag word");
  await click("探");
  await click("た");
  await expect(page.getByLabel("Selected word")).toHaveValue("探した");
  await click("Save flag");
  await expect(page.getByText("Flagged 探した")).toBeVisible();
  await expect(page.getByText(/0 reviewed/)).toBeVisible();
  await click("Flag word");
  await expect(page.getByText("探した · " + name)).toBeVisible();
  await click("Remove");
  await expect(page.getByText("Pending for this sentence")).toHaveCount(0);
  await click("Close");
  await expect(page.getByText("Removed 探した")).toBeVisible();
});
